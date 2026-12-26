# Design

## Context

See [proposal.md](proposal.md) for motivation and scope. Current repo layout:
- Core logic sits in `src/wordle_guru/model.py` (`LetterState`, `Word`), `src/wordle_guru/calculation.py` (`calculate_hint`, `WordleMatcher`), and `src/wordle_guru/services.py` (`DICTIONARY`, `diskcache` caches in `.local-cache/`, `httpx` fetch, `processed_dictionary`, `calculate_frequencies`, `letter_occurance_probability`, `letter_space_coverage`).
- Filtering and coverage-ranking logic currently lives inside `src/wordle_guru/cli.py` (`suggest`).
- `src/wordle_guru/gui/main.py` is a hardcoded Flet prototype whose last line calls `ft.run(main)` at import time.
- `pyproject.toml` has `flet>=1.0.1` in core dependencies, `cli` extra (`cyclopts>=4.4.1`, `rich>=14.2.0`), and no `tui` extra.
- Code quality checks: `ruff` with `select = ["ALL"]` (pep257 docstrings, few ignores), `ty check`, and `pytest` on Python 3.13/3.14 via `noxfile.py`.

## Goals / Non-Goals

**Goals:**
- One shared Assist-mode state model (`AssistSession`) and ranking helper (`suggest_words`) reused by CLI, TUI, and GUI.
- One pure-Rich module (`rich_render.py`) reused by CLI and Textual TUI with zero `cyclopts` or `textual` imports.
- Parallel, intuitive Assist-mode UX in both Flet GUI and Textual TUI with non-blocking dictionary loading and responsive error handling.
- Optional extras (`[cli]`, `[tui]`, `[gui]`) using recent PyPI releases (`diskcache>=5.6.4`, `httpx>=0.29.0`, `cyclopts>=5.10.0`, `rich>=15.0.0`, `textual>=8.2.8`, `flet>=1.2.0`).
- Import-safe modules so `pytest` can test core, Rich rendering, TUI (via `App.run_test()`), and GUI logic without opening windows or hitting the network.

**Non-Goals:**
- Play mode (secret-word game loop, win/loss tracking) — deferred past v1.
- Migrating `.local-cache/` to `platformdirs` — keep existing cache paths for v1 (separate branch/change).
- Changing `WordleMatcher` or `calculate_hint` semantics.
- Changing dictionary sources beyond exposing `DICTIONARY` keys (note: `"es"` URL typo `es-100l.txt` is noted below as a small verification item, not silently altered without checking).
- Adding corpus-frequency weighting modes — keep letter-space coverage ranking for v1.

## Decisions

### 1. Shared core API (`services.py` + `session.py`)
Add pure helper functions to `services.py`:
- `Suggestion` dataclass (`rank: int`, `coverage: float`, `word: str`) or `tuple[float, str]` — using a small `Suggestion(rank: int, coverage: float, word: str)` dataclass keeps CLI, TUI, and GUI signatures self-documenting.
- `rank_suggestions(wordlist: Sequence[Word], matchers: Sequence[WordleMatcher], *, limit: int | None = None) -> tuple[int, list[Suggestion]]`: filters an already-loaded `wordlist`, computes frequencies/probabilities/coverage, sorts descending, returns `(total_matching_count, suggestions[:limit])`. Separating `rank_suggestions` from `processed_dictionary` guarantees cycling a tile hint never re-fetches or re-parses the dictionary.
- Fix `calculate_frequencies` so `getword` is always safely handled when `wordlist` is empty (return an empty `Counter()` early) to satisfy `ty`/`ruff`.

Add `src/wordle_guru/session.py`:
- `DEFAULT_SUGGESTION_LIMIT = 50`
- `HINT_CYCLE = {LetterState.ABSENT: LetterState.PRESENT, LetterState.PRESENT: LetterState.CORRECT, LetterState.CORRECT: LetterState.ABSENT}`
- `GuessEntry` dataclass (`guess: str`, `hints: list[LetterState]`), with `.hint_str` and `.to_matcher() -> WordleMatcher`.
- `AssistSession`: holds `lang`, `wordlength`, `asciionly`, `entries: list[GuessEntry]`, `wordlist: list[Word]`, `remaining_count: int`, `suggestions: list[Suggestion]`, and `limit: int`.
  - Methods: `set_wordlist(words)`, `set_settings(lang=..., wordlength=..., asciionly=...)` (returns `bool` indicating whether the dictionary must be reloaded; clears `entries` when `wordlength` changes), `add_guess(word)` (validates length, lowercases, defaults to `LetterState.ABSENT`), `cycle_tile(row_index, col_index)`, `remove_guess(row_index)`, `undo()`, `reset()`, `recompute()`.
