# Design

## Context

See `proposal.md` for motivation and scope. Current state and constraints discovered in the codebase:

- **Flet GUI** (`src/wordle_guru/gui/main.py`, `flet 1.2.0`):
  - Always renders a title, wrapped `SettingsArea`, and a side-by-side `ft.Row([guessing_area, VerticalDivider, suggestions_area])`.
  - Guess tiles are fixed `52x52px` (`spacing=6`) plus a remove `IconButton` (~48px), overflowing half-screen mobile panes and 6-10 letter words.
  - Flet 1.2.0 exposes `page.width`, `page.height`, `page.on_resize`, `page.media` (`PageMediaData.view_insets.bottom`), and `page.on_media_change`. On web browsers, virtual keyboards sometimes shrink `page.height` while leaving `view_insets.bottom` at `0`; on native mobile, `view_insets.bottom` reports keyboard height.
  - `tests/test_gui.py` checks that `app.suggestions_area.table` has `scroll == ft.ScrollMode.AUTO`, `expand is True`, and is a child of `app.suggestions_area.content.controls`.
- **Textual TUI** (`src/wordle_guru/tui/main.py`, `textual 8.2.8`):
  - `#settings-bar` holds default 3-row `Select` and `Button` widgets in a non-wrapping `Horizontal` (~63+ cols wide, 3 rows tall).
  - `#suggestions-pane` has a fixed `width: 38`, leaving only 42 cols at `80x24` and 12 cols at `50x20`.
  - `.guess-row` is 4 rows tall (3-row `TileButton` + 1-row margin) and `#rich-summary` duplicates guesses underneath via `rich_render.render_guess_hint()` (a 3-row-per-guess `Panel`). `#validation-error` always reserves 1 row even when empty.
  - `tests/test_tui.py` runs at Textual's default `80x24` viewport and inspects `app.query_one("#rich-summary", Static).content` after adding a guess.

## Goals / Non-Goals

**Goals:**
- Keep guesses, suggestions, and next-guess input usable on small screens and when a mobile virtual keyboard covers much of the GUI viewport.
- Preserve existing wide-desktop layouts and existing test/spec invariants where they do not conflict with small-screen usability.
- Handle both viewport-resize and `view_insets`-based virtual keyboard detection in the Flet GUI.
- Keep responsive layout logic local to `gui/main.py` and `tui/main.py` with minimal, testable helpers.

**Non-Goals:**
- Changing core Wordle filtering, ranking, dictionary loading, or Rich rendering helpers.
- Adding Play mode or changing suggestion ranking limits (`DEFAULT_SUGGESTION_LIMIT = 50`).
- Redesigning the visual theme/color palette beyond spacing, sizing, and responsive structure.

## Decisions

### 1. Orthogonal width/height breakpoints for both frontends
- **GUI**: Compute `is_narrow = width < 720` and `is_short = effective_height < 500`, where `effective_height = height - view_insets_bottom`.
  - When unmounted or when `page.width`/`page.height` is unavailable (e.g., unit tests), default to wide+tall (`is_narrow=False`, `is_short=False`) so existing desktop assumptions and tests stay stable.
  - Listen to both `page.on_resize` and `page.on_media_change` and call a single idempotent layout update method (`update_viewport()` / `_apply_layout_mode()`).
- **TUI**: Override `on_resize(event)` (and apply on `on_mount`) to toggle reactive CSS classes `.narrow` (`width < 80`) and `.short` (`height < 28`) on the `App` / root container.
- *Rationale*: Separate width and height flags handle all four quadrants cleanly (desktop, portrait phone, landscape phone / `80x24`, and narrow phone with virtual keyboard open) without duplicating logic.
- *Alternatives considered*: Single `is_mobile` width-only flag fails on `80x24` terminals and landscape phones; fixed tab-only UI adds extra taps every turn.

### 2. GUI narrow-short mode uses a horizontal suggestion chip strip alongside guesses and input
- In `is_narrow and is_short` (virtual keyboard open on a portrait phone):
  - Hide the title line and collapse `SettingsArea` to a 1-row summary/action bar (`{count} left`, `{lang}/{length}[/A]` badge, Undo, Reset, Settings toggle).
  - Stack vertically: scrollable compact guess board (`expand=True`), horizontal scrollable chip strip (`~40px` tall), pinned `Next guess` + `Add` row.
  - Each chip displays the suggested word (with optional compact styling) and calls `self.select_suggestion(word)` on tap — prefilling `next_guess` without forcing focus or auto-submitting.
- Keep `self.suggestions_area.table` in `self.suggestions_area.content.controls` at all times, simply toggling `self.table.visible` and `self.chip_strip.visible` based on layout mode.
- *Rationale*: All three core workflows remain visible and actionable simultaneously right above the keyboard, with zero extra tab taps, and existing `test_gui.py` assertions on `table` stay valid.
- *Alternatives considered*: Always showing `DataTable` leaves only 1-2 cramped rows above a virtual keyboard; `Guesses | Suggestions` tabs force toggling back and forth every turn.

