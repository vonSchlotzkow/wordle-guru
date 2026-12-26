# Proposal

## Why

Wordle Guru's Flet GUI currently relies on import-time `diskcache` storage in a relative `.local-cache/` directory, synchronous `httpx.Client` requests, and `page.run_thread(...)`, which prevents running it as a standalone static web app via `flet build web` (Pyodide/WASM) and pollutes the repository with `.local-cache/`. Moving native caching to `platformdirs`, adding Pyodide-safe async dictionary loading with an in-memory cache fallback, and deploying via GitHub Pages lets users run Wordle Guru Assist mode in any browser with zero server infrastructure.

## What Changes

- Replace the relative `.local-cache/` directory with OS-appropriate `platformdirs.user_cache_dir("wordle-guru")` storage on native platforms (`http` and `calc` subdirectories), and remove the untracked `.local-cache/` directory from the repository workspace.
- Make caching lazy and platform-aware: use `diskcache` + `platformdirs` on native OSes and an in-memory dictionary cache on browser/WASM (`sys.platform == "emscripten"`), with no import-time directory creation.
- Add async dictionary loading (`get_raw_dictionary_async` / `processed_dictionary_async`) using `httpx.AsyncClient` (with `pyodide.http.pyfetch` fallback if needed on Pyodide) while keeping the existing synchronous functions intact for CLI, TUI, and desktop callers.
- Leave `DICTIONARY["es"]` (`es-100l.txt`) unchanged since upstream SymSpell serves `200 OK` with `Access-Control-Allow-Origin: *` for it (and `404` for `es-100k.txt`).
- Update the Flet GUI to use `page.run_task(...)` with async dictionary loading on web/Pyodide while keeping `page.run_thread(...)` on desktop.
- Scope `diskcache` and `platformdirs` in `pyproject.toml` with `sys_platform != "emscripten"`, add `platformdirs>=4.16.0; sys_platform != "emscripten"`, configure `[tool.flet.app]` / web build exclusions so `.local-cache` is never packaged, and keep the optional frontend extras (`[cli]`, `[tui]`, `[gui]`) intact.
- Add a GitHub Pages workflow (`.github/workflows/pages.yml`) that builds the static Flet web bundle (`flet build web`) and deploys it to GitHub Pages.
- Keep the Textual TUI terminal-only (no `textual-serve` backend or experimental Textual-in-Pyodide shim).
- Log the user-facing changes in a concise Reno release note.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `assist-core`: Move native cache storage from relative `.local-cache/` to `platformdirs`, avoid import-time filesystem side effects, support an in-memory cache fallback on browser/WASM, and expose async dictionary loading for non-blocking web callers.
- `flet-gui`: Load dictionaries asynchronously via `page.run_task(...)` when running on web/Pyodide while preserving non-blocking desktop loading via `page.run_thread(...)`.
- `packaging`: Scope `diskcache` and `platformdirs` to non-`emscripten` platforms, exclude local cache artifacts from Flet builds, document `flet build web` static hosting, and provide a GitHub Pages build/deploy workflow.

## Impact

- **Code**:
  - Modified: `src/wordle_guru/services.py`, `src/wordle_guru/gui/main.py`, `pyproject.toml`, `uv.lock`, `README.md`
  - New: `.github/workflows/pages.yml`, `releasenotes/notes/static-flet-web-*.yaml`
  - Tests: updated/new unit tests in `tests/` covering platform-aware caching (`platformdirs` vs in-memory), async dictionary loading, and Flet web vs desktop loader dispatch.
  - Cleanup: delete untracked `.local-cache/` directory from the repo working tree.
- **Dependencies**: Adds `platformdirs>=4.16.0; sys_platform != "emscripten"` (already compatible with `textual 8.2.8`'s `platformdirs<5,>=3.6.0`), adds `sys_platform != "emscripten"` marker to `diskcache>=5.6.4`.
- **Systems / Deployment**: Enables zero-backend static web deployment to GitHub Pages via `flet build web` and `.github/workflows/pages.yml`.
