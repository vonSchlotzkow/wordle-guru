# Design

## Context

See `proposal.md` for motivation. In `src/wordle_guru/gui/main.py`:

- `SuggestionArea` currently places `self.table = ft.DataTable(...)` inside a scrolling `ft.Column(controls=[self.table], scroll=ft.ScrollMode.AUTO, expand=True)` with `table.scroll` left as `None` (default non-scrolling mode).
- `WordleGuruApp._build_suggestion_rows()` already sets `on_tap=lambda _e, word=suggestion.word: self.select_suggestion(word)` on each `ft.DataRow`.
- In the installed Flet 1.2.0 API, `ft.DataRow.on_tap`, `ft.DataRow.on_double_tap`, `ft.DataRow.on_secondary_tap`, and `ft.DataRow.on_secondary_tap_down` are documented as **"Used only in scrolling mode, when `DataTable.scroll` is set."**
- `WordleGuruApp.select_suggestion(word)` sets `self.guessing_area.next_guess.value = word`, clears `error_text`, and calls `self._safe_update()`, without focusing the input.

## Goals / Non-Goals

**Goals:**
- Ensure clicking/tapping anywhere on a suggestion row reliably prefills `next_guess` on desktop, web, and mobile.
- Keep scrolling smooth with a fixed header row.
- Avoid forcing focus on `next_guess` so mobile users do not get an unexpected on-screen keyboard pop-up.

**Non-Goals:**
- Double-click-only takeover (reserved for TUI's cursor/Enter model).
- Focusing `next_guess` or auto-submitting on tap.
- Adding selection checkboxes (`on_select_change`) to the suggestions table.
- Changing Textual TUI behavior or `AssistSession`.

## Decisions

### Decision 1: Enable `DataTable` scrolling mode and keep `DataRow.on_tap`
Set `scroll=ft.ScrollMode.AUTO` and `expand=True` directly on `SuggestionArea.table`, placing `self.table` directly in `SuggestionArea.content`'s `ft.Column` (removing the redundant outer scrolling `ft.Column` wrapper). Keep `on_tap=lambda _e, word=suggestion.word: self.select_suggestion(word)` on each `ft.DataRow`, with `on_double_tap` and `on_select_change` unset.

- **Rationale**: Per Flet 1.2.0 docs, `DataTable` in scrolling mode fills its parent with a bounded height (via `expand=True`), keeps the header row fixed, and activates `DataRow.on_tap` across the full row width. Single-tap is standard on mobile/touch and low-risk because it only prefills the input without submitting.
- **Alternative considered**: Wiring `DataRow.on_double_tap` to mirror Textual's second-click activation. Rejected because double-tap is awkward and less discoverable on mobile/web touchscreens.
- **Alternative considered**: Putting `on_tap` on each `ft.DataCell` while keeping `DataTable.scroll=None`. Rejected because it duplicates the handler across all three cells, leaves padding/gaps unresponsive, and misses the fixed header benefit of scrolling mode.
- **Alternative considered**: Adding `on_select_change`. Rejected because in Flet `DataTable` that renders a checkbox column.

### Decision 2: Prefill only (do not focus `next_guess`)
Leave `WordleGuruApp.select_suggestion(word)` synchronous and prefill-only (`next_guess.value = word`, clear `error_text`, call `_safe_update()`), without calling `next_guess.focus`.

- **Rationale**: Requested explicitly for mobile friendliness; tapping a suggestion lets the user inspect or change their pick without triggering an on-screen keyboard every time.

## Risks / Trade-offs

- **Table column sizing/layout in scrolling mode** → `DataTable` with `scroll=ft.ScrollMode.AUTO` and `expand=True` needs a bounded height from its parent `Column` (which already has `expand=True`). Verify manually that the table fills the suggestions pane, scrolls cleanly, and has a visible fixed header with no clipping.
- **Touch scrolling vs. accidental taps** → Flutter's gesture arena normally suppresses `on_tap` during scroll drags; verify on touch/mobile web if possible.
