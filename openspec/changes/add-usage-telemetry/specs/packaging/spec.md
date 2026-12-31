# Spec Delta

## ADDED Requirements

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
