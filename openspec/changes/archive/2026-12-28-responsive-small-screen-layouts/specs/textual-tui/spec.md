# Spec Delta

## MODIFIED Requirements

### Requirement: Reuse shared Rich rendering
The TUI SHALL reuse the shared Rich rendering helpers for canonical guess/hint tile colors and formatting suggestion data where applicable, displaying each active guess once using the interactive colored letter-tile board without a duplicate text summary panel.

#### Scenario: Styled guess/hint history summary
- **WHEN** one or more guesses are active in the TUI
- **THEN** each guess is displayed once as a row of colored uppercase letter tiles using the shared hint-state color palette from the Rich rendering module, with no duplicate Rich summary panel below the board

## ADDED Requirements

### Requirement: Responsive small-terminal layout
The TUI SHALL adapt its layout on terminal resize using width and height breakpoints so that guesses so far, suggestions, and the next-guess input remain usable on standard `80x24` terminals as well as narrower split-pane or mobile terminals.

#### Scenario: Wide and tall terminal uses side-by-side full layout
- **WHEN** the terminal is at least 80 columns wide and at least 28 rows tall
- **THEN** the TUI displays the full settings bar, multi-row guess tiles, and side-by-side guessing and suggestions panes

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
