# Spec Delta

## MODIFIED Requirements

### Requirement: Reuse shared Rich rendering
The TUI SHALL reuse the shared Rich rendering helpers for displaying styled guess/hint feedback summaries and formatting suggestion data where applicable, showing the multi-line guess/hint summary panel by default on tall terminals (`>= 28` rows) while allowing it to be collapsed/hidden by default on short terminals (`< 28` rows) so interactive guesses, suggestions, and input remain usable.

#### Scenario: Styled guess/hint history summary
- **WHEN** one or more guesses are active and the terminal has at least 28 rows
- **THEN** the TUI displays the styled guess/hint summary produced by the shared Rich renderable alongside or within the interactive board

#### Scenario: Styled guess/hint history summary hidden by default on short terminals
- **WHEN** one or more guesses are active and the terminal has fewer than 28 rows
- **THEN** the multi-line Rich summary panel is hidden by default to avoid duplicating the interactive guess board (while remaining updated and toggleable on demand)

## ADDED Requirements

### Requirement: Responsive small-terminal layout
The TUI SHALL adapt its layout on terminal resize using width and height breakpoints so that guesses so far, suggestions, and the next-guess input remain usable on standard `80x24` terminals as well as narrower split-pane or mobile terminals.

#### Scenario: Wide and tall terminal uses side-by-side full layout
- **WHEN** the terminal is at least 80 columns wide and at least 28 rows tall
- **THEN** the TUI displays the full settings bar, multi-row guess tiles, the Rich summary panel, and side-by-side guessing and suggestions panes

#### Scenario: Short terminal switches to compact tiles and single-row settings bar
- **WHEN** the terminal has fewer than 28 rows (including standard `80x24`)
- **THEN** the TUI uses single-row compact guess tiles, collapses empty validation errors to zero height, and collapses the multi-row settings bar into a single-row summary/action bar that can be expanded on demand

#### Scenario: Narrow terminal stacks guessing and suggestions vertically
- **WHEN** the terminal is narrower than 80 columns
- **THEN** the TUI collapses the settings bar into a single-row summary/action bar and stacks the guessing pane above the suggestions pane so neither pane is horizontally crushed

#### Scenario: Expanding and collapsing settings in compact modes
- **WHEN** the user activates the settings toggle button or keybinding in a narrow or short terminal
- **THEN** the full language, word-length, and ASCII-only controls become visible for editing and can be collapsed again without losing guesses or input text

#### Scenario: Suggestions pane width stays bounded on wide terminals
- **WHEN** the terminal is at least 80 columns wide
- **THEN** the suggestions pane leaves sufficient horizontal room in the guessing pane for typical and longer words without squeezing tiles out of view
