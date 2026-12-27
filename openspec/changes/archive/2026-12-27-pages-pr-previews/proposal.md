# Proposal

## Why

Reviewing UI and web changes in pull requests currently requires checking out the branch locally and running a full `flet build web` or Flet web server, because `.github/workflows/pages.yml` only deploys on pushes to `main` and `v*` tags. Deploying isolated GitHub Pages previews for pull requests lets reviewers open and test the live static web app directly from each PR.

## What Changes

- Extend `.github/workflows/pages.yml` to trigger on `pull_request` events (`opened`, `synchronize`, `reopened`, and `closed`) for same-repository pull requests.
- Build and publish each PR's static Flet web bundle to a dedicated per-PR subdirectory `/pr/<pr-number>/` on the `gh-pages` branch using `--base-url <repo>/pr/<pr-number>`.
- Update release (`v*` tag) deployment cleanup on `gh-pages` so existing `/pr/` preview directories (in addition to `/next/`) are preserved when publishing to `/`.
- Automatically remove `/pr/<pr-number>/` from `gh-pages` when the corresponding pull request is closed or merged (and remove the empty `pr/` directory if no other previews remain).
- Post or update a sticky comment on the pull request containing the live preview URL (and update it to indicate cleanup when the PR closes), alongside writing the preview link to the workflow job summary.
- Gracefully skip publishing and PR commenting for pull requests originating from forks (where `GITHUB_TOKEN` lacks write permissions and running untrusted build code with elevated tokens would be unsafe).
- Document the PR preview channel, URL format, cleanup behavior, and fork limitation in `README.md`.

## Capabilities

### New Capabilities

<!-- None: PR preview deployments extend the existing GitHub Pages deployment requirement in `packaging`. -->

### Modified Capabilities

- `packaging`: Extend the GitHub Pages deployment requirement to support isolated per-PR preview deployments at `/pr/<pr-number>/`, automatic cleanup on PR close, preservation of `/pr/` during root release deployments, sticky PR comment + job summary discovery, and safe skipping of fork PR publishing.

## Impact

- `.github/workflows/pages.yml`: Trigger configuration, job permissions (`contents: write`, `pull-requests: write`), channel resolution, `gh-pages` publish/cleanup logic, sticky PR comment management, and job summary output.
- `README.md`: Updated GitHub Pages deployment section documenting the PR preview channel and fork PR behavior.
- `gh-pages` branch layout: Introduces `/pr/<pr-number>/` subdirectories alongside existing `/` (release) and `/next/` (pre-release) channels.
- No runtime Python package, dependency, or application code changes.
