# Tasks

## 1. Build Hooks & Packaging Configuration

- [x] 1.1 Add `reno-structured-output>=0.7.0rc2` to `[build-system].requires` and configure `[tool.hatch.build.hooks.vcs]` (`version-file = "src/wordle_guru/_version.py"`) and `[tool.hatch.build.hooks.reno-structured-output]` (`output = "src/wordle_guru/resources/release_notes.json"`) in `pyproject.toml`, keeping `[project.dependencies]` unchanged; verify `uv build` (sdist -> wheel) succeeds and embeds both `wordle_guru/_version.py` and `wordle_guru/resources/release_notes.json` inside the built wheel and sdist.
- [x] 1.2 Add `src/wordle_guru/resources/.keep` and ignore `src/wordle_guru/_version.py` and `src/wordle_guru/resources/release_notes.json` in `.gitignore`; verify `git status` reports neither generated file as untracked after a build.
- [x] 1.3 Update `noxfile.py` (`build_web`) and `.github/workflows/pages.yml` to regenerate fresh `_version.py` and `release_notes.json` via Hatchling build hooks before `flet build web` runs; verify a local `nox -s build_web` produces a `build/web/assets/app/app.zip` containing both `wordle_guru/_version.pyc` (with the exact VCS version) and `wordle_guru/resources/release_notes.json`.

## 2. Core Version & Structured Release Notes Loader

- [x] 2.1 Implement `src/wordle_guru/release_notes.py` (stdlib-only: `importlib.resources`, `importlib.metadata`, `json`) providing `app_version()`, typed dataclasses (`NoteCategory`, `ReleaseEntry`, `ReleaseNotes`), `load_release_notes()`, canonical Reno category ordering/labels, `meta.released` classification into `unreleased` vs. `released`, graceful unavailable fallback, and rST-to-display text normalization; verify unit tests in `tests/test_release_notes.py` cover `_version` precedence, `importlib.metadata` and `"dev"` fallbacks, unreleased + released parsing, tagged release with no unreleased entries, missing resource fallback, and text normalization.

## 3. Shared Rich Renderer & CLI Integration

- [x] 3.1 Add `render_release_notes()` to `src/wordle_guru/rich_render.py` to render current app version, `"In Work (Unreleased)"` entries, released history by version/category, `in_work_only=True` mode (including empty in-work message), and unavailable-notes fallback; verify unit tests in `tests/test_rich_render.py` cover all modes.
- [x] 3.2 Update `src/wordle_guru/cli.py` to pass `version=app_version` to `cyclopts.App` (enabling `wordle-guru --version`) and add the `release-notes` subcommand with `--in-work` / `--unreleased` and `--json` flags; verify unit/CLI tests in `tests/test_cli.py` cover `--version`, `release-notes`, `release-notes --in-work`, `release-notes --unreleased`, `release-notes --json`, and missing-notes fallback.

## 4. Textual TUI Integration

- [x] 4.1 Update `src/wordle_guru/tui/main.py` to use shared `app_version()` and `load_release_notes()`, show a subtle `"in-work"` subtitle in `Header` only when unreleased entries exist, add the `n` ("Notes") keybinding pushing a scrollable `ReleaseNotesModal` (`Escape`/`q`/Close dismisses without losing guesses or input), and add `--version` to `wordle-guru-tui`'s argument parser; verify tests in `tests/test_tui.py` cover header version/in-work presence and absence, opening/scrolling/dismissing the modal with state preservation, compact (`80x24` / narrow) behavior, and `main(["--version"])`.

## 5. Flet GUI Integration

- [x] 5.1 Update `src/wordle_guru/gui/main.py` to use shared `app_version()` and `load_release_notes()`, display a clickable version control (with subtle `"in-work"` badge when unreleased entries exist) on the desktop title row, add a compact info/notes icon button in `compact_bar` (with version visible in the expanded settings panel), and open a scrollable `ft.AlertDialog` displaying current version, `"In Work (Unreleased)"` entries, full released history, and graceful unavailable fallback without losing guesses/input; verify tests in `tests/test_gui.py` cover wide and compact viewports, in-work vs. tagged-release indicators, dialog content and open/close state preservation, and missing-notes fallback.

## 6. Release Note & Full Verification

- [x] 6.1 Add a concise Reno release note under `releasenotes/notes/` documenting the bundled version, in-work status, and release notes across GUI, TUI, and CLI, and verify `uv run reno lint` passes.
- [x] 6.2 Run the full automated test suite and linters (`uv run pytest`, `uv run prek run --all-files`, `uv run ty check`) and verify all checks pass cleanly.
