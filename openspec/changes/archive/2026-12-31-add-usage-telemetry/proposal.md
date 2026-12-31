# Proposal

## Why

`wordle-guru` now ships across three frontends and four runtimes (CLI, Textual TUI, native Flet GUI, and the static Flet/Pyodide web app on GitHub Pages), but currently has no visibility into which frontends, languages, word lengths, or Assist-mode workflows are used or encountering dictionary errors. Adding optional, privacy-preserving usage telemetry that supports OpenPanel and/or PostHog (both self-hosted and commercial cloud offerings) enables deploy-time observability without storing credentials in source code or adding third-party SDK dependencies.

## What Changes

- Introduce a core `usage-telemetry` module supporting OpenPanel and PostHog via direct JSON HTTP ingestion using existing core transports (`httpx` on native runtimes and `pyodide.http.pyfetch` on `emscripten`/WASM), configurable for both commercial cloud and self-hosted URLs.
- Support independent multi-sink configuration so OpenPanel, PostHog, or both may be active simultaneously when their respective URL and public write-only token pairs are injected at build time, while remaining a strict no-op when unconfigured.
- Inject telemetry connection details exclusively at build time via a custom Hatchling build hook into a gitignored package resource (`src/wordle_guru/resources/telemetry_config.json`), excluded from source distributions (`sdist`), cleaned on unconfigured builds, and automatically bundled into wheels and static Flet web builds (`app.zip`).
- Wire GitHub Pages deployment workflow (`.github/workflows/pages.yml`) to inject telemetry URL/token settings and deploy channel metadata for release (`/`) and pre-release (`/next`) builds while leaving pull-request previews (`/pr/<N>`) unconfigured by default.
- Enforce a metadata-only, privacy-first telemetry model: persist an anonymous UUIDv4 distinct ID locally (native user data directory or browser `localStorage`) with automatic fallback to an ephemeral per-session UUID, never emit user-typed guesses/words or PII, and honor runtime opt-out signals (`DO_NOT_TRACK`, `WORDLE_GURU_TELEMETRY`, and browser DNT/GPC on web).
- Instrument the CLI (`wordle-guru`), Textual TUI (`wordle-guru-tui`), and Flet GUI (`wordle-guru-gui` desktop and static web) with non-blocking, fail-silent lifecycle and interaction events.
- Surface a side-effect-free telemetry status indicator across the GUI, TUI, and CLI status output that clearly distinguishes **not configured**, **configured (enabled)**, and **configured but opted out**.

## Capabilities

### New Capabilities
- `usage-telemetry`: Provider-agnostic, metadata-only usage monitoring supporting OpenPanel and/or PostHog (cloud and self-hosted), persisted anonymous identity with ephemeral fallback, runtime opt-out honoring, three-state telemetry status reporting (not configured, configured/enabled, or configured but opted out), fault-tolerant native/WASM HTTP dispatch, and CLI command instrumentation.

### Modified Capabilities
- `packaging`: Add build-time telemetry configuration injection via a Hatchling build hook (without storing credentials in source control or `sdist` and without adding runtime dependencies) and wire release/pre-release channel injection in the GitHub Pages deployment workflow.
- `flet-gui`: Emit non-blocking, metadata-only usage telemetry events across desktop and static web/Pyodide Flet GUI interactions without blocking rendering or failing on network errors, and display three-state telemetry status in wide and compact status bars.
- `textual-tui`: Emit non-blocking, metadata-only usage telemetry events across Textual TUI lifecycle and Assist-mode interactions without blocking terminal responsiveness or failing on network errors, and display three-state telemetry status in the status bar.

## Impact

- **Build & Packaging**: `pyproject.toml`, new `hatch_build.py`, `.gitignore`, `noxfile.py` (uses existing `uv build --wheel` step before `flet build web`), `.github/workflows/pages.yml`.
- **Core & Frontends**: New `src/wordle_guru/telemetry.py`, instrumentation hooks in `src/wordle_guru/cli.py`, `src/wordle_guru/tui/main.py`, and `src/wordle_guru/gui/main.py`.
- **Dependencies**: Zero new runtime dependencies (`httpx`, `platformdirs`, and Pyodide `pyfetch`/`js` are already available in their respective environments).
- **Tests & Docs**: New unit/integration tests for build hook, config loading, identity/opt-out, OpenPanel/PostHog wire payloads, and CLI/TUI/GUI instrumentation; documentation of build-time variables and opt-out controls in `README.md`; Reno release note for the user-facing change.
