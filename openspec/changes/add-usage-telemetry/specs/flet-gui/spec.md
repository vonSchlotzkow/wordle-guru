# Spec Delta

## ADDED Requirements

### Requirement: Non-blocking metadata-only usage telemetry in GUI
The Flet GUI SHALL emit metadata-only usage telemetry events for startup and Assist-mode interactions across both desktop (`gui_desktop`) and static web/Pyodide (`gui_web`) runtimes without blocking UI responsiveness, leaking user-entered words, or surfacing network errors.

#### Scenario: GUI startup and dictionary lifecycle events
- **WHEN** the Flet GUI mounts and loads a dictionary (or encounters a dictionary load failure)
- **THEN** it emits `app_started` (with active settings and viewport mode) and `dictionary_loaded` (with language, word length, ASCII-only flag, word count, and duration) or `dictionary_load_failed` (with error type), dispatched asynchronously via the Flet event loop on web/Pyodide and off the UI thread on desktop

#### Scenario: Assist-mode interaction events omit words and noisy tile clicks
- **WHEN** the user changes settings, submits a valid guess, removes or undoes a guess, resets the session, selects a suggestion, or opens the release-notes dialog
- **THEN** the GUI emits the corresponding metadata-only event (`settings_changed`, `guess_submitted`, `guess_removed`, `guess_undone`, `session_reset`, `suggestion_selected` with rank only, or `release_notes_opened`) without including guess or word strings and without emitting per-click tile-cycle events

#### Scenario: Status display distinguishes telemetry states across wide and compact modes
- **WHEN** the GUI renders its wide (`status_text`) or compact (`compact_status_text`) status display
- **THEN** both status displays distinguish all three telemetry states: not configured, configured and active (listing active provider names in wide mode and a concise enabled label in compact mode), and configured but opted out
