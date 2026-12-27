"""Constants shared by the downloader modules."""

import re

VERSION = "2.0.0"

CARDS_URL = "https://sekai-world.github.io/sekai-master-db-diff/cards.json"
CHARACTERS_URL = (
    "https://sekai-world.github.io/sekai-master-db-diff/gameCharacters.json"
)
ASSET_BASE = "https://storage.sekai.best/sekai-jp-assets"
USER_AGENT = "Mozilla/5.0 (compatible; pjsk-cards-downloader/2.0.0)"

RARITY_LABELS = {
    "rarity_1": "1*",
    "rarity_2": "2*",
    "rarity_3": "3*",
    "rarity_4": "4*",
    "rarity_birthday": "birthday",
}
ALL_RARITIES = frozenset(RARITY_LABELS)
DEFAULT_RARITIES = frozenset({"rarity_3", "rarity_4", "rarity_birthday"})
TRAINABLE_RARITIES = frozenset({"rarity_3", "rarity_4"})
ALL_RARITY_TOKENS = {"all", "*", "any"}


def _rarity_aliases():
    aliases = {}
    for number in (1, 2, 3, 4):
        for token in (
            str(number),
            f"{number}*",
            f"{number}star",
            f"{number}stars",
            f"rarity_{number}",
        ):
            aliases[token] = f"rarity_{number}"
    for token in ("birthday", "bday", "bd", "birth", "rarity_birthday"):
        aliases[token] = "rarity_birthday"
    return aliases


RARITY_ALIASES = _rarity_aliases()

ALL_CHARACTER_TOKENS = {"all", "*", "any"}
UNIT_ALIASES = {
    "light sound": "light_sound",
    "leo/need": "light_sound",
    "leo need": "light_sound",
    "leo": "light_sound",
    "ln": "light_sound",
    "idol": "idol",
    "mmj": "idol",
    "more more jump": "idol",
    "street": "street",
    "vbs": "street",
    "vivid bad squad": "street",
    "theme park": "theme_park",
    "wxs": "theme_park",
    "wonderlands showtime": "theme_park",
    "school refusal": "school_refusal",
    "n25": "school_refusal",
    "nightcord": "school_refusal",
    "piapro": "piapro",
    "virtual singer": "piapro",
    "vs": "piapro",
    "vocaloid": "piapro",
}

# Wallpaper theme split. Luminance uses ITU-R BT.709 coefficients; images
# between the two thresholds are considered borderline and linked in both.
THEME_DARK = "Dark"
THEME_LIGHT = "Light"
THEME_ORDER = (THEME_DARK, THEME_LIGHT)
DARK_MAX_LUMINANCE = 84.0
LIGHT_MIN_LUMINANCE = 170.0
THEME_SAMPLE_SIZE = 64

# Cards with no normal artwork, only after-training art.
ONLY_AFTER_TRAINING_ASSETS = {
    "res001_no054",
    "res008_no057",
    "res010_no055",
    "res013_no057",
    "res017_no056",
    "res021_no054",
    "res025_no058",
}
INVALID_PATH_CHARS = re.compile(r'[/\\:*?"<>|]')

REQUEST_TIMEOUT = 60
MAX_REDIRECTS = 5
MAX_ATTEMPTS = 4  # first try + 3 retries
BASE_RETRY_DELAY = 1.0
