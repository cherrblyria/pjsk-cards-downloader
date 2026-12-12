# pjsk-cards-downloader

Download Project Sekai card artwork (WebP by default), organized by character, with optional dark/light wallpaper symlinks. Also includes a small PNG-vs-WebP benchmark helper. Requires Python 3.9+ and an internet connection.

## Quick start

```sh
python3 -m pip install -e .
pjsk-cards-downloader                 # 3★/4★/birthday cards into ~/Wallpapers/Project Sekai

# Or run straight from a checkout, without installing:
python3 -m pjsk_cards_downloader ./cards -r 4
```

Not sure what a filter will select? Add `--dry-run` to preview it without writing anything.

## Documentation

Full usage, options, examples, theming, building the binary, tests, and troubleshooting: [docs/index.md](docs/index.md).

Metadata comes from [sekai-master-db-diff](https://github.com/sekai-world/sekai-master-db-diff); images come from `storage.sekai.best`.
