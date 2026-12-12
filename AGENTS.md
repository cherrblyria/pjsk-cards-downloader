# AGENTS.md

The downloader is a Python package (`pjsk_cards_downloader/`), not a single script. `pjskImageBenchmark.py` is a separate helper that deliberately duplicates the fetch logic. Core runtime has no third-party deps; Pillow is optional (theme symlinks), PyInstaller is build-only. `pyproject.toml` is the manifest; `flake.nix` only provides a dev shell. No lint, format, or typecheck config.

## Commands

- Full suite (from repo root, no install needed): `python3 -m unittest test_pjskCardsDownloader`
- Single test: `python3 -m unittest test_pjskCardsDownloader.FilterTests.test_spoilers_skipped_within_selected_characters`
- `nix develop` gives Python + Pillow + PyInstaller; otherwise `python3 -m pip install -e ".[pillow]"`. Without Pillow, 6 theme tests skip.
- Build the onefile binary: `python3 -m pip install -e ".[build]"` then `python3 -m PyInstaller --noconfirm --clean pjsk-cards-downloader.spec` → `dist/pjsk-cards-downloader`.
- Smoke-test downloads with `--dry-run` or `--limit N`. Never run a full download with an output directory inside the repo.

## Layout and flow

- `cli.py:main()` is the real entrypoint: argparse → fetch two master-JSON files → filter parsing → `build_tasks()` → `process_task()` on a `ThreadPoolExecutor`.
- Entry points: `python3 -m pjsk_cards_downloader`, console script `pjsk-cards-downloader`, and thin `pjskCardsDownloader.py` compat shim. All work; prefer the first two.
- `__init__.py` re-exports the public API so old `import pjskCardsDownloader as dl` still works — keep re-exports in sync when adding or moving functions.
- Module ownership: `config.py` constants, `util.py` log, `filters.py` parsing/aliases, `http.py` client/retries, `themes.py` classification + symlinks, `cards.py` tasks/download/dry-run.
- `launcher.py` exists only as the PyInstaller entry point (a top-level script cannot use `__main__.py`'s relative imports) — don't delete it as dead code.
- Tests stay at repo root so the documented unittest command keeps working; fixtures are offline. `docs/index.md` is the detailed CLI reference (the top-level `README.md` is a short entry point) — update it when flags/defaults change.

## Gotchas

- Version is duplicated in `pjsk_cards_downloader/config.py:VERSION` and `pyproject.toml`; keep them in sync.
- Default output is `~/Wallpapers/Project Sekai`, outside the repo. A full run writes thousands of files; only use throwaway paths for experiments.
- Runtime needs network: metadata from `sekai-world.github.io/sekai-master-db-diff`, images from `storage.sekai.best`. `--dry-run`, `--list-characters`, and `--list-units` still fetch metadata.
- 404s are expected for unreleased cards; rerunning later picks them up. Existing non-empty files are skipped, so runs are resumable.
- HTTP is the hand-rolled `HttpClient` in `http.py` (`http.client`, keep-alive, retries/backoff) — reuse it rather than adding a client library.
- `--split-by-theme` writes relative `Dark/` and `Light/` symlinks in the output dir's *parent*, not inside it. Conflicting regular files are warned about, never overwritten. Source installs exit early if Pillow is missing; the binary bundles it.
- Output filenames are sanitized card prefixes plus variant. Duplicate card titles get `_<card id>` appended, with the lowest ID keeping the bare name; changing that ordering or sanitization orphans existing files and causes re-downloads.
- `ONLY_AFTER_TRAINING_ASSETS` is a hardcoded list of cards with no normal artwork. Keep it as data.
- `-r`/`-ch` accept comma-separated tokens; whitespace splits arguments, so full names must be quoted as one argument (`-ch "hinomori shiho"`).
- CI (`.github/workflows/build.yml`) is Linux-only: tests + binary on `v*` tags or manual dispatch, then artifact upload and release attachment. Don't build release binaries by hand.
- Commits use Conventional Commits; history uses scope `pjskCardsDownloader`, e.g. `feat(pjskCardsDownloader): ...`.
