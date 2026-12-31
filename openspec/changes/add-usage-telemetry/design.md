# Design

## Context

`wordle-guru` ships three user-facing frontends spanning four runtimes: a short-lived synchronous CLI (`src/wordle_guru/cli.py`), a long-lived Textual TUI (`src/wordle_guru/tui/main.py`), a native desktop Flet GUI (`src/wordle_guru/gui/main.py`), and a static browser/WASM Flet GUI built on Pyodide (`sys.platform == "emscripten"`) and deployed to GitHub Pages via `.github/workflows/pages.yml`.

Two existing architectural patterns directly constrain and simplify this change:
1. **Minimal cross-platform dependencies**: `pyproject.toml` keeps `httpx>=0.29.0` in `[project.dependencies]` across all platforms while omitting `diskcache` and `platformdirs` on `emscripten`. `src/wordle_guru/services.py` already abstracts native `httpx` vs browser `pyodide.http.pyfetch`.
2. **Build-generated package resources**: `pyproject.toml` uses Hatchling hooks (`hatch-vcs` and `reno-structured-output`) to generate gitignored files (`src/wordle_guru/_version.py` and `src/wordle_guru/resources/release_notes.json`), and both `.github/workflows/pages.yml` and `noxfile.py` (`build_web`) run `uv build --wheel` immediately before `flet build web` so build-generated files are packaged into `app.zip`.

See `proposal.md` for motivation and `specs/` for behavioral contracts.

## Goals / Non-Goals

**Goals:**
- Support OpenPanel and/or PostHog (both commercial cloud and self-hosted deployments) simultaneously or independently using only base URL + public write-only token pairs.
- Keep all connection details completely out of source control and source distributions (`sdist`), injecting them exclusively at build time into wheels and static web bundles.
- Add zero new runtime dependencies and stay fully compatible with `sys.platform == "emscripten"` (Pyodide).
- Guarantee metadata-only payloads, persisted anonymous identity with seamless ephemeral fallback, strict runtime opt-out honoring, and fail-silent non-blocking delivery across all four runtimes.

**Non-Goals:**
- User identification (PII, accounts, emails), session replay, feature flags, A/B testing, or error stack-trace / crash reporting.
- Bundling server-side private credentials (such as OpenPanel `client-secret` or PostHog Personal API keys) into client artifacts.
- Runtime configuration of endpoints via user-facing CLI flags or GUI settings dialogs (only runtime opt-out is exposed to end users).
- Tracking per-click letter tile hint cycles (`tile_cycled`) or capturing user-typed guess/word strings.

## Decisions

### 1. Build-Time Config Injection via Custom Hatchling Build Hook
- **Decision**: Add a repository-root `hatch_build.py` wired via `[tool.hatch.build.hooks.custom]` in `pyproject.toml` that reads build-time environment variables (`WORDLE_GURU_OPENPANEL_URL`, `WORDLE_GURU_OPENPANEL_TOKEN`, `WORDLE_GURU_POSTHOG_URL`, `WORDLE_GURU_POSTHOG_TOKEN`, and optional `WORDLE_GURU_DEPLOY_CHANNEL`) and writes a gitignored JSON resource at `src/wordle_guru/resources/telemetry_config.json` during `wheel` builds.
- **Stale-file and `sdist` hygiene**:
  - When building an `sdist`, the hook does not emit credentials and excludes `src/wordle_guru/resources/telemetry_config.json` from the source archive.
  - When building a `wheel`, if valid provider pairs exist, the hook writes `telemetry_config.json` and registers it in `build_data["force_include"]` (ensuring Hatchling includes it even though it is gitignored). If no valid provider pair is present in the environment, the hook deletes any pre-existing local `telemetry_config.json` so stale credentials from an earlier local build never leak into subsequent unconfigured builds or `flet build web` runs.
