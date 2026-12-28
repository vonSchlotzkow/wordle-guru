# Proposal

## Why

The Flet GUI currently wires `on_tap` on `ft.DataRow` without enabling `ft.DataTable.scroll`, which Flet 1.2.0 requires for row gesture handlers (`on_tap`, `on_double_tap`, etc.) to fire at all—leaving suggestion selection broken on desktop, web, and mobile. Unlike the keyboard-driven Textual TUI (where first click moves the row cursor and a second click on the highlighted row emits `RowSelected`), single-tap prefill without focusing is more straightforward and touch-friendly for the GUI because it works cleanly on mobile without triggering unwanted on-screen keyboards or zoom/double-tap gestures.

## What Changes

- Enable scrolling mode (`scroll=ft.ScrollMode.AUTO`, `expand=True`) directly on `SuggestionArea.table` and remove the redundant outer scrolling `ft.Column` wrapper so Flet 1.2.0 dispatches `DataRow.on_tap` across the full row width and keeps the header row fixed while scrolling.
- Keep `on_tap` on each suggestion `ft.DataRow` in `WordleGuruApp._build_suggestion_rows` to call `select_suggestion(word)` (prefilling `guessing_area.next_guess` and clearing `error_text`), without auto-submitting or focusing the input field.
- Update GUI tests in `tests/test_gui.py` to verify `DataTable` scrolling mode, row `on_tap` wiring and prefill behavior without auto-submission, and that `on_double_tap`/`on_select_change` remain unset.
- Update and check off the suggestion-selection item in `BACKLOG.md` and record a concise Reno release note.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `flet-gui`: Clarify the `Live Assist-mode GUI` requirement's `Selecting a suggestion` scenario to specify that a single click/tap prefills the next-guess input without auto-submitting or forcing input focus (better suited for mobile/touch).

## Impact

- Affected code: `src/wordle_guru/gui/main.py` (`SuggestionArea`).
- Affected tests: `tests/test_gui.py`.
- Affected docs/notes: `BACKLOG.md`, new Reno note under `releasenotes/notes/`.
- No changes to `assist-core`, `textual-tui`, `rich-rendering`, `packaging`, or dependencies.
