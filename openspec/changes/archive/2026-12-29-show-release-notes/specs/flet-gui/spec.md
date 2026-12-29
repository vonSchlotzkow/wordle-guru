# Spec Delta

## ADDED Requirements

### Requirement: Surface app version, in-work status, and release notes in GUI
The Flet GUI SHALL surface the current application version and an unobtrusive in-work indicator (when unreleased entries exist) across wide and compact viewports without cluttering the Assist board, and SHALL open a scrollable release-notes dialog displaying the current version, in-work (unreleased) entries, and full release history.

#### Scenario: Wide viewport shows clickable version and subtle in-work indicator
- **WHEN** the GUI renders on a wide, tall viewport
- **THEN** the header displays the resolved application version (and a subtle in-work badge when unreleased entries exist) as an interactive control that opens the release-notes dialog without taking extra vertical space from the guessing and suggestions panes

#### Scenario: Compact or mobile viewport keeps the bar slim while keeping notes accessible
- **WHEN** the GUI renders in narrow or short (compact) mode
- **THEN** the compact header bar provides a compact info/release-notes icon button (visually distinguished when in-work entries exist) to open the release-notes dialog without crowding the bar, and the resolved application version is also visible when the settings panel is expanded

#### Scenario: Viewing version, in-work entries, and full release notes in the dialog
- **WHEN** the user activates the version or info/release-notes control
- **THEN** a scrollable dialog opens displaying the current application version, an "In Work (Unreleased)" section listing all unreleased categories when unreleased entries exist, and the full released history grouped by version and category, and closing the dialog preserves all guesses, hints, and input text

#### Scenario: Graceful dialog state when release notes are unavailable
- **WHEN** the user opens the release-notes dialog in an unbuilt environment where bundled release notes are missing
- **THEN** the dialog still displays the current application version and a readable fallback message without crashing
