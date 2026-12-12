"""Task construction, downloading on disk, and dry-run reporting."""

import re
import time
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from .config import (
    ASSET_BASE,
    DEFAULT_RARITIES,
    INVALID_PATH_CHARS,
    ONLY_AFTER_TRAINING_ASSETS,
    THEME_ORDER,
    TRAINABLE_RARITIES,
)
from .filters import is_spoiler
from .http import fetch
from .themes import (
    _theme_label,
    classify_themes,
    classify_themes_from_path,
    ensure_theme_links,
)
from .util import log


class Task(NamedTuple):
    path: Path
    assetbundle_name: str
    variant: str
    extension: str


def is_existing_asset(path):
    """True when a non-empty local asset already exists."""
    try:
        return path.exists() and path.stat().st_size > 0
    except OSError:
        return False


def resolve_filename(
    out_dir,
    character_name,
    card_title,
    card_id,
    variant,
    seen_prefixes,
    extension,
):
    key = f"{character_name}:{card_title}"
    # Keep the first ID for the whole card, not just the first variant.
    first_id = seen_prefixes.setdefault(key, card_id)
    suffix = card_title if first_id == card_id else f"{card_title}_{card_id}"
    return out_dir / character_name / f"{suffix}_{variant}.{extension}"


def build_tasks(
    cards,
    character_map,
    out_dir,
    limit,
    extension,
    include_spoilers=False,
    now_ms=None,
    wanted_rarities=None,
    wanted_characters=None,
):
    tasks = []
    seen_prefixes = {}
    count = 0
    if now_ms is None:
        now_ms = int(time.time() * 1000)
    if wanted_rarities is None:
        wanted_rarities = DEFAULT_RARITIES
    # Lowest card ID keeps the plain prefix, so newly added duplicate titles
    # cannot steal an existing file's name on later runs.
    for card in sorted(cards, key=lambda c: c["id"]):
        rarity = card.get("cardRarityType")
        if rarity not in wanted_rarities:
            continue
        char_id = card.get("characterId")
        if wanted_characters is not None and char_id not in wanted_characters:
            continue
        if not include_spoilers and is_spoiler(card, now_ms):
            continue
        if limit and count >= limit:
            break
        count += 1
        character_name = character_map.get(char_id, f"Unknown_{char_id}")
        raw_prefix = (card.get("prefix") or "").strip()
        card_title = (
            INVALID_PATH_CHARS.sub("_", re.sub(r"^\[+|\]+$", "", raw_prefix))
            or f"card_{card['id']}"
        )
        # 1*, 2* and birthday cards cannot be trained: normal art only.
        variants = ["normal"]
        if rarity in TRAINABLE_RARITIES:
            variants.append("after_training")
            if card.get("assetbundleName") in ONLY_AFTER_TRAINING_ASSETS:
                variants = ["after_training"]
        for variant in variants:
            tasks.append(
                Task(
                    path=resolve_filename(
                        out_dir,
                        character_name,
                        card_title,
                        card["id"],
                        variant,
                        seen_prefixes,
                        extension,
                    ),
                    assetbundle_name=card["assetbundleName"],
                    variant=variant,
                    extension=extension,
                )
            )
    return tasks


def print_dry_run(tasks, out_dir, theme_base=None):
    """Print the planned task list without creating files or directories."""
    statuses = [(task, is_existing_asset(task.path)) for task in tasks]
    new_tasks = [task for task, exists in statuses if not exists]
    existing_tasks = [task for task, exists in statuses if exists]

    log("Dry run — no files will be downloaded or created.")
    log(
        f"Planned tasks: {len(tasks)} "
        f"({len(new_tasks)} would download, {len(existing_tasks)} already exist)"
    )

    if not tasks:
        log("Nothing to do with the current filters.\n")
        return Counter()

    log("")
    planned_links = Counter()
    for task, exists in statuses:
        try:
            shown = task.path.relative_to(out_dir)
        except ValueError:
            shown = task.path
        status = "EXISTS" if exists else "NEW"
        detail = ""
        if theme_base is not None:
            if exists:
                try:
                    themes = classify_themes_from_path(task.path)
                except Exception as e:
                    themes = set()
                    detail = f" (theme unavailable: {e})"
                if themes:
                    detail = f" (theme: {_theme_label(themes)})"
                    for theme in themes:
                        planned_links[theme] += 1
            else:
                detail = " (theme: after download)"
        log(f"  [{status}] {shown}{detail}")

    new_dirs = {
        task.path.parent for task in new_tasks if not task.path.parent.exists()
    }
    by_character = Counter(task.path.parent.name for task in new_tasks)
    by_variant = Counter(task.variant for task in new_tasks)

    log("")
    log(f"Directories that would be created: {len(new_dirs)}")
    log("Would download by character:")
    for name, count in sorted(by_character.items()):
        log(f"  {name}: {count}")
    log(
        "Would download by variant: "
        + ", ".join(
            f"{variant}: {count}" for variant, count in sorted(by_variant.items())
        )
    )
    if theme_base is not None:
        if planned_links:
            log(
                "Theme symlinks for existing files: "
                + ", ".join(
                    f"{theme}: {planned_links[theme]}"
                    for theme in THEME_ORDER
                    if planned_links[theme]
                )
            )
        else:
            log("Theme symlinks for existing files: none yet")
    log("")
    return Counter(
        {"downloaded": len(new_tasks), "skipped": len(existing_tasks)}
    )


def process_task(task, client, output_dir=None, theme_base=None):
    """Process one task and return (status, links_created, links_kept, conflicts)."""
    path = task.path
    if is_existing_asset(path):
        if theme_base is None:
            return ("skipped", 0, 0, 0)
        try:
            themes = classify_themes_from_path(path)
        except Exception as e:
            log(f"[WARN] {path}: cannot classify theme: {e}")
            return ("skipped", 0, 0, 0)
        created, linked, conflicts = ensure_theme_links(
            path, output_dir, themes, theme_base
        )
        if created:
            log(f"[LINK] {_theme_label(themes)}: {path}")
        return ("skipped", created, linked, conflicts)

    url = (
        f"{ASSET_BASE}/character/member/{task.assetbundle_name}/"
        f"card_{task.variant}.{task.extension}"
    )
    try:
        data = fetch(client, url)
    except Exception as e:
        log(f"[ERROR] {path}: {e}")
        return ("errors", 0, 0, 0)
    if data is None:
        log(f"[WARN] {path} - 404 (asset not on server yet), re-run later")
        return ("warnings", 0, 0, 0)

    temp = path.with_name(path.name + ".part")
    try:
        temp.write_bytes(data)
        temp.replace(path)
    except Exception as e:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        log(f"[ERROR] {path}: {e}")
        return ("errors", 0, 0, 0)
    log(f"[DOWNLOAD] {path}")

    created = linked = conflicts = 0
    if theme_base is not None:
        try:
            themes = classify_themes(data)
        except Exception as e:
            log(f"[WARN] {path}: downloaded but cannot classify theme: {e}")
        else:
            created, linked, conflicts = ensure_theme_links(
                path, output_dir, themes, theme_base
            )
            if created:
                log(f"[LINK] {_theme_label(themes)}: {path}")
    return ("downloaded", created, linked, conflicts)