- **Static web bundle reuse**: Because `.github/workflows/pages.yml` and `noxfile.py` (`build_web`) already run `uv build --wheel` right before `flet build web`, the exact same hook populates `src/wordle_guru/resources/telemetry_config.json` for `app.zip` without a separate web-only config mechanism.
- **Alternatives considered**:
  - *Runtime static `telemetry.json` fetched alongside `index.html`*: Would only cover web, leaving CLI/TUI/desktop wheels with a separate mechanism and adding an extra startup HTTP round-trip on web.
  - *Generated Python module (like `_version.py`)*: Works, but a JSON resource loaded via `importlib.resources` mirrors `release_notes.json`, avoids dynamic code generation/linting edge cases, and is trivial to validate and mock in tests.

### 2. Direct JSON HTTP Adapters Instead of Vendor SDKs
- **Decision**: Implement lightweight provider adapters inside a single `src/wordle_guru/telemetry.py` module using existing `httpx` (native) and `pyodide.http.pyfetch` (`emscripten`).
- **Rationale**: PostHog's official Python SDK adds extra transitive dependencies (`requests`, `backoff`, `python-dateutil`) and spawns background threads incompatible with Pyodide/WASM; OpenPanel's ecosystem centers on JS/Node SDKs. Both providers expose tiny, stable JSON HTTP ingestion endpoints.
- **Wire formats & URL normalization**:
  - Base URLs are stripped of whitespace and trailing slashes, and validated to use `http://` or `https://`.
  - **OpenPanel**: `POST <base_url>/track` (if the user already provided a URL ending in `/track`, avoid duplicating `/track`) with headers `Content-Type: application/json`, `openpanel-client-id: <token>`, and `User-Agent: wordle-guru/<version> (<platform>)` (on native; browser sets `User-Agent`/`Origin` automatically under `pyfetch`). JSON body:
    ```json
    {
      "type": "track",
      "payload": {
        "name": "<event_name>",
        "profileId": "<anon_uuid>",
        "properties": { "...": "..." }
      }
    }
    ```
  - **PostHog**: `POST <base_url>/i/v0/e/` (avoiding duplication if URL already ends with `/i/v0/e` or `/capture`) with header `Content-Type: application/json` and JSON body:
    ```json
    {
      "api_key": "<token>",
      "event": "<event_name>",
      "distinct_id": "<anon_uuid>",
      "properties": { "...": "..." },
      "timestamp": "<ISO-8601 UTC>"
    }
    ```
  - **Why PostHog `/i/v0/e/` over `/i/v1/analytics/events`**: `/i/v0/e/` works identically on PostHog US Cloud (`https://us.i.posthog.com`), EU Cloud (`https://eu.i.posthog.com`), and all self-hosted PostHog versions (including deployments predating Capture v1), and passing `api_key` in the JSON body avoids extra `Authorization` CORS preflight failures on custom self-hosted reverse proxies.

### 3. Persisted Anonymous Identity with Ephemeral Fallback & Opt-Out Gate
- **Decision**: Evaluate runtime opt-out **before** loading or persisting any anonymous ID:
  - **Native opt-out**: Opted out if `DO_NOT_TRACK` is set to a non-empty value other than `"0"` / `"false"` (case-insensitive), or `WORDLE_GURU_TELEMETRY` is set to `"0"`, `"false"`, `"off"`, or `"no"` (case-insensitive).
  - **Web/WASM opt-out**: Opted out if `js.window.navigator.doNotTrack` is `"1"` or `"yes"` (case-insensitive), or `js.window.navigator.globalPrivacyControl` is truthy (wrapped in `try/except`).
- **Identity persistence**:
  - **Native**: Read/write a UUIDv4 string in `Path(platformdirs.user_data_dir("wordle-guru")) / "telemetry_id"` (lazy-importing `platformdirs`, matching `services.py`). Using `user_data_dir` avoids losing the anonymous ID whenever OS or user cache directories (`user_cache_dir`) are cleared.
  - **Web/WASM**: Read/write a UUIDv4 string under `js.window.localStorage` key `"wordle_guru_anon_id"`.
  - **Fallback**: Any `OSError`, `ValueError`, `ImportError`, `AttributeError`, or JS `SecurityError` (e.g. read-only container, restricted sandbox, browser private mode) silently falls back to an in-memory UUIDv4 generated once for the process/page lifetime.

