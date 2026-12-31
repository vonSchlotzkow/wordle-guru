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
- **THEN** the workflow builds the static web bundle with `--base-url <repo>` and publishes it to the site root (`/`) of the `gh-pages` branch without removing `/next/` or `/pr/`

#### Scenario: Pre-release deployment from default branch
- **WHEN** commits are pushed to `main` (or `workflow_dispatch` runs on a non-tag ref)
- **THEN** the workflow builds the static web bundle with `--base-url <repo>/next` and publishes it to `/next/` on the `gh-pages` branch without removing the root release site or `/pr/`

### Requirement: Pull request preview deployments on GitHub Pages
The GitHub Pages workflow SHALL publish isolated static web previews for same-repository pull requests under `/pr/<pr-number>/` on `gh-pages`, surface the preview URL via a sticky PR comment and job summary, and clean up each preview when its pull request closes.

#### Scenario: Preview deployment for same-repository pull requests
- **WHEN** a pull request from the same repository is opened, synchronized, or reopened
- **THEN** the workflow builds the static web bundle with `--base-url <repo>/pr/<pr-number>`, publishes it to `/pr/<pr-number>/` on `gh-pages` without removing the root site, `/next/`, or other PR previews, writes the preview link to the workflow job summary, and creates or updates a single sticky comment on the pull request containing the live preview URL

#### Scenario: Automatic preview cleanup when a pull request closes
- **WHEN** a pull request from the same repository is closed (merged or unmerged)
- **THEN** the workflow removes `/pr/<pr-number>/` from `gh-pages` (and removes `pr/` if no previews remain) without rebuilding the web app, preserves all other channels and active PR previews, and updates the sticky PR comment if one exists to indicate that the preview was removed

#### Scenario: Fork pull requests skip preview publishing
- **WHEN** a pull request originates from a fork repository
- **THEN** the workflow does not push to `gh-pages` or post/edit PR comments, avoiding permission errors and untrusted write-token execution

### Requirement: Bundle app version and structured release notes at build time
The package build configuration SHALL generate and bundle both a VCS-derived version module and structured Reno release notes JSON (via `reno-structured-output>=0.7.0rc2` Hatchling build hook) into source distributions, wheels, and static Flet web bundles while keeping both generated files out of version control and adding zero runtime dependencies.

#### Scenario: Source distribution and wheel include bundled release notes and version
- **WHEN** a source distribution (`sdist`) or wheel (`wheel`) is built from the repository (including two-stage `sdist` to gitless `wheel` builds)
- **THEN** the built distribution contains both the generated version module and the structured `release_notes.json` package resource, and `[project.dependencies]` remains free of `reno`, `pyyaml`, and `reno-structured-output`

#### Scenario: Generated build artifacts stay untracked in git
- **WHEN** local builds generate the version module and `release_notes.json`
- **THEN** both files are ignored by git while the package resource directory remains present in fresh checkouts

#### Scenario: Static Flet web builds bundle fresh version and release notes
- **WHEN** the static Flet web bundle is built locally or in the GitHub Pages workflow (for release tags, `main` pre-releases, or PR previews)
- **THEN** fresh version and `release_notes.json` artifacts are generated from full git history before `flet build web` runs and are packaged inside the resulting web bundle (`app.zip`) so the deployed web app displays the real version and release notes

### Requirement: Build-time telemetry configuration injection without source credentials
The package build configuration SHALL inject optional OpenPanel and/or PostHog connection details (base URL and write-only token) plus optional deploy channel metadata at build time via a build hook into a gitignored package resource bundled into wheels and static Flet web builds, while keeping all connection details out of source control and source distributions (`sdist`) and adding zero runtime dependencies.

#### Scenario: Wheel build with telemetry environment variables injects resource
- **WHEN** a wheel is built with `WORDLE_GURU_OPENPANEL_URL` and `WORDLE_GURU_OPENPANEL_TOKEN` and/or `WORDLE_GURU_POSTHOG_URL` and `WORDLE_GURU_POSTHOG_TOKEN` (and optionally `WORDLE_GURU_DEPLOY_CHANNEL`) set in the build environment
- **THEN** the build generates the gitignored `telemetry_config.json` resource inside the package and includes it in the built wheel without adding any third-party telemetry SDK to `[project.dependencies]`

#### Scenario: Unconfigured build removes stale generated telemetry config
- **WHEN** a build runs without complete telemetry provider environment variables after a previous configured local build
- **THEN** any stale generated `telemetry_config.json` resource is cleared or removed so prior build credentials never leak into the new artifact

#### Scenario: Source distribution and git repository stay free of connection details
- **WHEN** a source distribution (`sdist`) is built or `git status` is checked after local builds
- **THEN** `telemetry_config.json` is ignored by git and excluded from the `sdist` archive

#### Scenario: GitHub Pages workflow injects telemetry for release and pre-release channels only
- **WHEN** the GitHub Pages workflow builds the static Flet web app for a `v*` release tag or `main` pre-release (`/next`)
- **THEN** the workflow passes configured OpenPanel and/or PostHog build-time variables along with the deployment channel (`release` or `prerelease`) into the wheel/metadata build step so `flet build web` packages the resulting `telemetry_config.json` inside `app.zip`, while pull-request previews (`/pr/<pr-number>`) omit telemetry credentials by default
