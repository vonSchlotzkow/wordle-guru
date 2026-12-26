# Wordle Guru

Assist-mode Wordle solver with a shared core library and three optional frontends: CLI (`cyclopts` + `rich`), terminal UI (`textual` + `rich`), and desktop/web GUI (`flet`).

## Installation

Install the core library only:

```bash
uv sync
```

Install one or more frontend extras:

```bash
uv sync --extra cli
uv sync --extra tui
uv sync --extra gui
uv sync --all-extras --all-groups
```

With `pip`:

```bash
pip install "wordle-guru[cli]"
pip install "wordle-guru[tui]"
pip install "wordle-guru[gui]"
```

## Caching

On native platforms (desktop/CLI/TUI), downloaded and processed dictionaries are cached under the OS user cache directory via `platformdirs` (`user_cache_dir("wordle-guru")`). No `.local-cache/` directory is created inside the project workspace.

In static browser/WASM builds (`emscripten`), dictionary results are cached in memory for the current session without disk-backed storage.

## Run the Frontends

### CLI

```bash
uv run --extra cli wordle-guru suggest --gh regen .o.x. --top-x 10
```

### Textual TUI

```bash
uv run --extra tui wordle-guru-tui
```

### Flet GUI

Run via the console script:

```bash
uv run --extra gui wordle-guru-gui
```

Run via Flet CLI (requires the `build` dependency group):

```bash
uv run --extra gui --group build flet run
uv run --extra gui --group build flet run --web
```

## Static Web Build & GitHub Pages

Build the standalone static SPA (Flutter web + Pyodide WASM, zero backend required):

```bash
nox -s build_web
```

Or pass extra flags (for example, a GitHub Pages sub-path):

```bash
nox -s build_web -- --base-url wordle-guru
```

Serve locally for testing:

```bash
python -m http.server --directory build/web
```

Or run `flet build web` directly without Nox:

```bash
uv run --extra gui --group build flet build web --yes --base-url wordle-guru --route-url-strategy hash
```

The static bundle is written to `build/web/` and fetches SymSpell dictionaries asynchronously directly from GitHub (`Access-Control-Allow-Origin: *`).

To deploy automatically with [.github/workflows/pages.yml](.github/workflows/pages.yml):
1. In your GitHub repository, open **Settings -> Pages**.
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**, select **`gh-pages`** and **`/ (root)`**, and save.
3. Deployments keep both channels live simultaneously on `gh-pages`:
   - **Release (`v*` tag pushes)**: published at `/` (`https://<user>.github.io/<repo>/`).
   - **Pre-release (`main` pushes or manual `workflow_dispatch` on a non-tag ref)**: published at `/next/` (`https://<user>.github.io/<repo>/next/`).
   - Pull requests and other branches do not trigger publishing.
