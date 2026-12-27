# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
