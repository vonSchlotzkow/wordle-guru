# Tasks

## 1. Packaging & Dependencies

- [x] 1.1 Update `pyproject.toml` so `[project.dependencies]` contains only `diskcache>=5.6.4` and `httpx>=0.29.0`, add optional extras `cli = ["cyclopts>=5.10.0", "rich>=15.0.0"]`, `tui = ["textual>=8.2.8", "rich>=15.0.0"]`, and `gui = ["flet>=1.2.0"]`, and register scripts `wordle-guru`, `wordle-guru-tui`, and `wordle-guru-gui`; verify with `uv sync --all-extras --all-groups` and confirm `uv.lock` resolves cleanly.
- [x] 1.2 Update `README.md` with installation and run commands for CLI, TUI, and Flet GUI (including `uv run --extra gui flet run`, `uv run --extra tui wordle-guru-tui`, and `uv run --extra cli wordle-guru`); verify commands match the entry points declared in `pyproject.toml`.

## 2. Shared Assist Core

- [x] 2.1 Add `Suggestion` dataclass and `rank_suggestions(wordlist, matchers, *, limit=None)` to `src/wordle_guru/services.py`, and guard `calculate_frequencies` on empty wordlists; verify with unit tests covering unfiltered ranking, filtered ranking, limit handling, and empty match sets.
- [x] 2.2 Implement `src/wordle_guru/session.py` (`DEFAULT_SUGGESTION_LIMIT = 50`, `HINT_CYCLE`, `GuessEntry`, `AssistSession`) with settings changes (clearing guesses on word-length change), guess validation/lowercasing, tile cycling (`.` -> `o` -> `x` -> `.`), row removal, undo, reset, and cached-wordlist recomputation; verify with unit tests in `tests/test_session.py` covering every scenario in `specs/assist-core/spec.md`.

## 3. Shared Rich Rendering & CLI Integration

- [x] 3.1 Create `src/wordle_guru/rich_render.py` with `HINT_STYLES`, `render_guess_hint`, `render_guess_hint_text`, and `build_suggestions_table` (pure `rich`, no `cyclopts` or `textual` imports); verify with unit tests in `tests/test_rich_render.py` covering style mapping, mismatched-length `ValueError`, row limiting, and empty tables.
- [x] 3.2 Update `src/wordle_guru/cli.py` to delegate filtering/ranking to `services.rank_suggestions` and rendering to `rich_render`, keeping `rich` imports guarded inside the `[cli]` `ImportError` handler; verify `wordle-guru suggest --gh regen .o.x. --top-x 10` works under `cyclopts>=5.10.0` and missing-extra handling exits non-zero.

## 4. Textual TUI

- [x] 4.1 Implement `src/wordle_guru/tui/__init__.py` and `src/wordle_guru/tui/main.py` as an Assist-only Textual app backed by `AssistSession` with a settings bar (languages from `DICTIONARY`, word length `1..10`, ASCII-only toggle), interactive clickable/keyboard-toggleable tile rows, next-guess input + Add, Undo/Reset buttons and keybindings, Rich history summary via `rich_render.render_guess_hint`, selectable `DataTable` (top 50, click/Enter prefills next guess), `@work(thread=True)` dictionary loading with stale-request guard, error banner, and guarded `[tui]` import; verify `wordle-guru-tui --help` or import check succeeds cleanly.
- [x] 4.2 Add headless Textual pilot tests in `tests/test_tui.py` using mocked dictionary loading covering startup loading/populated state, adding a valid guess, invalid-length validation error, cycling tile states and refreshing suggestions + Rich summary, selecting a suggestion to prefill input, undo/reset, and dictionary load errors; verify `pytest tests/test_tui.py` passes.

## 5. Flet GUI

- [x] 5.1 Refactor `src/wordle_guru/gui/__init__.py` and `src/wordle_guru/gui/main.py` on top of the existing `@ft.control` layout to provide Assist mode only (remove Play mode option and hardcoded `WUMME`/`EMMER`/`ULKIG` data), backed by `AssistSession` with live settings, clickable `LetterViz` tiles cycling `.` -> `o` -> `x` -> `.`, Enter/button guess submission, validation/error messaging, Undo/Reset controls, off-UI-thread dictionary loading with stale-request guard and loading indicator, top-50 selectable `DataTable`, and import-safe `main(page: ft.Page)` / `run() -> int` entry points with guarded `[gui]` import; verify API compatibility against installed `flet>=1.2.0` and confirm importing `wordle_guru.gui.main` does not start an event loop.
- [x] 5.2 Add GUI unit tests in `tests/test_gui.py` verifying import safety (no `ft.run` call at import time), callable `main` and `run` entry points, and Assist-state/tile-toggle/suggestion-selection wiring without opening a desktop window; verify `pytest tests/test_gui.py` passes.

## 6. Integration Verification

- [x] 6.1 Run the full test suite (`uv run pytest`), linter (`uv run ruff check .` or `prek` checks on touched files), and type checker (`uv run ty check`), and confirm zero regressions across core, CLI, TUI, and GUI.
- [x] 6.2 Smoke-check `wordle-guru`, `wordle-guru-tui`, and `wordle-guru-gui` entry points resolve to their expected callables and respect `cyclopts 5.x`, `textual 8.x`, and `flet 1.2.x` without import-time side effects.