### 3. GUI collapsible settings keep existing widget references intact
- `SettingsArea` retains `lang_dropdown`, `ascii_checkbox`, `length_label`, `length_slider`, `undo_button`, and `reset_button` as attributes inside an expandable `controls_panel` container.
- In wide+tall mode, the full toolbar is visible. In narrow or short mode, a compact header row displays the remaining count (or status/loading ring), a concise active-settings summary (`DE · 5` / `DE · 5 · ASCII`), compact Undo/Reset icon buttons, and a Settings toggle icon button that expands/collapses `controls_panel` (default collapsed when entering narrow or short mode; preserve user toggle within the same mode if desired).
- *Rationale*: Saves ~160-200px of vertical height on mobile while keeping all callbacks and test attribute access unchanged.

### 4. GUI dynamic tile sizing with minimum tap target and horizontal scroll fallback
- Add a pure helper function `_compute_tile_size(available_width, wordlength, *, is_compact)`:
  - Account for outer padding (`8px` per side in compact modes, `16px` in wide+tall), remove button width (~`36px` compact / `44px` wide), and inter-tile spacing (`4px` compact / `6px` wide).
  - Clamp tile width to `[28, 52]` (and cap at `36` when `is_short` to preserve vertical space for multiple guess rows above the keyboard).
  - Scale tile font size proportionally (`max(14, round(tile_size * 0.5))`).
- Wrap each guess row inside a horizontally scrollable `ft.Row(scroll=ft.ScrollMode.AUTO)` (or `expand` + scroll) so 8-10 letter words on a 320px phone scroll smoothly rather than overflowing or clipping.
- Keep `error_text.visible = bool(error_text.value)` in compact modes (and safe everywhere) so empty error lines take zero vertical space.

### 5. TUI compact CSS, single-row settings bar, and toggleable `#rich-summary`
- Add a 1-row `#compact-settings-bar` (hidden in wide+tall, shown when `.narrow` or `.short`) displaying a concise settings summary (`de | 5 | A`), remaining/loading indicator or compact buttons for `Undo`, `Reset`, and `Cfg` (toggling `#settings-bar` visibility).
- Add keybindings: `c` to toggle settings panel expansion, and `h` to toggle `#rich-summary` visibility on short terminals.
- CSS layout rules driven by `.narrow` and `.short`:
  - Default (wide+tall): `#main-area` horizontal; `#suggestions-pane` width `min(34, 35%)` (using `width: 34; max-width: 35%;` or `width: 32;`) so guessing has plenty of room for 5-10 letter words.
  - `.narrow`: `#main-area { layout: vertical; }`; `#suggestions-pane` gets `width: 1fr; height: 1fr; border-left: none; border-top: solid $surface-lighten-2;`; `#guessing-pane` gets `height: 1fr;` (or balanced split so both board+input and suggestions are visible).
  - `.short`: `.guess-row { height: 1; margin-bottom: 0; }`, `.tile { height: 1; min-width: 3; width: 3; margin-right: 1; border: none; }`, `.remove-row { height: 1; min-width: 3; width: 3; border: none; }`, tighter pane padding (`0 1`), `#rich-summary` hidden unless explicitly toggled on (`.force-visible`), and `#validation-error` `display: none` unless it has text (`.visible`).
  - Keep `#input-row` clean and usable (`height: 3` or compact `height: 1` without tall borders if needed on ultra-short terminals; start with standard `Input` padding/border check at 24 and 20 rows).
  - Note: `#rich-summary.update(...)` still runs whenever guesses change, so its `.content` stays accurate (and existing `test_tui.py` checks keep passing).
- *Rationale*: Reclaims ~12-15 vertical rows on standard `80x24` terminals and eliminates horizontal crushing on `40-60` col panes using native Textual CSS classes.
- *Alternatives considered*: Keeping `render_guess_hint_text()` visible on all short terminals (still costs vertical rows duplicating the 1-row color-coded tiles); `h` toggle keeps Rich summary one keypress away without sacrificing default space.

## Risks / Trade-offs

- **Risk**: `page.media.view_insets.bottom` may behave inconsistently across iOS Safari, Android Chrome, and Flutter Web when the virtual keyboard opens.
  → *Mitigation*: Derive `effective_height = height - view_insets_bottom` and subscribe to both `page.on_resize` and `page.on_media_change`, so either mechanism triggers compact mode. Also test manually on a mobile browser or narrow/short desktop window.
- **Risk**: On very small phones (e.g., `320px` wide) with 10-letter words, even `28px` tiles + remove button exceed the viewport width.
  → *Mitigation*: Horizontal scroll on the guess row prevents clipping while keeping tap targets usable.
- **Risk**: Textual `Button` / `Input` widgets can clip text when forced to `height: 1` if default tall borders remain enabled.
  → *Mitigation*: Explicitly remove button borders (`border: none;`) and verify rendering at `80x24` and `48x20` in Textual pilot tests (checking widget sizes/regions are non-zero and unclipped).
- **Risk**: Switching layout modes while the user has `controls_panel` expanded or text in `next_guess` could lose state or reset expansion unexpectedly.
  → *Mitigation*: Track `_settings_expanded` separately from layout mode transitions (only auto-collapsing when transitioning from wide+tall into compact mode, not on every resize tick), and never clear `next_guess.value` or session entries during relayout.
