# Spec Delta

## ADDED Requirements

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
