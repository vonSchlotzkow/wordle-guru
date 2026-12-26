# Design

## Context

See [proposal.md](proposal.md) for motivation and scope. Current state:
- `src/wordle_guru/services.py` instantiates `Cache(".local-cache/http")` and `Cache(".local-cache/calc")` at import time and uses synchronous `httpx.Client().get(...)`.
- Verified live: `raw.githubusercontent.com` SymSpell URLs (including `es-100l.txt`, while `es-100k.txt` is `404`) return `HTTP 200` with `Access-Control-Allow-Origin: *`.
- `src/wordle_guru/gui/main.py` calls `page.run_thread(worker)` when mounted, which blocks/doesn't provide true threads on Pyodide/WASM.
- `pyproject.toml` keeps `flet>=1.2.0` in `[gui]` (Option A), `diskcache>=5.6.4` and `httpx>=0.29.0` in core dependencies.
- Remote origin is `https://github.com/vonSchlotzkow/wordle-guru.git` (no `.github/` workflows yet).
- `.local-cache/` is untracked (0 tracked files) and sits in the working tree.

## Goals / Non-Goals

**Goals:**
- Zero relative `.local-cache/` creation anywhere; native caches live under `platformdirs.user_cache_dir("wordle-guru")`.
- Clean Pyodide/Emscripten support in `services.py` (in-memory dict cache, async HTTP fetch) and `gui/main.py` (`page.run_task`).
- Working `flet build web` static bundle deployed automatically to GitHub Pages via `.github/workflows/pages.yml`.
- Preserve Option A optional extras (`[cli]`, `[tui]`, `[gui]`) for normal package installs.

**Non-Goals:**
- Running Textual TUI in the browser (neither `textual-serve` nor experimental Textual-in-Pyodide).
- Pre-bundling static wordlist files (user chose live async fetch — Option A).
- Changing `DICTIONARY["es"]` (`es-100l.txt` is the valid upstream filename).
- Persisting web dictionaries across browser reloads in IndexedDB (in-memory session caching is sufficient for v1 static web; HTTP browser caching already caches fetched files).

## Decisions

### 1. Lazy platform-aware caching in `services.py`
Replace import-time `http_cache = Cache(".local-cache/http")` and `calc_cache = Cache(".local-cache/calc")` with lazy helper functions:
- `IS_EMSCRIPTEN = sys.platform == "emscripten"`
- On native platforms: lazily import `diskcache.Cache` and `platformdirs.user_cache_dir`, creating `Path(user_cache_dir("wordle-guru")) / "http"` and `.../ "calc"` only when a cached lookup runs.
- On `emscripten`: store cached entries in module-level Python dicts (`_mem_http_cache: dict[str, str]`, `_mem_calc_cache: dict[tuple[str, int, bool], list[Word]]`), avoiding `diskcache`/`sqlite3`/`platformdirs` entirely.
- **Why**: Fixes import-time `.local-cache/` creation on desktop AND eliminates the biggest Pyodide blocker in one small abstraction.
- **Alternative considered**: Unconditional `platformdirs` + `diskcache` on web too. Rejected because `diskcache` relies on `sqlite3` file locking and OS paths that fail or bloat WASM builds.

### 2. Async dictionary loading in `services.py`
Keep `get_raw_dictionary(lang)` and `processed_dictionary(lang, allowed_length, *, asciionly)` for sync callers (CLI, TUI, desktop), and add:
- `async def get_raw_dictionary_async(lang: str) -> str`: checks the platform cache first; on miss, fetches via `httpx.AsyncClient` (`follow_redirects=True`) — with a clean fallback to `pyodide.http.pyfetch` when `IS_EMSCRIPTEN` and `httpx` cannot fetch cleanly — stores in cache only on success (raising on non-2xx).
- `async def processed_dictionary_async(lang: str, allowed_length: int, *, asciionly: bool) -> list[Word]`: checks the calc cache first; on miss, awaits `get_raw_dictionary_async(lang)`, runs `process_raw_dictionary(...)`, caches and returns `list[Word]`.
- **Why**: Both `httpx.AsyncClient` and `pyfetch` run non-blockingly on Pyodide's single-threaded event loop and work identically with `page.run_task(...)`.

