# Proposal

## Why

Wordle Guru currently exposes its solver logic only through a `cyclopts` CLI (`wordle-guru suggest`) alongside an incomplete, hardcoded Flet prototype in `src/wordle_guru/gui/main.py`. Users need interactive Assist-mode interfaces—both a desktop/web **Flet GUI** and a full-screen **Textual TUI**—driven by one shared core session and shared Rich renderables, with lightweight optional packaging per frontend.

## What Changes

- Extract presentation-independent suggestion ranking and an Assist-mode session model into core modules (`services.py` and `session.py`) so CLI, TUI, and GUI behave identically.
- Extract shared pure-Rich renderables (`rich_render.py`) from `cli.py` (hint style mapping, guess/hint panel, and suggestions table) so both the CLI and Textual TUI reuse the same formatting without coupling either to the other's framework.
- Complete the **Flet GUI** (`src/wordle_guru/gui/`) for v1 Assist mode only, replacing hardcoded placeholders with live dictionary loading, interactive guess/hint tile toggling, settings controls, and ranked suggestions; fix module-import side effects (`ft.run(main)` running at import time).
- Add a **Textual TUI** (`src/wordle_guru/tui/`) for v1 Assist mode only, mirroring the GUI workflow with keyboard and mouse support, interactive tile toggling, selectable suggestions that prefill the next guess, non-blocking dictionary loading, and shared Rich rendering.
- **BREAKING**: Restructure packaging in `pyproject.toml` so each frontend lives in its own optional dependency extra using current releases:
  - Core: `diskcache>=5.6.4`, `httpx>=0.29.0`
  - `[cli]`: `cyclopts>=5.10.0`, `rich>=15.0.0`
  - `[tui]`: `textual>=8.2.8`, `rich>=15.0.0`
  - `[gui]`: `flet>=1.2.0`
  - Console scripts: `wordle-guru`, `wordle-guru-tui`, `wordle-guru-gui`
- Keep **Play mode** out of scope for v1 (Assist mode only across both GUI and TUI).

## Capabilities

### New Capabilities
- `assist-core`: Shared word suggestion ranking and UI-agnostic Assist-mode session state (settings, guess/hint rows, tile cycling, undo/remove/reset, candidate count, ranked suggestions).
- `rich-rendering`: Shared pure-Rich renderables (`HINT_STYLES`, guess/hint panel, suggestions table) reused by both the CLI and the Textual TUI.
- `textual-tui`: Full-screen interactive Textual TUI for Assist mode with keyboard/mouse tile toggling, settings controls, selectable suggestions, non-blocking dictionary loading, and headless tests.
- `flet-gui`: Interactive Flet GUI for Assist mode replacing the static prototype, with live settings, guess input, clickable tile state cycling, ranked suggestions, non-blocking dictionary loading, and safe module entry point.
- `packaging`: Optional dependency extras (`[cli]`, `[tui]`, `[gui]`), current dependency floors, graceful missing-extra error handling, and console script entry points for all three frontends.

### Modified Capabilities
- None (no existing specs under `openspec/specs/`).

## Impact

- **Code**:
  - New: `src/wordle_guru/session.py`, `src/wordle_guru/rich_render.py`, `src/wordle_guru/tui/__init__.py`, `src/wordle_guru/tui/main.py`, `src/wordle_guru/gui/__init__.py`
  - Modified: `src/wordle_guru/services.py`, `src/wordle_guru/cli.py`, `src/wordle_guru/gui/main.py`, `pyproject.toml`, `uv.lock`, `README.md`
  - Tests: unit tests for `assist-core` and `rich-rendering`, headless Textual pilot tests, and GUI logic/import tests under `tests/`.
- **Dependencies**: Moves `flet` out of core dependencies into `[gui]`, adds `[tui]` with `textual` and `rich`, and updates version floors to recent PyPI releases (`flet>=1.2.0`, `textual>=8.2.8`, `rich>=15.0.0`, `cyclopts>=5.10.0`, `diskcache>=5.6.4`, `httpx>=0.29.0`).
- **Systems / Workflow**: Users installing only the base package or `[cli]`/`[tui]` no longer pull Flet; Flet builds/runs use `--extra gui` (or `pip install wordle-guru[gui]`).
