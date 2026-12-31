# Tasks

## 1. Build-Time Configuration Injection

- [x] 1.1 Add `hatch_build.py` custom Hatchling build hook, wire `[tool.hatch.build.hooks.custom]` in `pyproject.toml`, and add `src/wordle_guru/resources/telemetry_config.json` to `.gitignore`, ensuring wheel builds generate and `force_include` the resource from `WORDLE_GURU_OPENPANEL_URL`, `WORDLE_GURU_OPENPANEL_TOKEN`, `WORDLE_GURU_POSTHOG_URL`, `WORDLE_GURU_POSTHOG_TOKEN`, and optional `WORDLE_GURU_DEPLOY_CHANNEL`, unconfigured wheel builds remove any stale local file, and `sdist` builds exclude `telemetry_config.json`; verify via `uv build --wheel` and `uv build --sdist` inspection that credentials appear only in configured wheels and never in `sdist` or `git status`.
- [x] 1.2 Add automated build-hook tests in `tests/test_telemetry_build.py` covering configured single-provider (OpenPanel or PostHog), dual-provider, partial/invalid env vars, stale-file cleanup on unconfigured rebuilds, and `sdist` exclusion; verify `uv run pytest tests/test_telemetry_build.py` passes.

## 2. Core Usage Telemetry Module

- [x] 2.1 Implement `src/wordle_guru/telemetry.py` with build-injected JSON config loading via `importlib.resources`, base URL validation/normalization for commercial and self-hosted OpenPanel (`<base>/track` + `openpanel-client-id`) and PostHog (`<base>/i/v0/e/` + JSON `api_key`), and independent multi-sink resolution (OpenPanel, PostHog, both, or strict no-op); verify with unit tests in `tests/test_telemetry.py` that config parsing, URL normalization, and wire payloads match both provider schemas.
- [x] 2.2 Implement runtime opt-out checks (`DO_NOT_TRACK`, `WORDLE_GURU_TELEMETRY`, and browser `navigator.doNotTrack` / `navigator.globalPrivacyControl` on `emscripten`) evaluated prior to ID persistence, plus persisted anonymous UUIDv4 storage (`platformdirs.user_data_dir("wordle-guru")` on native and `js.window.localStorage` on `emscripten`) with silent fallback to an ephemeral per-session UUIDv4; verify with unit tests in `tests/test_telemetry.py` covering persistence, reuse, read-only/blocked-storage fallback, and opt-out suppression without creating ID storage.
- [x] 2.3 Implement non-blocking, fail-silent event dispatch and bounded flush in `src/wordle_guru/telemetry.py` supporting native synchronous/bounded CLI delivery (`<= 1.0s`), native background daemon queue delivery for long-lived UIs, and async `pyodide.http.pyfetch` delivery on `emscripten`, attaching common metadata (`frontend`, `app_version`, `platform`, `python_version`, optional `deploy_channel`) and isolating per-provider failures; verify with unit tests in `tests/test_telemetry.py` covering single/dual fan-out, provider failure isolation, timeouts, and `emscripten` async dispatch without OS threads.
- [x] 2.4 Expose side-effect-free three-state telemetry status formatting (`Telemetry: not configured` / compact `Telemetry: unconfigured`, `Telemetry: on (<providers>)` / compact `Telemetry: on`, and `Telemetry: off (opted out)` / compact `Telemetry: opted out`) in `src/wordle_guru/telemetry.py`; verify with unit tests in `tests/test_telemetry.py` covering all three states in full and compact formats without creating persistent ID storage.

## 3. CLI Instrumentation

- [x] 3.1 Instrument `src/wordle_guru/cli.py` commands (`suggest`, `word_list`, `is_in_wordlist`, `letter_frequency`, `release_notes`) to emit a single metadata-only `cli_command_executed` event (`frontend="cli"`) with command name, settings/count metadata, and success status while ensuring user-typed words/guesses are never included and delivery timeouts never alter exit behavior; verify with unit tests in `tests/test_cli.py` asserting emitted payloads, absence of words/guesses, and unchanged exit behavior when telemetry fails.
- [x] 3.2 Surface three-state telemetry status in `wordle-guru suggest` status output in `src/wordle_guru/cli.py`; verify with unit tests in `tests/test_cli.py` covering not configured, configured/enabled, and configured-but-opted-out states.

