# Spec Delta

## ADDED Requirements

### Requirement: Platform-aware dictionary caching
The system SHALL store persistent dictionary and calculation caches under the OS user cache directory on native platforms (never inside a relative `.local-cache/` folder in the repository or working directory), avoid creating cache directories at module import time, and fall back to an in-memory cache on browser/WASM (`emscripten`) runtimes.

#### Scenario: Importing core services creates no local cache directory
- **WHEN** the services module is imported on a native platform
- **THEN** no `.local-cache/` directory is created in the current working directory

#### Scenario: Native cache location uses user cache directory
- **WHEN** a dictionary is fetched or processed on a native platform
- **THEN** cache files are stored inside the OS-appropriate user cache directory for `wordle-guru` rather than the working directory

#### Scenario: In-memory caching on browser/WASM
- **WHEN** dictionary fetches or processing run under `emscripten`
- **THEN** results are cached in memory for the current session without opening disk-backed SQLite/file caches

### Requirement: Async dictionary loading
The system SHALL provide asynchronous dictionary fetching and processing so browser/WASM and async frontends can load remote wordlists without blocking the event loop, while preserving existing synchronous functions for CLI, TUI, and desktop callers.

#### Scenario: Async fetch returns processed words
- **WHEN** a caller awaits the async processed-dictionary loader for a language, word length, and ASCII setting
- **THEN** it fetches the remote dictionary asynchronously (caching raw and processed results according to the platform cache), parses and filters it identically to the synchronous loader, and returns the matching word list

#### Scenario: Async fetch surfaces HTTP errors
- **WHEN** the remote dictionary request fails asynchronously
- **THEN** an exception is raised without crashing or poisoning the cache with empty data
