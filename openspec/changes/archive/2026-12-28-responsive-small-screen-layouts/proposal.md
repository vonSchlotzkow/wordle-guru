# Proposal

## Why

Both the Flet GUI and Textual TUI currently use fixed side-by-side desktop layouts with unscaled tiles, always-expanded settings controls, and (in the TUI) duplicate multi-line guess summaries. On narrow screens (phones, split terminals) or when a mobile virtual keyboard covers much of the GUI viewport, the three core workflows—viewing guesses so far, reading suggestions, and entering a new guess—overflow, clip, or get pushed off-screen.

## What Changes

- **Flet GUI (`flet-gui`)**:
  - Add responsive layout modes driven by both viewport width and effective height (accounting for virtual keyboard bottom view insets as well as viewport resizes).
  - Switch narrow viewports from side-by-side panes to a vertical layout with a slim header bar, collapsible settings panel (closed by default on narrow/short screens), scrollable guess board, compact suggestions area, and bottom-pinned next-guess input.
  - When narrow and vertically constrained (such as when a mobile virtual keyboard is open), keep guesses, suggestions, and next-guess input simultaneously usable by replacing the tall suggestions table with a compact, horizontally scrollable suggestion chip strip that still prefills the input on tap without forcing focus.
  - Auto-scale guess tiles to fit available row width (with a safe minimum tap target and horizontal scroll fallback for long words) and cap tile height in short viewports.
  - Hide empty validation errors and tighten padding/spacing in narrow or short modes.
- **Textual TUI (`textual-tui`)**:
  - Add responsive layout modes driven by terminal resize events (narrow width and short height breakpoints, including standard 80x24 and smaller split/mobile terminals).
  - Collapse the multi-row settings bar into a single-row summary/action bar in compact modes with an expandable full settings panel on demand.
  - Stack the guessing and suggestions panes vertically on narrow terminals, and keep the suggestions pane width bounded on wide terminals so longer words still fit comfortably.
  - Use compact 1-row guess tiles and collapse empty validation errors on short terminals.
  - Hide the redundant multi-line Rich summary panel by default on short terminals (while keeping its state updated and optionally toggleable via keybinding) so interactive guesses, suggestions, and input remain visible.

## Capabilities

### New Capabilities

_(none)_

### Modified Capabilities

- `flet-gui`: Add responsive small-screen and virtual-keyboard-aware layout requirements, including collapsible settings, auto-scaled tiles, and simultaneous guesses + suggestion chips + input when vertically constrained.
- `textual-tui`: Add responsive narrow/short terminal layout requirements (collapsible single-row settings, vertical stacking when narrow, compact 1-row tiles when short) and clarify that the shared Rich guess/hint summary is shown on tall terminals and may be collapsed/hidden by default on short terminals.

## Impact

- Affected source files: `src/wordle_guru/gui/main.py`, `src/wordle_guru/tui/main.py`
- Affected tests: `tests/test_gui.py`, `tests/test_tui.py`
- Affected specs: `openspec/specs/flet-gui/spec.md`, `openspec/specs/textual-tui/spec.md`
- No changes to core filtering/calculation logic (`assist-core`), Rich renderers (`rich-rendering`), packaging, or dependencies.
- Release notes: add a concise Reno release note under `releasenotes/notes/`.
