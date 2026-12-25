# textual-tui Specification

## Purpose

Provides a full-screen interactive terminal UI for Wordle Guru Assist mode with keyboard and mouse support, non-blocking dictionary loading, and shared Rich rendering.

## Requirements

### Requirement: Assist-mode layout and controls
The TUI SHALL present only Assist mode in v1, displaying settings controls (language selector for available dictionaries, word length selector from 1 to 10, ASCII-only toggle), a guess/hint board with interactive tiles, a next-guess input with add action, undo/reset controls, a remaining-candidate counter, and a ranked suggestions view showing up to 50 suggestions by default.

#### Scenario: Initial startup state
- **WHEN** the TUI launches
- **THEN** it loads the default dictionary (`de`, length `5`, ASCII-only) asynchronously without freezing the UI, displays a loading indicator while loading, and populates the remaining count and suggestions once ready

#### Scenario: Adding a guess and toggling tile states
- **WHEN** the user enters a valid-length guess and submits it, then activates (clicks or presses Enter/Space on) individual letter tiles
- **THEN** the guess appears as a row of tiles starting in absent (`.`) state, each tile activation cycles `.` -> `o` -> `x` -> `.`, the shared Rich guess/hint summary updates, and the remaining count and suggestions table refresh immediately

#### Scenario: Selecting a suggestion to prefill next guess
- **WHEN** the user selects/activates a row in the suggestions table
- **THEN** the selected word populates the next-guess input field and focuses it for quick submission

#### Scenario: Invalid guess feedback
- **WHEN** the user submits a guess whose length does not match the current word length
- **THEN** a visible validation message is shown and no row is added

#### Scenario: Undo and reset actions
- **WHEN** the user triggers undo or reset via button or keyboard binding
- **THEN** undo removes the last guess row and reset clears all guess rows, updating the count and suggestions immediately

#### Scenario: Dictionary loading error
- **WHEN** fetching or loading a dictionary fails
- **THEN** the TUI remains responsive, clears the loading state, and displays a readable error message without crashing

### Requirement: Reuse shared Rich rendering
The TUI SHALL reuse the shared Rich rendering helpers for displaying styled guess/hint feedback summaries and formatting suggestion data where applicable.

#### Scenario: Styled guess/hint history summary
- **WHEN** one or more guesses are active in the TUI
- **THEN** the TUI displays the styled guess/hint summary produced by the shared Rich renderable alongside or within the interactive board
