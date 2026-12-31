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
3. Ensure repository Actions settings allow workflows to request `contents: write` and `pull-requests: write` permissions.
4. Deployments keep release, pre-release, and pull request preview channels live simultaneously on `gh-pages`:
   - **Release (`v*` tag pushes)**: published at `/` (`https://<user>.github.io/<repo>/`).
   - **Pre-release (`main` pushes or manual `workflow_dispatch` on a non-tag ref)**: published at `/next/` (`https://<user>.github.io/<repo>/next/`).
   - **Pull request previews (same-repository PR `opened`, `synchronize`, `reopened`)**: published at `/pr/<pr-number>/` (`https://<user>.github.io/<repo>/pr/<pr-number>/`), with the preview URL posted and updated in a sticky PR comment and workflow job summary.
   - **Automatic cleanup (same-repository PR `closed`)**: removes `/pr/<pr-number>/` from `gh-pages` and updates the sticky PR comment if present.
   - **Fork pull requests**: preview publishing and PR commenting are skipped automatically so untrusted fork code never runs with write permissions.

## Usage Telemetry (Optional, Build-Time Configured)

All three frontends (CLI, Textual TUI, and desktop/web Flet GUI) support optional, metadata-only usage telemetry with [OpenPanel](https://openpanel.dev/) and/or [PostHog](https://posthog.com/) — both commercial cloud and self-hosted deployments.

- **No credentials in source code**: Connection details are injected exclusively at build time into a gitignored package resource (`telemetry_config.json`) bundled into wheels and static Flet web builds (`app.zip`), and excluded from source distributions (`sdist`). Unconfigured builds operate as a strict no-op.
- **Metadata only**: Events record frontend type, version, language, word length, ASCII-only flag, counts, suggestion rank, and error type — never user-entered words, guesses, hint strings, or personal identifiers.
- **Anonymous identity**: Each user environment stores a random anonymous UUIDv4 (OS user data directory on native platforms, `localStorage` on web) and falls back silently to an ephemeral per-session UUIDv4 if storage is unavailable.

### Build-Time Environment Variables

Set either or both provider pairs before running `uv build --wheel` or `nox -s build_web`:

| Variable | Description |
| --- | --- |
| `WORDLE_GURU_OPENPANEL_URL` | OpenPanel base URL (e.g. `https://api.openpanel.dev` or `https://op.example.com`) |
| `WORDLE_GURU_OPENPANEL_TOKEN` | OpenPanel **write-only** public client ID (never use `client-secret`) |
| `WORDLE_GURU_POSTHOG_URL` | PostHog base URL (e.g. `https://us.i.posthog.com`, `https://eu.i.posthog.com`, or `https://posthog.example.com`) |
| `WORDLE_GURU_POSTHOG_TOKEN` | PostHog public project token (`phc_...`, never a Personal API key) |
| `WORDLE_GURU_DEPLOY_CHANNEL` | Optional deployment channel label attached to events (e.g. `release`, `prerelease`) |

Example local configured wheel + static web build:

```bash
WORDLE_GURU_OPENPANEL_URL="https://api.openpanel.dev" \
WORDLE_GURU_OPENPANEL_TOKEN="<write-only-client-id>" \
WORDLE_GURU_POSTHOG_URL="https://eu.i.posthog.com" \
WORDLE_GURU_POSTHOG_TOKEN="phc_<project-token>" \
WORDLE_GURU_DEPLOY_CHANNEL="release" \
nox -s build_web -- --base-url wordle-guru
```

For GitHub Pages deployments ([.github/workflows/pages.yml](.github/workflows/pages.yml)), define the URL variables under repository **Variables** and tokens under repository **Secrets** (or **Variables**). Telemetry is injected for `release` (`/`) and `prerelease` (`/next`) builds while pull-request previews (`/pr/<pr-number>/`) stay unconfigured by default.

> **Self-hosted notes:** Because wheels and static web bundles are client-side artifacts, configure OpenPanel with a **write-only** client (no `client-secret`) and PostHog with a public project token (`phc_...`). When serving the static web GUI from a different origin (such as GitHub Pages), ensure your self-hosted reverse proxy allows cross-origin `POST` requests with `Content-Type` and `openpanel-client-id` headers (`Access-Control-Allow-Origin` and `Access-Control-Allow-Headers`).

### User Opt-Out

Telemetry is suppressed (no network calls and no anonymous ID persistence) whenever any of the following runtime opt-out signals is set:

- **Native (CLI, TUI, desktop GUI)**: `DO_NOT_TRACK=1` (any non-empty value except `0`/`false`) or `WORDLE_GURU_TELEMETRY=0` (`0`, `false`, `off`, or `no`).
- **Static web GUI**: browser Do Not Track (`navigator.doNotTrack == "1"` or `"yes"`) or Global Privacy Control (`navigator.globalPrivacyControl`).