## 4. Textual TUI Instrumentation

- [x] 4.1 Instrument `src/wordle_guru/tui/main.py` (`WordleGuruTUI`) with an injectable telemetry client (`frontend="tui"`) emitting `app_started`, `dictionary_loaded`, `dictionary_load_failed`, `settings_changed`, `guess_submitted`, `guess_removed`, `guess_undone`, `session_reset`, `suggestion_selected` (rank only), and `release_notes_opened` off the UI thread with bounded flush on unmount and no per-click `tile_cycled` events; verify with unit tests in `tests/test_tui.py` asserting metadata-only payloads, omitted tile-cycle events, and UI resilience on telemetry failure.
- [x] 4.2 Display three-state telemetry status in the Textual TUI `#status-bar` in `src/wordle_guru/tui/main.py`; verify with unit tests in `tests/test_tui.py` covering not configured, configured/enabled, and configured-but-opted-out states.

## 5. Flet GUI Instrumentation (Desktop and Static Web)

- [x] 5.1 Instrument `src/wordle_guru/gui/main.py` (`WordleGuruApp`) with an injectable telemetry client selecting `frontend="gui_web"` on web/Pyodide (`page.run_task` async dispatch) and `frontend="gui_desktop"` on native desktop (background dispatch), emitting `app_started`, `dictionary_loaded`, `dictionary_load_failed`, `settings_changed`, `guess_submitted`, `guess_removed`, `guess_undone`, `session_reset`, `suggestion_selected` (rank only), and `release_notes_opened` with no per-click `tile_cycled` events; verify with unit tests in `tests/test_gui.py` covering both desktop and web/Pyodide paths, metadata-only payloads, and failure isolation.
- [x] 5.2 Display three-state telemetry status in both wide (`status_text`) and compact (`compact_status_text`) Flet GUI status displays in `src/wordle_guru/gui/main.py`; verify with unit tests in `tests/test_gui.py` distinguishing not configured, configured/enabled, and configured-but-opted-out states in both wide and compact modes.

## 6. Deployment Workflow, Documentation, and Release Note

- [x] 6.1 Update `.github/workflows/pages.yml` so the metadata/wheel build step passes build-time OpenPanel/PostHog variables/secrets and `WORDLE_GURU_DEPLOY_CHANNEL` for `release` (`/`) and `prerelease` (`/next`) channels while leaving `pr-*` preview builds unconfigured by default; verify workflow YAML validity and channel gating logic in `.github/workflows/pages.yml`.
- [x] 6.2 Document build-time telemetry environment variables (commercial cloud and self-hosted OpenPanel/PostHog examples, write-only token and CORS notes) and runtime user opt-out controls (`DO_NOT_TRACK`, `WORDLE_GURU_TELEMETRY`, browser DNT/GPC) in `README.md`; verify the documented build env var names and opt-out variables match `hatch_build.py` and `src/wordle_guru/telemetry.py`.
- [x] 6.3 Add a concise Reno release note under `releasenotes/notes/` summarizing optional build-time OpenPanel/PostHog usage telemetry across CLI, TUI, and GUI and runtime opt-out support; verify `uv run reno lint` (or package build release-notes generation) succeeds.

## 7. Cross-Cutting Verification

- [x] 7.1 Run the full test suite, linter, and type checker (`uv run --all-extras --all-groups pytest`, `uv run --all-extras --all-groups prek run --all-files`, and `uv run --all-extras --all-groups ty check`) and verify all checks pass with zero new runtime dependencies added to `[project.dependencies]`.
- [x] 7.2 Run an end-to-end build verification (`uv build --wheel` with and without telemetry env vars, plus `uv build --sdist`) confirming `telemetry_config.json` is injected only when configured, excluded from `sdist`, cleaned on unconfigured rebuilds, and leaves `git status` clean.