- **Why**: Both Flet and Textual become thin reactive shells around `AssistSession`, making behavior trivial to unit test without any UI toolkit.
- **Alternative considered**: Duplicating state inside Flet controls and Textual widgets. Rejected because hint-cycling, validation, and word-length reset rules would drift.

### 2. Shared pure-Rich module (`src/wordle_guru/rich_render.py`)
Move Rich formatting out of `cli.py` into `src/wordle_guru/rich_render.py`:
- `HINT_STYLES: dict[LetterState | str, str] = {LetterState.CORRECT: "bold green reverse", LetterState.PRESENT: "yellow reverse", LetterState.ABSENT: "gray bold"}`
- `render_guess_hint(guess: str, hint: str) -> Panel`: validates `len(guess) == len(hint)` (raises `ValueError`), returns `Panel(Text.assemble(*[(g, HINT_STYLES[h]) for g, h in zip(guess, hint, strict=True)]))`.
- `render_guess_hint_text(guess: str, hint: str) -> Text`: helper for compact single-line summaries (useful in TUI without nested panel borders if desired, while `render_guess_hint` matches CLI panels).
- `build_suggestions_table(suggestions: Sequence[Suggestion], *, title: str = "", limit: int | None = None) -> Table`: columns `#`, `Coverage`, `Suggestion` (matching existing CLI styling).
- `cli.py` imports from `rich_render` instead of duplicating styles/table creation.
- `tui/` renders active guess/hint history via `render_guess_hint` / `render_guess_hint_text` inside a `Static` widget (or `RichLog`), while interactive tile toggling uses clickable Textual buttons and selectable suggestions use Textual's `DataTable`.
- **Why**: Zero duplication between CLI and TUI, and `rich_render.py` depends only on `rich` (never `cyclopts` or `textual`).

### 3. Dependency layout & `cyclopts 5.x` compatibility
In `pyproject.toml`:
- `[project.dependencies]`: `diskcache>=5.6.4`, `httpx>=0.29.0`
- `[project.optional-dependencies]`:
  - `cli = ["cyclopts>=5.10.0", "rich>=15.0.0"]`
  - `tui = ["textual>=8.2.8", "rich>=15.0.0"]`
  - `gui = ["flet>=1.2.0"]`
- `[project.scripts]`:
  - `wordle-guru = "wordle_guru.cli:cli"`
  - `wordle-guru-tui = "wordle_guru.tui.main:main"`
  - `wordle-guru-gui = "wordle_guru.gui.main:run"`
