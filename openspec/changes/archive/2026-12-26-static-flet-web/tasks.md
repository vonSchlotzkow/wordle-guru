# Tasks

## 1. Dependencies & Cache Cleanup

- [x] 1.1 Update `pyproject.toml` to add `platformdirs>=4.16.0; sys_platform != "emscripten"`, gate `diskcache>=5.6.4` with `sys_platform != "emscripten"`, and configure `[tool.flet.app]` `exclude = [".local-cache", ".git", "tests", "openspec", "releasenotes"]`; verify with `uv sync --all-extras --all-groups` and confirm `uv.lock` resolves cleanly.
- [x] 1.2 Remove the untracked `.local-cache/` directory from the repository workspace and confirm `test ! -e .local-cache` passes.

## 2. Platform-Aware Caching & Async Loading

- [x] 2.1 Refactor `src/wordle_guru/services.py` to replace import-time `.local-cache/` `diskcache.Cache` objects with lazy platform-aware caching (`platformdirs.user_cache_dir("wordle-guru")` + `diskcache` on native platforms; in-memory dict fallback on `emscripten`), keeping `DICTIONARY["es"]` (`es-100l.txt`) unchanged; verify importing `wordle_guru.services` creates no `.local-cache/` directory and native cache paths resolve under `platformdirs`.
- [x] 2.2 Add `get_raw_dictionary_async` and `processed_dictionary_async` to `src/wordle_guru/services.py` using `httpx.AsyncClient` (with `pyodide.http.pyfetch` branch under `emscripten`) and write unit tests in `tests/test_services_web.py` covering native `platformdirs` cache resolution, `emscripten` in-memory caching, async fetch success/caching, and async HTTP error propagation.

## 3. Flet GUI Web Async Support

- [x] 3.1 Update `src/wordle_guru/gui/main.py` to dispatch dictionary loading via `page.run_task(...)` with async loading when running on web/Pyodide (`sys.platform == "emscripten"` or `page.web`), keep `page.run_thread(...)` on desktop, and preserve stale-request guards and error reporting; extend `tests/test_gui.py` to verify web async dispatch, stale-response discarding, and error handling and confirm `uv run pytest tests/test_gui.py` passes.

## 4. GitHub Pages Workflow & Documentation

- [x] 4.1 Add `.github/workflows/pages.yml` to build the static Flet web bundle (`flet build web --base-url /${{ github.event.repository.name }}/`) using `flet[cli]` and deploy `build/web` to GitHub Pages via `actions/upload-pages-artifact` and `actions/deploy-pages`; verify YAML syntax passes validation.
- [x] 4.2 Update `README.md` with local `flet build web` instructions, cache directory note (`platformdirs`), and GitHub Pages setup instructions (enabling Source = GitHub Actions), matching the workflow and `pyproject.toml`.

## 5. Release Notes & Integration Verification

- [x] 5.1 Add a concise Reno release note under `releasenotes/notes/` describing `platformdirs` caching, static Flet web / Pyodide support, and GitHub Pages deployment; verify `uv run reno lint` (or YAML validation) succeeds.
- [x] 5.2 Run `uv run pytest`, `uv run ty check`, and `prek run --all-files` (or `ruff check` + `ruff format --check` on touched files), and confirm zero regressions and no `.local-cache/` directory recreated in the working tree.
