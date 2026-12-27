# Tasks

## 1. GitHub Pages PR preview deployment & cleanup workflow

- [x] 1.1 Update `.github/workflows/pages.yml` triggers (`pull_request` with `types: [opened, synchronize, reopened, closed]`), permissions (`contents: write`, `pull-requests: write`), and per-PR/per-ref concurrency configuration, and verify YAML validity with `uv run prek run check-yaml --files .github/workflows/pages.yml`.
- [x] 1.2 Extend the `deploy` job in `.github/workflows/pages.yml` to skip fork PRs and `closed` PR events, resolve the `pr` channel (`base_url=<repo>/pr/<pr-number>`, `dest=pr/<pr-number>`, full `page_url`), preserve `pr/` alongside `next/` during root release deploys, publish to `gh-pages` using a bounded fetch/apply/push retry loop, write the deployed URL to `$GITHUB_STEP_SUMMARY`, and create or update a sticky PR comment (`<!-- wordle-guru-pages-preview -->`) via `actions/github-script@v7`; verify the publish and channel-isolation shell logic against a temporary bare git repository simulating `root`, `next`, and multiple `pr/<number>` deploys.
- [x] 1.3 Add the `cleanup-pr-preview` job to `.github/workflows/pages.yml` for same-repository `pull_request` `closed` events to remove `pr/<pr-number>/` (and `pr/` if empty) from `gh-pages` using the bounded retry loop without building the web app, append a cleanup summary to `$GITHUB_STEP_SUMMARY`, and update the sticky PR comment if one exists; verify the cleanup shell logic against a temporary bare git repository confirming other channels and sibling PR previews remain intact and repeated/missing cleanups exit cleanly.
- [x] 1.4 Update the GitHub Pages section of `README.md` to document the `/pr/<pr-number>/` preview channel, sticky PR comment, automatic cleanup on PR close, required workflow permissions, and fork PR skipping; verify all paths and workflow references match `.github/workflows/pages.yml`.

## 2. Release note and validation

- [x] 2.1 Add a concise Reno release note under `releasenotes/notes/` describing PR preview deployments on GitHub Pages and verify it passes `uv run reno lint`.
- [x] 2.2 Run `nox -s lint` and verify a multi-segment base URL build with `nox -s build_web -- --base-url wordle-guru/pr/1` (confirming `build/web/index.html` contains `<base href="/wordle-guru/pr/1/">`).
