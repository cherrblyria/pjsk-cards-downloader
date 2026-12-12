# pjsk-cards-downloader — documentation

A downloader for Project Sekai card artwork, with a small PNG-vs-WebP benchmark helper. The downloader is a Python package (`pjsk_cards_downloader`) with optional Pillow support for theme symlinks, and can be built into a self-contained Linux binary with PyInstaller. The benchmark helper stays standard-library-only.

See the [top-level README](../README.md) for a quick start.

## Quick start

```sh
# Install from a checkout (normal downloads have no third-party dependencies)
python3 -m pip install -e .

# Download 3★/4★/birthday cards into ~/Wallpapers/Project Sekai
pjsk-cards-downloader

# Or run straight from a checkout, without installing:
python3 -m pjsk_cards_downloader ./cards -r 4
```

Not sure what a filter will select? Add `--dry-run` to preview it without writing anything.

## Scripts

### Downloader (`pjsk_cards_downloader`)

Downloads card artwork from [sekai.best](https://sekai.best) into a folder organized by character:

```
<OUTPUT_DIR>/<Character>/<Card title>_<variant>.webp
```

3★ and 4★ cards get both `normal` and `after_training` variants; birthday cards (and a few special cases) get only the available variant. Already downloaded files are skipped, transient HTTP errors are retried, and cards with a future release date are ignored by default (their assets usually 404 until release).

All three entry points are equivalent:

- `python3 -m pjsk_cards_downloader ...` — works from a checkout or an install
- `pjsk-cards-downloader ...` — console script, available after `pip install -e .`
- `python3 pjskCardsDownloader.py ...` — backward-compatible shim for older scripts

```sh
python3 -m pjsk_cards_downloader [OUTPUT_DIR] [options]
```

Examples:

```sh
# Default: 3★/4★/birthday cards into ~/Wallpapers/Project Sekai
python3 -m pjsk_cards_downloader

# Download only 4★ and birthday cards into ./cards
python3 -m pjsk_cards_downloader ./cards -r 4 birthday

# Everything, in PNG, with 8 parallel downloads
python3 -m pjsk_cards_downloader ./cards -r all -p -c 8

# Only Miku and Rin's 4★ cards
python3 -m pjsk_cards_downloader ./cards -r 4 -ch miku rin

# All VIRTUAL SINGER cards, including spoilers
python3 -m pjsk_cards_downloader ./cards -ch piapro --include-spoilers

# Full names with spaces must be quoted as one argument
python3 -m pjsk_cards_downloader ./cards -ch "hinomori shiho"

# Try a small batch, including unreleased cards
python3 -m pjsk_cards_downloader ./cards --limit 10 --include-spoilers

# Preview a filtered run without downloading anything
python3 -m pjsk_cards_downloader ./cards -r 4 -ch ln --dry-run

# Keep wallpapers in place, add Dark/Light symlinks for wallpaper pickers
python3 -m pjsk_cards_downloader --split-by-theme

# Discover characters, IDs, aliases and units
python3 -m pjsk_cards_downloader --list-characters
python3 -m pjsk_cards_downloader --list-characters miku piapro
python3 -m pjsk_cards_downloader --list-units
```

| Option | Description |
| --- | --- |
| `OUTPUT_DIR` | Destination directory (default: `~/Wallpapers/Project Sekai`) |
| `-c`, `--concurrency N` | Number of parallel downloads (default: 16) |
| `--limit N` | Stop after N cards; `0` means no limit (default: 0) |
| `-p`, `--png` | Download PNG instead of WebP (default: WebP) |
| `-r`, `--rarity RARITY ...` | Rarities to download: `1 2 3 4 birthday all`. Aliases like `3*`, `bday`, and comma-separated values (`3,4`) are accepted (default: `3 4 birthday`) |
| `-ch`, `--character CHARACTER ...` | Characters to download: numeric ID, given/surname, full name, unit, or `all`. Comma-separated values and aliases like `ln`, `mmj`, `vbs`, `wxs`, `n25`, `piapro` are accepted (default: `all`) |
| `--include-spoilers` | Also attempt cards with a future release date (usually 404) |
| `--dry-run` | Show the tasks a run would perform; no files or directories are created |
| `--split-by-theme` | Add `Dark/` and `Light/` symlinks next to the output directory based on image luminance (off by default; needs Pillow) |
| `--list-characters [CHARACTER ...]` | Print character IDs, names, units and aliases; accepts the same filters as `-ch` |
| `--list-units` | Print unit keys, CLI aliases and current members |
| `--version` | Print the version and exit |

Characters are selected by exact token; a shared surname such as `hinomori` is rejected with suggestions — use a full name (`"hinomori shiho"`, or `hinomori_shiho`) or an ID (`4`) instead. Japanese names and rubies also work. Unit tokens expand to the unit's members using the live master data.

`--dry-run`, `--list-characters` and `--list-units` still fetch card/character metadata, but they never download images or write to the output directory. Use them to verify a filter before running a real download.

### Theme symlinks

`--split-by-theme` is off by default. When enabled, real card files stay in the output directory exactly as before, and the script adds relative symlinks next to it:

```
~/Wallpapers/
  Project Sekai/            # real files, unchanged
    Hatsune Miku/
      card_normal.webp
  Dark/
    Project Sekai/
      Hatsune Miku/
        card_normal.webp -> ../../../Project Sekai/Hatsune Miku/card_normal.webp
  Light/
    Project Sekai/
      Hatsune Miku/
        card_normal.webp -> ../../../Project Sekai/Hatsune Miku/card_normal.webp
```

The theme is decided by average luminance: clearly dark images go to `Dark/`, clearly light images to `Light/`, and borderline images are linked in **both** folders. Images that already exist are classified from the local file, so enabling the feature later does not re-download anything. `--dry-run --split-by-theme` reports the theme of existing files without creating symlinks.

Pillow is only required for this opt-in feature when running from source; normal downloads still use the standard library. The dev shell includes it (`nix develop`), or install it with `python3 -m pip install -e ".[pillow]"`. The PyInstaller binary bundles Pillow, so `--split-by-theme` works there without installing anything.

Re-run the script later to pick up cards whose assets were not uploaded yet.

### `pjskImageBenchmark.py`

Compares PNG and WebP card assets: file size, download time, and bandwidth saved. Both formats are downloaded into memory (nothing is written to disk), and the download order alternates between cards to reduce timing bias.

```sh
python3 pjskImageBenchmark.py [options]
```

Examples:

```sh
python3 pjskImageBenchmark.py                          # 5 pairs, normal variant
python3 pjskImageBenchmark.py -n 10 --scan-limit 50
python3 pjskImageBenchmark.py -n 5 --variant after_training
```

| Option | Description |
| --- | --- |
| `-n`, `--count N` | Number of successful PNG/WebP pairs to collect (default: 5) |
| `--scan-limit N` | Maximum number of unique assets to inspect (default: 30) |
| `--variant {normal,after_training}` | Card variant to benchmark (default: `normal`) |
| `--timeout S` | HTTP timeout in seconds (default: 60) |

## Setup

Requires Python 3.9+ and an internet connection. From source:

```sh
python3 -m pip install -e .            # downloader only
python3 -m pip install -e ".[pillow]"  # with --split-by-theme support
python3 -m pjsk_cards_downloader --help
```

With Nix, the dev shell includes Python, Pillow and PyInstaller:

```sh
nix develop
```

### Building the Linux binary

The onefile binary bundles Pillow, so it needs no Python installation on the target machine:

```sh
python3 -m pip install -e ".[build]"
python3 -m PyInstaller --noconfirm --clean pjsk-cards-downloader.spec
./dist/pjsk-cards-downloader --version
```

Pushing a `v*` tag builds the binary in GitHub Actions and attaches it to the release. You can also trigger the workflow manually.

### Tests

```sh
python3 -m unittest test_pjskCardsDownloader
```

## Using it as a library

The package re-exports its public API, so older code that does `import pjskCardsDownloader as dl` keeps working. The same names are available from `pjsk_cards_downloader` — for example `parse_characters`, `build_tasks`, `process_task`, `HttpClient` and `log`.

## Troubleshooting

- **Lots of `[WARN] ... 404` lines** — those assets aren't on the server yet, which is common for new cards. Re-run later; already downloaded files are skipped. `--include-spoilers` attempts future-release cards too, but they'll usually 404 until release.
- **`--split-by-theme` reports that Pillow is missing** — theming is the only feature that needs it. Install with `python3 -m pip install -e ".[pillow]"` or use `nix develop`. The PyInstaller binary already bundles Pillow.
- **Symlink conflicts in `Dark/` or `Light/`** — an existing regular file or a wrong symlink is reported and left in place; nothing is overwritten. Remove or rename the conflicting path and re-run.
- **Repeated network errors** — the HTTP client retries transient failures with backoff. If it keeps failing, check connectivity to `sekai-world.github.io` and `storage.sekai.best`.

## Data sources

- Card and character metadata: [sekai-world/sekai-master-db-diff](https://github.com/sekai-world/sekai-master-db-diff) (fetched fresh on every run; no local cache)
- Card images: `storage.sekai.best` (Project Sekai JP assets)