### 4. Runtime-Specific Non-Blocking Dispatch & Lifecycle Flush
- **CLI (short-lived sync process)**:
  - Each command emits at most one `cli_command_executed` event upon completion (wrapping execution so both success and handled failures can record metadata without altering exit codes or tracebacks).
  - Dispatches synchronously (or via a short-lived worker) with a strict HTTP timeout (`<= 1.0s` total budget, e.g., `timeout=0.8s` per request with both providers sent concurrently via lightweight threads if both are configured, joined up to `1.0s`) so short-lived CLI commands remain responsive even when offline or behind a blackholed firewall.
- **TUI (`WordleGuruTUI`) and Desktop GUI (`WordleGuruApp` native)**:
  - Expose a `TelemetryClient` with a bounded background daemon worker thread + bounded in-memory queue (e.g. max 64 events; drop newest if full) using a reusable `httpx.Client(timeout=2.0)`.
  - On app unmount/close (or `atexit` best-effort), flush pending events up to a short cap (`<= 0.5s`) without hanging shutdown.
- **Static Web GUI (`WordleGuruApp` on `emscripten` / `page.web`)**:
  - Dispatch each event asynchronously using `pyodide.http.pyfetch` scheduled via Flet's `page.run_task(...)` (falling back to `asyncio.create_task` if an event loop is running). No OS threads are created.
- **Testability**: Allow injecting a custom `TelemetryClient` (or fake/recorder transport) into `WordleGuruTUI`, `WordleGuruApp`, and CLI helpers so unit tests never perform real network calls and cleanly verify emitted event names and metadata-only payloads.

### 5. Frontend Instrumentation Surface & Metadata-Only Contract
- Every event includes common properties: `frontend` (`cli` | `tui` | `gui_desktop` | `gui_web`), `app_version`, `platform` (`sys.platform`), `python_version` (`f"{sys.version_info.major}.{sys.version_info.minor}"`), and optional `deploy_channel` (when injected at build time).
- **Event catalog**:
  - CLI: `cli_command_executed` (`command`, `lang`, `wordlength`, `asciionly`, `guess_count`, `matching_count`, `top_x_set`, `in_work`, `as_json`, `success`).
  - TUI & GUI: `app_started` (`lang`, `wordlength`, `asciionly`, `viewport_mode`), `dictionary_loaded` (`lang`, `wordlength`, `asciionly`, `word_count`, `duration_ms`), `dictionary_load_failed` (`lang`, `wordlength`, `asciionly`, `error_type`), `settings_changed` (`lang`, `wordlength`, `asciionly`, `changed_fields`), `guess_submitted` (`lang`, `wordlength`, `guess_count`, `remaining_count`), `guess_removed` (`guess_count`, `remaining_count`), `guess_undone` (`guess_count`, `remaining_count`), `session_reset` (`cleared_guess_count`), `suggestion_selected` (`rank`, `remaining_count`), `release_notes_opened` (`has_unreleased`).
- `suggestion_selected` resolves the 1-based `rank` from `self.session.suggestions` rather than sending the selected word string. Per-click `tile_cycled` events are intentionally omitted to avoid high-volume noise (5-10 clicks per guess).

### 6. GitHub Pages Workflow Channel Gating
- In `.github/workflows/pages.yml`, pass build-time telemetry environment variables to the `Generate version and release notes metadata` (`uv build --wheel`) step **only** when `steps.channel.outputs.name` is `release` or `prerelease` (reading from repository `vars.*` / `secrets.*`, e.g., `WORDLE_GURU_OPENPANEL_URL`, `WORDLE_GURU_OPENPANEL_TOKEN`, `WORDLE_GURU_POSTHOG_URL`, `WORDLE_GURU_POSTHOG_TOKEN`, plus `WORDLE_GURU_DEPLOY_CHANNEL=${{ steps.channel.outputs.name }}`).
- Pull request previews (`pr-<N>`) leave telemetry env vars unset by default so preview testing does not pollute production analytics and fork PRs continue working without secrets.

