#!/usr/bin/env python3
"""Backward-compatible wrapper for the package-based downloader.

The implementation now lives in ``pjsk_cards_downloader``. Prefer
``python3 -m pjsk_cards_downloader`` or the ``pjsk-cards-downloader`` command.
"""

from pjsk_cards_downloader import *  # noqa: F401,F403
from pjsk_cards_downloader import (  # noqa: F401
    _aliases_for_character,
    _luminance,
    _normalize_character_token,
    _relative_symlink_target,
    _retry_after,
    _rgba_stats,
    _theme_label,
    _themes_for_pillow_image,
)
from pjsk_cards_downloader.cli import main

if __name__ == "__main__":
    main()
