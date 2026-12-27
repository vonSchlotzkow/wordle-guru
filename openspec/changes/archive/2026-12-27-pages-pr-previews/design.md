# Design

## Context

See [proposal.md](proposal.md) for motivation and scope, and [specs/packaging/spec.md](specs/packaging/spec.md) for behavioral requirements.

Current state of `.github/workflows/pages.yml`:
- Triggers on `push` to `main`, `push` to `v*` tags, and `workflow_dispatch`.
- Requests `permissions: { contents: write }` and runs a single `deploy` job under a global `concurrency: { group: pages-deploy, cancel-in-progress: false }`.
- Determines channel (`release` -> `/` with `--base-url <repo>`, `prerelease` -> `/next/` with `--base-url <repo>/next`), runs `uv run --extra gui --group build flet build web --yes --verbose --base-url ... --route-url-strategy hash`, and publishes into a temporary `git worktree` checked out on `gh-pages`.
- On `release`, cleans top-level files in `gh-pages` excluding `.git`, `next`, and `.nojekyll`.
- Repository GitHub Pages is configured to serve from the `gh-pages` branch (`/ (root)`).

## Goals / Non-Goals

**Goals:**
- Publish isolated static Flet web previews at `/pr/<pr-number>/` on `gh-pages` for same-repository pull requests (`opened`, `synchronize`, `reopened`).
- Clean up `/pr/<pr-number>/` (and empty `pr/`) automatically on `pull_request` `closed` without building the web app.
- Keep `/`, `/next/`, and `/pr/<other>/` strictly isolated across all deploy and cleanup operations.
- Surface the live preview URL via a single sticky PR comment (created/updated on deploy, updated on cleanup if present) and via `$GITHUB_STEP_SUMMARY`.
- Allow concurrent PR builds without race conditions on `gh-pages` pushes and without cancelling release or `main` deployments.
- Avoid any `pull_request_target` security exposure on fork pull requests.

**Non-Goals:**
- Publishing PR previews or posting PR comments for pull requests from forks.
- Deploying via GitHub's `actions/deploy-pages` environment artifact (which replaces the entire site per deploy and cannot serve simultaneous `/`, `/next/`, and `/pr/<number>/` channels).
- Running automated E2E browser tests against the deployed preview URL.

## Decisions

### 1. Trigger on `pull_request` and gate publishing to same-repository PRs
Add `pull_request` with `types: [opened, synchronize, reopened, closed]` to `.github/workflows/pages.yml`. Gate both the PR deploy path and cleanup job with `github.event.pull_request.head.repo.full_name == github.repository` when `github.event_name == 'pull_request'`.
- **Why**: `flet build web` executes project build tooling and Python code from the PR head. Using `pull_request` keeps fork PRs untrusted and read-only, while skipping the deploy/cleanup jobs on fork PRs prevents permission errors (`403`) on `gh-pages` push or PR comment creation.
- **Alternative considered**: `pull_request_target` with label-gated approval. Rejected as unnecessary complexity and high security risk for this repository.

### 2. Split `pages.yml` into `deploy` and `cleanup-pr-preview` jobs
Keep `deploy` for `push`, `workflow_dispatch`, and same-repo `pull_request` (`action != 'closed'`), and add a lightweight `cleanup-pr-preview` job for same-repo `pull_request` (`action == 'closed'`).
- **Why**: PR close cleanup does not need `uv`, Python, or `flet build web`. Splitting into two mutually exclusive jobs avoids scattering `if:` guards across every build step and keeps cleanup fast (~10 seconds).
- **Alternative considered**: A single job with step-level `if:` conditions. Rejected because it makes step conditions harder to read and audit.

### 3. Per-PR / per-ref concurrency with bounded `gh-pages` push retries
Replace the single global `pages-deploy` concurrency group with:
```yaml
concurrency:
  group: >-
    ${{ github.event_name == 'pull_request'
      && format('pages-pr-{0}', github.event.pull_request.number)
      || format('pages-ref-{0}', github.ref) }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
```
Wrap the `gh-pages` worktree fetch → apply → commit → push step (in both `deploy` and `cleanup-pr-preview`) in a bounded retry loop (e.g., up to 5 attempts with short backoff) that resets from the latest `origin/gh-pages` if `git push` fails due to a concurrent update.
- **Why**:
  - Rapid pushes to the same PR cancel superseded in-progress builds for that PR.
  - Closing a PR immediately cancels any in-flight preview build for that PR and runs cleanup.
  - Different PRs, `main`, and `v*` tags build in parallel and never cancel each other or get dropped by GitHub Actions' single pending-run queue limit.
  - Because each channel mutates only its own isolated directory (`/` minus `next` & `pr`, `next/`, or `pr/<number>/`), re-fetching `origin/gh-pages` and re-applying the directory change on push conflict is idempotent and race-free.
