"""Command-line interface for the card downloader."""

import argparse
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import config
from .cards import build_tasks, print_dry_run, process_task
from .filters import (
    build_character_map,
    format_characters,
    format_rarities,
    is_spoiler,
    parse_characters,
    parse_rarities,
    print_character_list,
    print_unit_list,
)
from .http import HttpClient, fetch_json
from .themes import THEME_DARK, THEME_LIGHT, require_pillow
from .util import log


def build_parser():
    parser = argparse.ArgumentParser(description="Download Project Sekai card images.")
    parser.add_argument(
        "output_dir",
        nargs="?",
        type=Path,
        default=Path.home() / "Wallpapers" / "Project Sekai",
        help="destination directory (default: ~/Wallpapers/Project Sekai)",
    )
    parser.add_argument(
        "-c",
        "--concurrency",
        type=int,
        default=16,
        help="download threads (default: 16)",
    )
    parser.add_argument(
        "--limit", type=int, default=0, help="stop after this many cards (for testing)"
    )
    parser.add_argument(
        "-p",
        "--png",
        action="store_true",
        help="download PNG instead of WebP (default: WebP)",
    )
    parser.add_argument(
        "-r",
        "--rarity",
        nargs="+",
        default=["3", "4", "birthday"],
        metavar="RARITY",
        help="rarities to download: 1 2 3 4 birthday all "
        "(default: 3 4 birthday)",
    )
    parser.add_argument(
        "-ch",
        "--character",
        nargs="+",
        default=["all"],
        metavar="CHARACTER",
        help="characters to download: name, ID, full name, unit, or all "
        "(default: all); e.g. -ch miku rin piapro",
    )
    parser.add_argument(
        "--include-spoilers",
        action="store_true",
        help="also try cards with a future release date (usually 404)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show what would be downloaded without creating files or directories",
    )
    parser.add_argument(
        "--split-by-theme",
        action="store_true",
        help="keep real files in place and add Dark/Light symlinks next to the "
        "output directory (requires Pillow); borderline images are linked in both",
    )
    parser.add_argument(
        "--list-characters",
        nargs="*",
        metavar="CHARACTER",
        help="list known characters, optionally filtered by name/ID/unit",
    )
    parser.add_argument(
        "--list-units",
        action="store_true",
        help="list units, their aliases and their members",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {config.VERSION}"
    )
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.concurrency < 1:
        parser.error("--concurrency must be at least 1")
    if args.limit < 0:
        parser.error("--limit must be 0 or greater")
    try:
        wanted_rarities = parse_rarities(args.rarity)
    except ValueError as e:
        parser.error(f"invalid --rarity: {e}")

    theme_base = None
    if args.split_by_theme:
        require_pillow(parser)
        theme_base = args.output_dir.resolve().parent
        log(
            f"Split by theme enabled: symlinks under "
            f"{theme_base / THEME_DARK} and {theme_base / THEME_LIGHT}"
        )

    log("Fetching data from sekai master DB...")
    client = HttpClient()
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            cards_future = pool.submit(fetch_json, client, config.CARDS_URL)
            characters_future = pool.submit(fetch_json, client, config.CHARACTERS_URL)
            cards = cards_future.result()
            characters = characters_future.result()

        extension = "png" if args.png else "webp"
        character_map = build_character_map(characters)

        if args.list_characters is not None:
            try:
                listed_characters = (
                    parse_characters(args.list_characters, characters, character_map)
                    if args.list_characters
                    else None
                )
            except ValueError as e:
                parser.error(f"invalid --list-characters: {e}")
            print_character_list(characters, character_map, listed_characters)
        if args.list_units:
            print_unit_list(characters, character_map)
        if args.list_characters is not None or args.list_units:
            return

        try:
            wanted_characters = parse_characters(
                args.character, characters, character_map
            )
        except ValueError as e:
            parser.error(f"invalid --character: {e}")
        now_ms = int(time.time() * 1000)
        tasks = build_tasks(
            cards,
            character_map,
            args.output_dir,
            args.limit,
            extension,
            include_spoilers=args.include_spoilers,
            now_ms=now_ms,
            wanted_rarities=wanted_rarities,
            wanted_characters=wanted_characters,
        )

        selected_cards = [
            c
            for c in cards
            if c["cardRarityType"] in wanted_rarities
            and c.get("characterId") in wanted_characters
        ]
        excluded = len(cards) - len(selected_cards)
        spoilers = (
            0
            if args.include_spoilers
            else sum(1 for c in selected_cards if is_spoiler(c, now_ms))
        )
        downloadable = len(selected_cards) - spoilers
        downloadable_cards = [
            c
            for c in selected_cards
            if args.include_spoilers or not is_spoiler(c, now_ms)
        ]
        rarity_counts = Counter(
            config.RARITY_LABELS.get(c.get("cardRarityType"), "?")
            for c in downloadable_cards
        )
        rarity_breakdown = ", ".join(
            f"{label}: {count}" for label, count in sorted(rarity_counts.items())
        ) or "none"
        log(
            f"Total cards: {len(cards)}, rarities: {format_rarities(wanted_rarities)}, "
            f"characters: {format_characters(wanted_characters, character_map)}, "
            f"excluded by rarity/character: {excluded}, "
            f"future-release skipped: {spoilers}, downloadable: {downloadable} "
            f"({rarity_breakdown})\n"
        )

        if args.dry_run:
            print_dry_run(tasks, args.output_dir, theme_base=theme_base)
            return

        for directory in {task.path.parent for task in tasks}:
            directory.mkdir(parents=True, exist_ok=True)

        stats = Counter()
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futures = [
                pool.submit(process_task, task, client, args.output_dir, theme_base)
                for task in tasks
            ]
            for future in as_completed(futures):
                status, links_created, links_kept, conflicts = future.result()
                stats[status] += 1
                stats["links_created"] += links_created
                stats["links_kept"] += links_kept
                stats["link_conflicts"] += conflicts
    except Exception as e:
        print(f"Failed: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        client.close_all()

    log(
        f"\nDone. {stats['downloaded']} downloaded, {stats['skipped']} skipped, "
        f"{stats['warnings']} missing, {stats['errors']} errors."
    )
    if args.split_by_theme:
        log(
            f"Theme links: {stats['links_created']} created, "
            f"{stats['links_kept']} already present, "
            f"{stats['link_conflicts']} conflicts."
        )
    if stats["warnings"]:
        log(
            "Tip: 404s usually mean the asset isn't uploaded yet (common for new cards). "
            "Just re-run the script later and it'll pick them up."
        )


if __name__ == "__main__":
    main()
