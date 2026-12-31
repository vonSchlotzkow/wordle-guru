# usage-telemetry Specification

## Purpose

Provides optional, privacy-preserving, metadata-only usage telemetry across native and browser/WASM runtimes supporting commercial and self-hosted OpenPanel and/or PostHog endpoints configured at build time, including CLI command instrumentation.

## Requirements

### Requirement: Build-time multi-provider telemetry configuration
The system SHALL load telemetry provider configuration exclusively from build-injected package metadata (never from hardcoded connection details in source code) and SHALL independently activate OpenPanel, PostHog, both, or neither depending on which providers have a complete URL and token pair configured.

#### Scenario: No provider configured at build time
- **WHEN** the bundled telemetry configuration is missing, empty, or lacks any complete URL and token pair
- **THEN** usage telemetry operates as a strict no-op without making network requests or logging user-visible warnings

#### Scenario: OpenPanel configured alone (cloud or self-hosted)
- **WHEN** the bundled telemetry configuration provides an OpenPanel URL (such as `https://api.openpanel.dev` or a self-hosted base URL) and a write-only client token
- **THEN** telemetry events are dispatched to `<normalized_base_url>/track` with the `openpanel-client-id` header and JSON payload `{"type": "track", "payload": {"name": ..., "profileId": ..., "properties": ...}}`

#### Scenario: PostHog configured alone (cloud or self-hosted)
- **WHEN** the bundled telemetry configuration provides a PostHog URL (such as `https://us.i.posthog.com`, `https://eu.i.posthog.com`, or a self-hosted base URL) and a project token
- **THEN** telemetry events are dispatched to `<normalized_base_url>/i/v0/e/` with a JSON payload containing `api_key`, `event`, `distinct_id`, `properties`, and an ISO-8601 UTC `timestamp`

#### Scenario: Both OpenPanel and PostHog configured simultaneously
- **WHEN** both OpenPanel and PostHog have valid URL and token pairs configured at build time
- **THEN** each emitted event is dispatched independently to both providers, and a failure or timeout on one provider does not prevent delivery to the other

#### Scenario: Partial provider configuration ignored safely
- **WHEN** a provider has only a URL without a token, or only a token without a URL, or a non-HTTP(S) URL
- **THEN** that provider is treated as unconfigured and skipped without raising an error

### Requirement: Persisted anonymous identity with ephemeral fallback
The system SHALL identify telemetry events with a randomly generated anonymous UUIDv4 distinct identifier persisted locally per user environment, falling back seamlessly to an ephemeral per-session UUIDv4 whenever persistent storage is unavailable or unreadable.

#### Scenario: Native runtime persists anonymous identifier
- **WHEN** telemetry runs on a native platform (CLI, TUI, or desktop GUI) with writable user data storage
- **THEN** a randomly generated UUIDv4 is stored in the OS-appropriate `wordle-guru` user data directory and reused across subsequent launches

#### Scenario: Browser/WASM runtime persists anonymous identifier
- **WHEN** telemetry runs in a browser/WASM (`emscripten`) environment with accessible `localStorage`
- **THEN** a randomly generated UUIDv4 is persisted in `localStorage` and reused across page reloads

#### Scenario: Fallback to ephemeral identifier when storage fails
- **WHEN** persistent storage is unavailable, read-only, corrupted, or blocked (such as private browsing restrictions or permission errors)
- **THEN** the system falls back silently to an in-memory ephemeral UUIDv4 valid for the current process or page session without crashing or blocking startup

### Requirement: Metadata-only payloads and runtime opt-out honoring
The system SHALL emit only non-sensitive metadata properties (never user-typed words, guesses, hint strings, OS usernames, or local filesystem paths) and SHALL suppress all telemetry transmission and identity persistence whenever a runtime opt-out signal is active.

#### Scenario: Metadata-only event properties
- **WHEN** any usage event is emitted
- **THEN** common metadata includes `frontend` (`cli`, `tui`, `gui_desktop`, or `gui_web`), `app_version`, `platform`, `python_version`, and optional `deploy_channel` (when injected at build time), and event payloads exclude user-entered words, guesses, hint strings, or personal identifiers

