# packaging Specification

## Purpose

Defines lightweight optional packaging extras, up-to-date dependency floors, console entry points, and friendly missing-extra errors so users install only the frontends they need.

## Requirements

### Requirement: Optional dependency extras per frontend
The package SHALL keep only core library dependencies (`diskcache>=5.6.4; sys_platform != "emscripten"`, `platformdirs>=4.16.0; sys_platform != "emscripten"`, `httpx>=0.29.0`) in `[project.dependencies]` and declare separate optional extras for each frontend using recent releases:
- `cli`: `cyclopts>=5.10.0`, `rich>=15.0.0`
- `tui`: `textual>=8.2.8`, `rich>=15.0.0`
- `gui`: `flet>=1.2.0`

#### Scenario: Base package installation
- **WHEN** a user installs `wordle-guru` without extras
- **THEN** `flet`, `textual`, `rich`, and `cyclopts` are not required dependencies

#### Scenario: Browser/WASM dependency resolution
- **WHEN** dependencies are resolved for `sys_platform == "emscripten"`
- **THEN** `diskcache` and `platformdirs` are omitted while `httpx` remains available

#### Scenario: Installing a single frontend extra
- **WHEN** a user installs `wordle-guru[tui]` (or `[cli]` or `[gui]`)
- **THEN** only that frontend's dependencies are installed alongside the core dependencies

### Requirement: Console scripts and graceful missing-extra errors
The package SHALL expose `wordle-guru`, `wordle-guru-tui`, and `wordle-guru-gui` console scripts, and each optional frontend SHALL print or log an actionable installation message and exit non-zero if its extra dependencies are missing.

#### Scenario: Missing optional extra at launch
- **WHEN** a user invokes a frontend entry point whose optional dependencies are not installed
- **THEN** the command logs a clear message naming the required extra (e.g. `wordle-guru[tui]`) and exits with a non-zero status code rather than failing with an unhandled traceback

### Requirement: Static web build and GitHub Pages deployment
The repository SHALL support building the Flet GUI as a standalone static web bundle (`flet build web`) without bundling local cache artifacts, and SHALL include a GitHub Pages workflow that builds and deploys the static bundle.

#### Scenario: Excluding local cache files from static builds
- **WHEN** the static Flet web build runs
- **THEN** `.local-cache` and cache files are excluded from the packaged app assets

#### Scenario: GitHub Pages workflow builds and deploys
- **WHEN** a version tag matching `v*` is pushed
- **THEN** the workflow builds the static web bundle with `--base-url <repo>` and publishes it to the site root (`/`) of the `gh-pages` branch without removing `/next/`

#### Scenario: Pre-release deployment from default branch
- **WHEN** commits are pushed to `main` (or `workflow_dispatch` runs on a non-tag ref)
- **THEN** the workflow builds the static web bundle with `--base-url <repo>/next` and publishes it to `/next/` on the `gh-pages` branch without removing the root release site