### 7. Three-State Telemetry Status Display
- **Decision**: Expose `TelemetryConfig.provider_names` and a side-effect-free `TelemetryClient.status_label(*, compact: bool = False) -> str` helper so every frontend reports three mutually distinct states without creating ID storage, threads, or network requests:
  - **Not configured**: `"Telemetry: not configured"` (compact: `"Telemetry: unconfigured"`)
  - **Configured & enabled**: `"Telemetry: on (<providers>)"` (compact: `"Telemetry: on"`)
  - **Configured but opted out**: `"Telemetry: off (opted out)"` (compact: `"Telemetry: opted out"`)
- **Frontend placement**:
  - Flet GUI appends `status_label()` to `suggestions_area.status_text` and `status_label(compact=True)` to `settings_area.compact_status_text`.
  - Textual TUI appends `status_label()` to `#status-bar`.
  - CLI includes `status_label()` in `suggest`'s console status log.

## Risks / Trade-offs

- **[Public visibility of build-injected tokens]** → Wheels and static `app.zip` bundles can be unpacked by end users. Mitigation: document clearly that only public write-only ingestion tokens (OpenPanel write-only `client-id`, PostHog `phc_` project token) must be used—never server secrets or personal API keys.
- **[Self-hosted CORS restrictions on static web GUI]** → Browser `fetch` from GitHub Pages (`https://<owner>.github.io`) to a self-hosted OpenPanel or PostHog instance will fail if the self-hosted server/proxy blocks cross-origin `POST` requests or `openpanel-client-id` headers. Mitigation: failures are caught silently so the web app remains unaffected; document required CORS headers (`Access-Control-Allow-Origin`, `Access-Control-Allow-Headers: Content-Type, openpanel-client-id`) for self-hosted deployments in `README.md`.
- **[OpenPanel client mode requirement for native CLI/TUI]** → OpenPanel projects configured in strict server-only mode require `openpanel-client-secret`, which must not be embedded in client distributions. Mitigation: target OpenPanel's write-only client mode (`openpanel-client-id` only) and document this requirement clearly in `README.md`.
- **[CLI latency vs. dropped events on slow networks]** → Bounding CLI flush to `<= 1.0s` means events may be dropped on very slow or captive-portal networks. Mitigation: acceptable trade-off to preserve crisp CLI UX; telemetry is best-effort by design.
- **[Hatch build hook touching gitignored resource during local dev]** → Running `uv build --wheel` locally with telemetry env vars leaves `src/wordle_guru/resources/telemetry_config.json` on disk until the next unconfigured build. Mitigation: the file is gitignored, excluded from `sdist`, and automatically deleted by the build hook whenever a subsequent build runs without provider env vars.

## Migration Plan

1. Add `hatch_build.py`, `.gitignore` entry, and `[tool.hatch.build.hooks.custom]` configuration in `pyproject.toml`.
2. Implement `src/wordle_guru/telemetry.py` and unit tests covering config loading, identity persistence/fallback, opt-out, and OpenPanel/PostHog HTTP dispatch across native and `emscripten` runtimes.
3. Instrument CLI, TUI, and Flet GUI with injected/mockable telemetry clients and add frontend tests verifying metadata-only payloads and failure isolation.
4. Update `.github/workflows/pages.yml` to wire optional repo vars/secrets for `release` and `prerelease` channels (no-op if repository secrets/vars are unset, so deployment remains backwards-compatible until configured).
5. Document build-time environment variables, self-hosted/cloud examples, and user opt-out controls in `README.md`, and add a Reno release note.
6. **Rollback**: Clearing repository telemetry variables/secrets immediately disables telemetry in all subsequent builds with zero code changes.
