# Spec Delta

## ADDED Requirements

### Requirement: Responsive small-screen and keyboard-aware layout
The Flet GUI SHALL adapt its layout to both viewport width and effective height (viewport height reduced by any reported bottom view inset such as a virtual keyboard) so that guesses so far, suggestions, and the next-guess input remain usable across desktop, mobile portrait, landscape, and virtual-keyboard-open states.

#### Scenario: Wide and tall viewport preserves side-by-side layout
- **WHEN** the viewport is wide (`>= 720px`) and has ample effective height (`>= 500px`)
- **THEN** the GUI displays the title, full settings controls, and side-by-side guessing and ranked suggestions table panes

#### Scenario: Narrow portrait viewport stacks vertically with collapsible settings
- **WHEN** the viewport is narrow (`< 720px`) and has ample effective height (`>= 500px`)
- **THEN** the GUI hides the redundant title line, collapses settings behind a slim summary/action bar with Undo, Reset, and a settings toggle (collapsed by default), stacks guesses above a compact scrollable suggestions table, and pins the next-guess input and submit button at the bottom

#### Scenario: Narrow and short viewport (virtual keyboard open) keeps all three core elements visible
- **WHEN** the viewport is narrow (`< 720px`) and its effective height is constrained (`< 500px`), whether from a shrunk viewport or a reported bottom view inset
- **THEN** the GUI keeps the slim header bar, a scrollable compact guess board, a horizontally scrollable strip of ranked suggestion chips, and the next-guess input with submit button simultaneously visible

#### Scenario: Tapping a suggestion chip prefills without forcing focus
- **WHEN** the user taps a suggestion chip in the compact horizontal strip
- **THEN** the next-guess input is populated with that word and any previous validation error is cleared without auto-submitting or forcing input focus

#### Scenario: Wide but short viewport keeps side-by-side layout without excessive chrome
- **WHEN** the viewport is wide (`>= 720px`) and its effective height is constrained (`< 500px`)
- **THEN** the GUI hides the redundant title line, collapses settings behind the slim summary/action bar, and keeps compact guessing and suggestions panes side by side

#### Scenario: Expanding collapsible settings on small screens
- **WHEN** the user toggles the settings button in narrow or short mode
- **THEN** the language, ASCII-only, and word-length controls expand for adjustment and can be collapsed again without losing session guesses or input text

#### Scenario: Auto-scaling guess tiles for narrow screens and long words
- **WHEN** guess rows are rendered on a narrow or short viewport, including word lengths from 1 to 10
- **THEN** tile dimensions scale down to fit available width (and cap height when effective height is constrained) down to a usable minimum tap size, and rows that still exceed available width scroll horizontally instead of clipping or overflowing

#### Scenario: Hiding empty validation errors in compact modes
- **WHEN** no guess validation error is active in narrow or short mode
- **THEN** the validation error area occupies no vertical space
