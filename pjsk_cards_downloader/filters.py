"""Rarity/character selection, aliases and discovery tables."""

import re
import time

from .config import (
    ALL_CHARACTER_TOKENS,
    ALL_RARITIES,
    ALL_RARITY_TOKENS,
    RARITY_ALIASES,
    RARITY_LABELS,
    UNIT_ALIASES,
)
from .util import log


def parse_rarities(values):
    """Normalize CLI tokens (e.g. '3,4', 'bday', 'all') to rarity_* keys."""
    wanted = set()
    for value in values:
        for token in value.replace(",", " ").split():
            key = token.lower().strip()
            if key in ALL_RARITY_TOKENS:
                return set(ALL_RARITIES)
            canonical = RARITY_ALIASES.get(key)
            if canonical is None:
                raise ValueError(f"unknown rarity {token!r}")
            wanted.add(canonical)
    if not wanted:
        raise ValueError("no rarity specified")
    return wanted


def format_rarities(rarities):
    return ", ".join(
        RARITY_LABELS[key] for key in RARITY_LABELS if key in rarities
    )


def build_character_map(characters):
    result = {}
    for c in characters:
        first = (c.get("firstNameEnglish") or "").strip()
        given = (c.get("givenNameEnglish") or "").strip()
        raw = f"{first} {given}" if first else given
        result[c["id"]] = " ".join(w.capitalize() for w in raw.split())
    return result


def _normalize_character_token(token):
    key = token.lower().strip()
    key = re.sub(r"[-_]+", " ", key)
    return re.sub(r"\s+", " ", key)


def build_character_index(characters):
    """Build name -> ID aliases and unit -> IDs membership from master data."""
    aliases = {}
    units = {}

    def add(token, char_id):
        key = _normalize_character_token(token)
        if key:
            aliases.setdefault(key, set()).add(char_id)

    for character in characters:
        char_id = character["id"]
        units.setdefault(character.get("unit"), set()).add(char_id)
        add(str(char_id), char_id)

        first = (character.get("firstNameEnglish") or "").strip()
        given = (character.get("givenNameEnglish") or "").strip()
        add(given, char_id)
        add(first, char_id)
        if first and given:
            add(f"{first} {given}", char_id)
            add(f"{given} {first}", char_id)
        add(re.sub(r"^\d+", "", (character.get("modelName") or "").strip()), char_id)
        for field in ("firstName", "givenName", "firstNameRuby", "givenNameRuby"):
            add(character.get(field) or "", char_id)
    return aliases, units


def parse_characters(values, characters, character_map=None):
    """Normalize CLI tokens (IDs, names, full names, units, 'all') to character IDs.

    Tokens are separated by commas; whitespace inside one token is part of a
    name, so a full name must arrive as a single CLI argument (quote it in a
    shell).
    """
    if character_map is None:
        character_map = build_character_map(characters)
    aliases, units = build_character_index(characters)
    wanted = set()
    for value in values:
        for raw in value.split(","):
            key = _normalize_character_token(raw)
            if not key:
                continue
            if key in ALL_CHARACTER_TOKENS:
                return set(character_map)
            unit = UNIT_ALIASES.get(key)
            if unit is not None:
                members = units.get(unit)
                if not members:
                    raise ValueError(
                        f"unit {raw!r} has no characters in the master data"
                    )
                wanted.update(members)
                continue
            matches = aliases.get(key)
            if not matches:
                raise ValueError(f"unknown character {raw!r}")
            if len(matches) > 1:
                candidates = ", ".join(
                    f"{character_map[char_id]} ({char_id})"
                    for char_id in sorted(matches)
                    if char_id in character_map
                )
                raise ValueError(
                    f"ambiguous character {raw!r}: {candidates}; "
                    "use a full name or numeric ID"
                )
            wanted.update(matches)
    if not wanted:
        raise ValueError("no character specified")
    return wanted


def format_characters(wanted, character_map):
    if set(character_map).issubset(wanted):
        return "all"
    names = [
        name
        for char_id, name in sorted(character_map.items())
        if char_id in wanted
    ]
    return ", ".join(names) if names else "none"


def is_spoiler(card, now_ms=None):
    """Cards with a future releaseAt have no uploaded assets yet."""
    if now_ms is None:
        now_ms = int(time.time() * 1000)
    return (card.get("releaseAt") or 0) > now_ms


def _aliases_for_character(char_id, aliases, character_map, limit=5):
    """Return a short, unambiguous alias preview for one character."""
    display_key = _normalize_character_token(character_map.get(char_id, ""))
    candidates = [
        key
        for key, ids in aliases.items()
        if ids == {char_id} and key != display_key and not key.isdigit()
    ]
    candidates.sort(key=lambda key: (not key.isascii(), len(key), key))
    shown = candidates[:limit]
    if len(candidates) > limit:
        shown.append("...")
    return ", ".join(shown) or "-"


def print_character_list(characters, character_map, wanted=None, aliases=None):
    """Print a discovery table of character IDs, names, units and aliases."""
    if aliases is None:
        aliases, _ = build_character_index(characters)
    entries = [
        c for c in characters if wanted is None or c.get("id") in wanted
    ]
    entries.sort(key=lambda c: c.get("id", 0))

    log(f"Characters ({len(entries)})")
    log(f"{'ID':<4} {'Name':<22.22} {'Unit':<16.16} Aliases")
    log("-" * 78)
    for character in entries:
        char_id = character["id"]
        name = character_map.get(char_id, f"Unknown_{char_id}")
        unit = character.get("unit") or "-"
        alias_text = _aliases_for_character(char_id, aliases, character_map)
        log(f"{char_id:<4} {name:<22.22} {unit:<16.16} {alias_text}")
    log("")


def print_unit_list(characters, character_map):
    """Print units, their CLI aliases and their current members."""
    _, units = build_character_index(characters)
    aliases_by_unit = {}
    for alias, unit in UNIT_ALIASES.items():
        aliases_by_unit.setdefault(unit, []).append(alias)

    log(f"Units ({len(units)})")
    for unit in sorted(units):
        char_ids = sorted(units[unit])
        members = ", ".join(
            character_map.get(char_id, f"Unknown_{char_id}")
            for char_id in char_ids
        )
        aliases = ", ".join(sorted(aliases_by_unit.get(unit, []))) or "-"
        log(f"\n{unit} ({len(char_ids)} members)")
        log(f"  aliases: {aliases}")
        log(f"  members: {members}")
    log("")
