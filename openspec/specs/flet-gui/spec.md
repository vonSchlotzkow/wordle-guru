# flet-gui Specification

## Purpose

Provides an interactive desktop/web Flet GUI for Wordle Guru Assist mode replacing the static prototype, with live dictionary filtering, clickable tile hints, and safe module entry points.

## Requirements

### Requirement: Live Assist-mode GUI
The Flet GUI SHALL provide v1 Assist mode only (omitting Play mode controls), with live settings controls (language selector for available dictionaries, ASCII-only toggle, word length control from 1 to 10), an interactive guess/hint tile board, a next-guess input with submit button/Enter handling, undo/reset controls, a remaining-candidate counter, and a suggestions table showing up to 50 ranked suggestions by default.

#### Scenario: Startup without hardcoded sample data
- **WHEN** the GUI launches
- **THEN** no hardcoded placeholder guesses or suggestions (`WUMME`, `EMMER`, `ULKIG`) are shown; instead the default dictionary (`de`, length `5`, ASCII-only) loads off the UI thread with a loading indicator and populates the suggestions table when ready

#### Scenario: Submitting a guess and cycling tile hints
- **WHEN** the user enters a valid-length guess and clicks add or presses Enter, then clicks any letter tile
- **THEN** the guess row appears with all-absent (`.`) tiles, clicking a tile cycles `.` -> `o` -> `x` -> `.` with matching color feedback, and the remaining count and suggestions table update immediately

#### Scenario: Selecting a suggestion
- **WHEN** the user clicks/taps a row in the suggestions table
- **THEN** the next-guess input is populated with that word without auto-submitting or forcing input focus (avoiding unwanted mobile keyboard pop-ups)

#### Scenario: Invalid guess and dictionary errors
- **WHEN** the user submits a guess with mismatched length or dictionary loading fails
- **THEN** a visible error/validation message is displayed and the GUI remains usable without crashing

#### Scenario: Undo and reset controls
- **WHEN** the user clicks undo or reset
- **THEN** undo removes the last guess row and reset clears all guess rows, refreshing the remaining count and suggestions table

### Requirement: Import-safe GUI entry point
Importing the GUI module SHALL NOT start the Flet event loop or open a window; launching occurs only through the explicit entry point function or `__main__` execution.

#### Scenario: Importing the GUI module in tests or scripts
- **WHEN** code imports the GUI module
- **THEN** no window opens, no event loop starts, and both the Flet page callback and console script runner are available as callables

### Requirement: Web-compatible async dictionary loading
The Flet GUI SHALL load dictionaries asynchronously via the Flet event loop (`page.run_task`) when running on web/Pyodide (`emscripten`), while continuing to use non-blocking background execution on desktop platforms, keeping stale-request protection and error reporting consistent across both.

#### Scenario: Loading on web/Pyodide without threads
- **WHEN** the GUI loads or reloads a dictionary in a browser/WASM environment
- **THEN** it schedules an async task instead of spawning an OS thread, shows the loading indicator while awaiting the wordlist, discards stale responses from superseded requests, and populates suggestions or shows a readable error when finished

#### Scenario: Loading on desktop platforms
- **WHEN** the GUI loads or reloads a dictionary on a native desktop platform
- **THEN** dictionary loading continues to run off the UI thread without blocking user input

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