### 3. Web vs desktop dispatch in `gui/main.py`
Add a helper `_is_web_runtime(page: ft.Page | None) -> bool` checking `sys.platform == "emscripten" or (page is not None and bool(getattr(page, "web", False)))`:
- When `page is not None` and `_is_web_runtime(page)` is `True`: schedule `page.run_task(async_worker)` calling `processed_dictionary_async` (or an injected async loader in tests).
- When `page is not None` and desktop: keep `page.run_thread(worker)` calling `self._dict_loader(...)`.
- When `page is None` (unmounted unit tests): keep synchronous `worker()` fallback.
- Monotonic `_load_request_id` guards both sync and async paths against stale responses.
- Keep `main(page: ft.Page)` and `run() -> int` import-safe.

### 4. `pyproject.toml` and `flet build web` with Option A
- Dependencies:
  - `diskcache>=5.6.4; sys_platform != "emscripten"`
  - `platformdirs>=4.16.0; sys_platform != "emscripten"`
  - `httpx>=0.29.0`
- `[tool.flet.app]`: keep `path = "src"` and add `exclude = [".local-cache", ".git", "tests", "openspec", "releasenotes"]` so non-runtime artifacts never enter the bundle.
- Note on `flet build web`: Flet reads `[project.dependencies]` when bundling Python packages for Pyodide (ignoring `requirements.txt` if `pyproject.toml` exists). Verify whether `flet build web` automatically includes `flet` itself (it does via the Flet Pyodide template/SDK) and whether `httpx` is bundled cleanly; if `flet build web` requires explicit build flags or `[tool.flet]` dependency config in Flet 1.2, configure `[tool.flet]` / workflow command accordingly without moving `flet` back into core `[project.dependencies]`.

### 5. GitHub Pages workflow (`.github/workflows/pages.yml`)
- Trigger on `push` to `main`, `push` to tags matching `v*`, and `workflow_dispatch` (pull requests and other branches do not publish).
- Permissions: `contents: write` (publishes to the `gh-pages` branch via a serialized `pages-deploy` concurrency group).
- Channel layout on `gh-pages` (both kept live simultaneously, stale files cleaned only within the updated channel, `.nojekyll` preserved):
  - **Release** (`refs/tags/v*`): builds with `--base-url <repo>` and replaces root `/` while preserving `next/`.
  - **Pre-release** (`main` or non-tag `workflow_dispatch`): builds with `--base-url <repo>/next` and replaces `next/` while preserving root `/`.
- Build command reuses the `build` dependency group (`uv run --extra gui --group build flet build web --yes --verbose --base-url ... --route-url-strategy hash`).
- **Why**: Keeps a stable release URL at `/` while letting testers try `main` continuously at `/next/`, with zero third-party deploy actions and no stale files accumulating across deploys.

### 6. Clean up `.local-cache/`
- Delete the untracked `.local-cache/` directory from the working tree during implementation (note: `.gitignore` on `HEAD` already lists `.local-cache/` — keep that entry ignored!).

## Risks / Trade-offs

- **`httpx.AsyncClient` under Pyodide** -> Test/verify `flet build web` dependencies and include a clean `pyodide.http.pyfetch` branch under `IS_EMSCRIPTEN` if `httpx`'s async transport hits missing Emscripten SSL/socket issues.
- **Large raw dictionary downloads (~1.3–1.7 MB) in browser** -> Show clear loading progress/text (`Loading 'de' (length 5)...`) and rely on in-memory session cache + browser HTTP cache; pre-bundled assets can be revisited later if startup feels slow.
- **Heavy initial Pyodide/Flutter Web payload** -> Standard `flet build web` trade-off; GitHub Pages serves `.wasm` with proper MIME type and CDN caching.
- **Python version vs Pyodide mapping in Flet 1.2.0** -> Verify during implementation (`flet build web` pins a matching Pyodide release, e.g. Python 3.12/3.13); pin the GitHub Actions Python version to match `flet build web`'s supported Pyodide target if needed.
- **GitHub Pages repo setting** -> User must enable GitHub Pages with Source = "GitHub Actions" in repository settings once before the first deploy succeeds (document in `README.md`).