- **Alternative considered**: Keeping a global `pages-deploy` concurrency group (`cancel-in-progress: false`). Rejected because GitHub Actions only queues one pending run per group; simultaneous PR pushes could drop a pending `main` or `v*` release run and force unrelated PRs to serialize behind multi-minute builds.
- **Alternative considered**: Splitting into `build` (parallel) + `upload-artifact` + `publish` (serialized). Rejected because uploading/downloading the static Flutter/Pyodide bundle adds latency and artifact storage overhead when a simple fetch/apply/push retry loop solves push contention directly.

### 4. `gh-pages` directory layout and `--base-url` conventions
- **Release (`refs/tags/v*`)**: `--base-url <repo>`, destination `/` — cleans top-level entries except `.git`, `next`, `pr`, and `.nojekyll`.
- **Pre-release (`main` or non-tag `workflow_dispatch`)**: `--base-url <repo>/next`, destination `next/` — replaces `next/` only.
- **PR preview (`pull_request` opened/synchronize/reopened)**: `--base-url <repo>/pr/<pr-number>`, destination `pr/<pr-number>/` — replaces `pr/<pr-number>/` only.
- **PR cleanup (`pull_request` closed)**: removes `pr/<pr-number>/` and removes `pr/` via `rmdir` if empty; exits cleanly with no commit if the directory did not exist.
- All publish operations preserve `.nojekyll`.
- Preview URL format: `https://<lowercase-owner>.github.io/<repo>/pr/<pr-number>/` (and `https://<lowercase-owner>.github.io/<repo>/` or `.../next/` for job summaries).
- **Why**: Mirrors the existing multi-segment `--base-url <repo>/next` pattern already verified with `flet build web --route-url-strategy hash`, and prevents root release deploys from wiping active PR previews.

### 5. Sticky PR comment via `actions/github-script@v7` + `$GITHUB_STEP_SUMMARY`
Request `pull-requests: write` alongside `contents: write` on the workflow jobs, and use `actions/github-script@v7` with a hidden HTML marker (`<!-- wordle-guru-pages-preview -->`) to manage a single comment per PR:
- **On deploy**: Paginate issue comments to locate the marker; update the existing comment or create a new one with the live preview URL, commit SHA, and a brief note that GitHub Pages propagation may take a minute.
- **On close**: Locate the existing comment by marker; if present, update it to state that the preview has been removed. If no comment exists, do nothing.
- **Job summary**: Append the deployment channel and URL (or cleanup confirmation) to `$GITHUB_STEP_SUMMARY` for every run.
- **Why**: `actions/github-script@v7` is an official GitHub-maintained action that avoids shell JSON quoting issues and paginates comments cleanly without third-party dependencies.
- **Alternative considered**: `gh api` shell scripting. Viable, but more verbose and error-prone for multi-line Markdown escaping and pagination.

## Risks / Trade-offs

- **GitHub Pages propagation lag (~30–90 s after `gh-pages` push)** → Reviewers clicking the PR comment link immediately may briefly see a 404 or prior build. Mitigation: note propagation delay in the sticky PR comment.
- **Stale PR previews if a PR stays open indefinitely or a cleanup run fails** → Previews accumulate under `pr/` on `gh-pages`. Mitigation: `cleanup-pr-preview` runs automatically on every `closed` event; maintainers can also delete stale `pr/<n>` folders directly on `gh-pages` if a workflow ever fails.
- **Repo-level `GITHUB_TOKEN` permission restrictions** → If repository Actions settings restrict default `GITHUB_TOKEN` to read-only globally, workflow `permissions:` alone might not grant write access until Actions settings allow read/write or explicit permission escalation. Mitigation: document required `contents: write` and `pull-requests: write` permissions in `README.md`.
- **Fork PRs receive no preview link** → External contributors opening PRs from forks won't get automatic previews. Mitigation: documented explicitly in `README.md`; maintainers can check out fork branches or push to a repo branch when a hosted preview is needed.
- **Large `gh-pages` git history growth from frequent PR preview commits** → Each PR push adds a static Flutter/Pyodide bundle commit to `gh-pages`. Mitigation: acceptable for v1 given small PR volume; periodic `gh-pages` history squashing can be added later if repo size grows noticeably.