#### Scenario: Native runtime opt-out via environment variables
- **WHEN** `DO_NOT_TRACK` is set to any non-empty value other than `"0"` (case-insensitive `"false"` excluded as disabled) or `WORDLE_GURU_TELEMETRY` is set to a falsy value (`"0"`, `"false"`, `"off"`, `"no"`, case-insensitive)
- **THEN** telemetry is disabled for the run, no network requests are sent, and no persistent telemetry ID file is created

#### Scenario: Browser/WASM opt-out via browser privacy signals
- **WHEN** running in a browser/WASM environment where `navigator.doNotTrack` indicates opt-out (`"1"` or `"yes"`) or `navigator.globalPrivacyControl` is truthy
- **THEN** telemetry is disabled for the session, no network requests are sent, and no persistent identifier is written to `localStorage`

### Requirement: Three-state telemetry status reporting
The system SHALL expose a side-effect-free telemetry status representation that explicitly distinguishes between **not configured**, **configured and enabled**, and **configured but opted out**, without triggering network requests, worker threads, or identity persistence.

#### Scenario: Status when no telemetry provider is configured
- **WHEN** status is queried on a build with no valid telemetry provider configured
- **THEN** the reported status clearly indicates that telemetry is not configured (for both full and compact formats) without touching persistent storage

#### Scenario: Status when telemetry is configured and active
- **WHEN** status is queried on a build with one or more valid providers configured and no runtime opt-out active
- **THEN** the reported status indicates telemetry is enabled and lists active provider names in full format (and a concise enabled label in compact format)

#### Scenario: Status when telemetry is configured but opted out
- **WHEN** status is queried on a build with one or more valid providers configured while a runtime opt-out signal (`DO_NOT_TRACK`, `WORDLE_GURU_TELEMETRY`, or browser DNT/GPC) is active
- **THEN** the reported status explicitly indicates that telemetry is configured but opted out (distinct from not configured in both full and compact formats) without creating persistent identity storage

### Requirement: Non-blocking and fail-silent cross-runtime delivery
The system SHALL deliver telemetry using native or browser/WASM HTTP transports appropriate to the runtime without blocking user workflows or propagating network, timeout, CORS, or serialization errors to the user.

#### Scenario: Endpoint unreachable or returns an HTTP error
- **WHEN** a configured OpenPanel or PostHog endpoint is offline, times out, rejects CORS, or returns a non-2xx HTTP status
- **THEN** the failure is suppressed silently (debug-logged at most) and the application continues operating normally with unaffected exit codes and UI state

#### Scenario: Cross-runtime HTTP transport selection
- **WHEN** telemetry dispatches an event on a native runtime versus a browser/WASM (`emscripten`) runtime
- **THEN** native runtimes use non-blocking HTTP requests with bounded timeouts and browser/WASM runtimes dispatch asynchronously via the browser fetch transport without spawning OS threads

### Requirement: CLI command usage instrumentation
The CLI (`wordle-guru`) SHALL emit a single metadata-only `cli_command_executed` event upon command execution, report three-state telemetry status in `suggest` status output, and bound any shutdown flush so short-lived CLI commands remain responsive.

#### Scenario: Invoking suggest or wordlist CLI commands
- **WHEN** a user runs `wordle-guru suggest`, `word_list`, `is_in_wordlist`, `letter_frequency`, or `release_notes` with telemetry enabled and not opted out
- **THEN** a single `cli_command_executed` event is emitted with `frontend="cli"`, the command name, relevant metadata (`lang`, `wordlength`, `asciionly`, `guess_count`, `matching_count`, `top_x_set`, `in_work`, `as_json`, `success`), and zero user-typed word or guess values

#### Scenario: CLI suggest status log distinguishes telemetry states
- **WHEN** a user runs `wordle-guru suggest`
- **THEN** the console status log includes the three-state telemetry status distinguishing not configured, configured/enabled (with active provider names), and configured but opted out

#### Scenario: Short-lived CLI exits promptly even when endpoint is slow
- **WHEN** a CLI command finishes while a telemetry endpoint is slow or unreachable
- **THEN** telemetry delivery is bounded by a short timeout (at most 1 second) and the CLI exits with the command's normal exit status
