# Spec Delta

## ADDED Requirements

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
