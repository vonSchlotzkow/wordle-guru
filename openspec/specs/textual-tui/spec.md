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
The TUI SHALL reuse the shared Rich rendering helpers for canonical guess/hint tile colors and formatting suggestion data where applicable, displaying each active guess once using the interactive colored letter-tile board without a duplicate text summary panel.

#### Scenario: Styled guess/hint history summary
- **WHEN** one or more guesses are active in the TUI
- **THEN** each guess is displayed once as a row of colored uppercase letter tiles using the shared hint-state color palette from the Rich rendering module, with no duplicate Rich summary panel below the board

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

### Requirement: Surface app version, in-work status, and release notes in TUI
The Textual TUI SHALL display the current application version and an unobtrusive in-work indicator when unreleased entries exist without adding vertical clutter to the Assist board, provide a keyboard-accessible scrollable release-notes modal screen, and support `--version` on the `wordle-guru-tui` console script.

#### Scenario: Header shows version and subtle in-work indicator
- **WHEN** the TUI launches on a build that has unreleased release-note entries
- **THEN** the header displays the resolved application version and a subtle in-work indicator without consuming additional rows of the guessing or suggestions area

#### Scenario: Header omits in-work indicator on tagged releases
- **WHEN** the TUI launches on a build with no unreleased release-note entries
- **THEN** the header displays the resolved application version without an in-work indicator

#### Scenario: Opening and dismissing the release-notes modal
- **WHEN** the user activates the release-notes keybinding (`n`)
- **THEN** a scrollable modal screen opens displaying the current app version, an "In Work (Unreleased)" section (when unreleased entries exist), and the full release history grouped by version and category, and pressing `Escape` or `q` (or activating its close action) dismisses the modal and returns focus to the Assist board without losing guesses or input

#### Scenario: Printing version from the TUI CLI entry point
- **WHEN** the user runs `wordle-guru-tui --version`
- **THEN** the command prints the resolved application version and exits with status 0 without launching the full-screen terminal app

### Requirement: Non-blocking metadata-only usage telemetry in TUI
The Textual TUI SHALL emit metadata-only usage telemetry events (`frontend="tui"`) for startup and Assist-mode interactions asynchronously off the UI thread without blocking terminal responsiveness, leaking user-entered words, or surfacing network errors.

#### Scenario: TUI startup and dictionary lifecycle events
- **WHEN** the Textual TUI mounts and loads a dictionary (or encounters a dictionary load failure)
- **THEN** it emits `app_started` (with active settings and layout mode) and `dictionary_loaded` (with language, word length, ASCII-only flag, word count, and duration) or `dictionary_load_failed` (with error type) without blocking terminal rendering

#### Scenario: TUI Assist-mode interaction events omit words and noisy tile clicks
- **WHEN** the user changes settings, submits a valid guess, removes or undoes a guess, resets the session, selects a suggestion row, or opens the release-notes modal
- **THEN** the TUI emits the corresponding metadata-only event (`settings_changed`, `guess_submitted`, `guess_removed`, `guess_undone`, `session_reset`, `suggestion_selected` with rank only, or `release_notes_opened`) without including guess or word strings and without emitting per-click tile-cycle events

#### Scenario: TUI status bar distinguishes telemetry states
- **WHEN** the TUI updates its status bar
- **THEN** the status text explicitly distinguishes all three telemetry states: not configured, configured and active (listing active provider names), and configured but opted out