- Check `cli.py` against `cyclopts 5.10.0`: `Parameter(n_tokens=2, accepts_keys=False)` remains supported in v5; verify `wordle-guru suggest` and parse-error exit codes (`2` in v5) during implementation.
- Guard optional imports in `tui/main.py` and `gui/main.py` (mirroring `cli.py`'s `try: import ... except ImportError:` pattern) so invoking an uninstalled script logs an actionable install command and exits with code `1`.
- Note on `cli.py`: keep `rich` import inside the `try:` block or after the `cyclopts` check so missing `[cli]` never raises an unhandled `ImportError` on `rich`.

### 4. Textual TUI (`src/wordle_guru/tui/main.py`)
```text
+-------------------------------------------------------------------+
| Header: wordle-guru <version> (Assist)                            |
+-------------------------------------------------------------------+
| [Lang: de v] [Length: 5 v] [x] ASCII only   [Undo] [Reset]        |
| Status: Ready - 1,234 matching words (showing top 50)             |
+----------------------------------+--------------------------------+
| Guessing Area                    | Suggestions (DataTable)        |
|  [W] [U] [M] [M] [E]  [x]        |  # | Coverage | Word           |
|  (click/Space/Enter cycles       |  1 |    0.812 | emmer          |
|   . -> o -> x -> .)              |  2 |    0.794 | ulkig          |
|                                  |  ...                           |
| Rich History Summary             | (Enter/click prefills input)   |
|  render_guess_hint() panels      |                                |
|                                  |                                |
| [ next guess input    ] [ Add ]  |                                |
+----------------------------------+--------------------------------+
| Footer: a Focus input | u Undo | r Reset | q Quit                 |
+-------------------------------------------------------------------+
```
- Dictionary loading runs in a `@work(thread=True)` worker, checking a monotonic request counter before applying results so fast language/length switches never overwrite newer state with stale responses.
- Tile widgets are `Button` controls styled via CSS classes (`state-absent`, `state-present`, `state-correct`) so both mouse clicks and keyboard focus + Enter/Space toggle states cleanly.
- A `Static` summary widget renders the shared `render_guess_hint` output for all active guesses.
- Selecting a row in `DataTable` (`on_data_table_row_selected`) writes that word into the guess `Input` and focuses it.
- Keep `main() -> int` as the entry point and `if __name__ == "__main__": raise SystemExit(main())`.

### 5. Flet GUI (`src/wordle_guru/gui/main.py`)
Build on the existing `@ft.control` structure (`SettingsArea`, `GuessingArea`, `SuggestionArea`, `WordGuess`, `LetterViz`, `WordleGuruApp`):
- Remove the Play/Assist mode dropdown (Assist-only in v1; label header/subtitle accordingly).
- `SettingsArea`: language `Dropdown` populated from `sorted(DICTIONARY.keys())`, `Checkbox("ASCII only")` (inverted from the prototype's "Include special characters" or labeled clearly and mapped to `asciionly`), word-length `Slider(min=1, max=10, divisions=9, value=5)` updating on change/change_end.
- `GuessingArea`: renders `AssistSession.entries` as `WordGuess` rows where each `LetterViz` tile is clickable (`ft.Container` with `on_click`) cycling `.` -> `o` -> `x` -> `.` with distinct colors (grey / amber-orange / green), plus `Undo` and `Reset` buttons, validation error text, and `TextField` supporting both Enter (`on_submit`) and the Add button.
- `SuggestionArea`: shows remaining candidate count, loading indicator (`ft.ProgressRing`) during dictionary fetches, and `ft.DataTable` (rank, coverage, word) up to 50 rows where clicking a row prefills the next-guess field.
- Dictionary loading runs in a background thread via `page.run_thread(...)` (or `asyncio.to_thread` depending on Flet 1.2's idiomatic async handler) with a monotonic request id to discard stale results.
- **Entry point fix**: remove bare module-level `ft.run(main)`. Expose `main(page: ft.Page)` (compatible with `flet run`) and `run() -> int` (calling `ft.run(main)` for `wordle-guru-gui`), plus `if __name__ == "__main__": raise SystemExit(run())`.

### 6. Ruff & typing hygiene
- Because `pyproject.toml` enforces `select = ["ALL"]` and `ty check`, write docstrings (PEP 257), full type annotations, and clean exception handling from the start in all new/modified modules.
- Update `README.md` with `uv sync --extra ...` / `uv run --extra ...` commands for CLI, TUI, and GUI (including `uv run --extra gui flet run`).

## Risks / Trade-offs

- **`flet 1.2.0` API differences vs `1.0.1` prototype** -> Verify `@ft.control`, `ft.run`, `ft.DataTable` row click handler, and background thread/async updates directly against installed `flet 1.2.0` during implementation and adjust control APIs as needed.
- **`cyclopts 5.10.0` breaking changes** -> CLI parse errors now exit with code `2` and command matching is stricter; verify all existing CLI commands (`word-list`, `suggest`, `is-in-wordlist`, `letter-frequency`) work and pass tests.
- **Large unfiltered dictionaries (e.g., `de` / `en` when `wordlength` changes or `asciionly=False`)** -> Filtering and scoring tens of thousands of words runs fast in Python, and capping displayed rows to 50 keeps both Flet `DataTable` and Textual `DataTable` snappy. Dictionary fetch/parse stays off the UI thread with stale-request guards.
- **Relative `.local-cache/` path** -> Running `wordle-guru-gui` or `wordle-guru-tui` from a different working directory creates `.local-cache/` there. Acceptable for v1 per non-goals; follow-up `platformdirs` work can relocate it cleanly.
- **`"es"` dictionary URL typo (`es-100l.txt`)** -> Existing code in `services.py` has `es-100l.txt`. Leave unchanged unless verified during implementation, and ensure failed fetches surface cleanly in the UI error banner instead of crashing.
- **`flet build` reads `[project.dependencies]`** -> With Option A (`flet` in `[gui]`), `flet build` may need explicit dependency configuration later if mobile/desktop packaging is pursued. Document in `README.md`.

## Migration Plan

1. Update `pyproject.toml` extras/version floors and run `uv sync --all-extras --all-groups` to refresh `uv.lock`.
2. Add core helpers (`services.py`, `session.py`) and `rich_render.py`; update `cli.py` to use them.
3. Implement `tui/main.py` and refactor `gui/main.py` as thin frontends over `AssistSession`.
4. Add tests (unit tests for `session`, `rank_suggestions`, `rich_render`; headless Textual pilot tests; GUI import/wiring tests), verify `pytest`, `ruff check`, `ty check`, and smoke-check entry points.
5. Rollback is straightforward via git (single branch change; no persisted data schema changes).
