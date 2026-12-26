# Spec Delta

## ADDED Requirements

### Requirement: Web-compatible async dictionary loading
The Flet GUI SHALL load dictionaries asynchronously via the Flet event loop (`page.run_task`) when running on web/Pyodide (`emscripten`), while continuing to use non-blocking background execution on desktop platforms, keeping stale-request protection and error reporting consistent across both.

#### Scenario: Loading on web/Pyodide without threads
- **WHEN** the GUI loads or reloads a dictionary in a browser/WASM environment
- **THEN** it schedules an async task instead of spawning an OS thread, shows the loading indicator while awaiting the wordlist, discards stale responses from superseded requests, and populates suggestions or shows a readable error when finished

#### Scenario: Loading on desktop platforms
- **WHEN** the GUI loads or reloads a dictionary on a native desktop platform
- **THEN** dictionary loading continues to run off the UI thread without blocking user input
