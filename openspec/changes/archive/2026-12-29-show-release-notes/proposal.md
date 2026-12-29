# Proposal

## Why

Users running `wordle-guru` across the Flet GUI (including GitHub Pages releases, `/next/` pre-releases, and PR previews), Textual TUI, and CLI currently have no built-in way to see what changed in a release or what unreleased work is included in a pre-release build—and static Flet web builds fall back to `"dev"` because `wordle-guru` distribution metadata is absent inside `app.zip`. Bundling structured Reno release notes via `reno-structured-output` (`>=0.7.0rc2`) alongside a build-generated version module makes exact version info, current in-work changes, and full release history available offline across all three frontends with zero extra runtime dependencies.

## What Changes

- Configure Hatchling build hooks in `pyproject.toml` to generate and bundle `src/wordle_guru/resources/release_notes.json` (via `reno-structured-output>=0.7.0rc2`) and `src/wordle_guru/_version.py` (via `hatch-vcs`), keeping both generated files gitignored while tracking `src/wordle_guru/resources/.keep`.
- Update `noxfile.py` (`build_web`) and `.github/workflows/pages.yml` so fresh `_version.py` and `release_notes.json` artifacts are generated before `flet build web` runs, ensuring deployed static web builds (`/`, `/next/`, `/pr/<N>/`) bundle the real version and release notes.
- Add a shared runtime module (`src/wordle_guru/release_notes.py`) using only the Python standard library (`importlib.resources`, `json`) to resolve the current app version, load bundled structured release notes with graceful fallback when unbuilt, classify unreleased (`meta.released == false`) vs. released (`meta.released == true`) entries, and normalize rST note text for clean display.
- Add shared Rich release-notes rendering helpers in `src/wordle_guru/rich_render.py`.
- Expose app version, in-work (unreleased) entries, and full release notes across all frontends while keeping interactive Assist boards uncluttered:
  - **CLI** (`wordle-guru`): expose `--version` via Cyclopts and add a `release-notes` subcommand supporting `--in-work` / `--unreleased` filtering and `--json` output.
  - **TUI** (`wordle-guru-tui`): display version and a subtle `in-work` indicator in the header when unreleased entries exist, add a keybinding (`n`) opening a scrollable `ModalScreen` showing app version, in-work entries, and full release history, and add `--version` CLI support.
  - **GUI** (`wordle-guru-gui` & static web): show a clickable version/notes control (with a subtle `in-work` badge when unreleased entries exist) in desktop view and a compact info button in mobile/compact view (with version inside expanded settings), opening a scrollable `ft.AlertDialog` displaying app version, in-work entries, and full release history.

## Capabilities

### New Capabilities
- `release-notes`: Bundled app version resolution, stdlib-only loading and classification of `reno-structured-output` JSON (separating unreleased in-work entries from released history with clean text normalization), and CLI version/release-notes commands.

### Modified Capabilities
- `packaging`: Generate and bundle `_version.py` (`hatch-vcs`) and `release_notes.json` (`reno-structured-output>=0.7.0rc2`) via Hatchling build hooks with zero additional runtime dependencies, and ensure static Flet web builds (local and CI) generate and package fresh version and release-notes artifacts.
- `rich-rendering`: Provide shared Rich renderables for displaying current app version, in-work (unreleased) entries, and full structured release notes.
- `textual-tui`: Surface app version and a subtle in-work indicator in the TUI header, provide a keybinding-triggered scrollable release-notes modal screen, and support `--version` on `wordle-guru-tui`.
- `flet-gui`: Surface app version and a subtle in-work indicator without cluttering wide or compact/mobile layouts, and provide a scrollable release-notes dialog displaying app version, in-work entries, and full release history.

## Impact

- **Build & Packaging**: `pyproject.toml` (`[build-system].requires`, `[tool.hatch.build.hooks.vcs]`, `[tool.hatch.build.hooks.reno-structured-output]`), `.gitignore`, `src/wordle_guru/resources/.keep`, `noxfile.py`, `.github/workflows/pages.yml`.
- **Runtime Core & Rendering**: New `src/wordle_guru/release_notes.py`; updated `src/wordle_guru/rich_render.py`. Zero new runtime dependencies (`httpx`, plus `diskcache`/`platformdirs` outside `emscripten` remain unchanged).
- **Frontends**: `src/wordle_guru/cli.py`, `src/wordle_guru/tui/main.py`, `src/wordle_guru/gui/main.py`.
- **Tests**: Unit and integration tests for release-notes parsing/fallback, version resolution, Rich rendering, CLI commands, TUI modal/header/`--version`, GUI dialog/badges (wide & compact), and packaging/web bundle verification.
