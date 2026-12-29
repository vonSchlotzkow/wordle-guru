# Design

## Context

See [proposal.md](proposal.md) for motivation and capability scope.

Current architectural constraints in `wordle-guru`:
- **Dual build paths**:
  1. Python distributions (`sdist`, `wheel`, editable installs) build via `hatchling` + `hatch-vcs` (`version_scheme = "no-guess-dev"`).
  2. Static Flet web bundles (`flet build web` in `noxfile.py` and `.github/workflows/pages.yml`) zip `src/` into `build/web/assets/app/app.zip` without `wordle_guru-*.dist-info`, `.git/`, or `releasenotes/`. Today `_app_version()` in `gui/main.py` and `tui/main.py` relies on `importlib.metadata.version("wordle-guru")`, so deployed GitHub Pages builds fall back to `"dev"`.
- **Minimal runtime & WASM compatibility**: `[project.dependencies]` keeps only `httpx` (plus `diskcache`/`platformdirs` outside `emscripten`). `reno`, `pyyaml`, and `reno-structured-output` MUST stay build/dev-only dependencies.
- **Compact/mobile layouts**: Both `flet-gui` (narrow `< 720px`, short `< 500px`, virtual keyboard insets) and `textual-tui` (narrow `< 80 cols`, short `< 28 rows`) aggressively conserve vertical space, so version and release-notes UI must not add persistent vertical clutter to the Assist board.

## Goals / Non-Goals

**Goals:**
- Generate `src/wordle_guru/_version.py` (via `hatch-vcs` build hook) and `src/wordle_guru/resources/release_notes.json` (via `reno-structured-output>=0.7.0rc2` Hatchling build hook) at build time and bundle both into `sdist`, `wheel`, and Flet `app.zip`.
- Provide one stdlib-only core module (`src/wordle_guru/release_notes.py`) shared by CLI, TUI, and GUI for version resolution, structured release-notes loading, unreleased/released classification, and rST-to-display normalization.
- Surface app version, subtle `in-work` status when unreleased entries exist, and full release notes on demand across GUI, TUI, and CLI without encroaching on Assist board space.
- Keep all frontends resilient when running from an unbuilt checkout where `_version.py` or `release_notes.json` has not been generated yet.

**Non-Goals:**
- Parsing raw `releasenotes/notes/*.yaml` or scanning git history at runtime.
- Adding `reno`, `pyyaml`, or `reno-structured-output` to `[project.dependencies]`.
- Adding persistent inline release-notes banners that displace guess tiles or suggestions on small screens.
- Auto-launching dialogs/modals on startup.

## Decisions

### 1. Build-time generation via Hatchling hooks (`hatch-vcs` + `reno-structured-output>=0.7.0rc2`)
- **Choice**: Add `reno-structured-output>=0.7.0rc2` to `[build-system].requires` alongside `hatchling` and `hatch-vcs`, and enable both hooks in `pyproject.toml`:
  ```toml
  [tool.hatch.build.hooks.vcs]
  version-file = "src/wordle_guru/_version.py"

  [tool.hatch.build.hooks.reno-structured-output]
  output = "src/wordle_guru/resources/release_notes.json"
  ```
  Track `src/wordle_guru/resources/.keep` and add `src/wordle_guru/_version.py` and `src/wordle_guru/resources/release_notes.json` to `.gitignore`.
- **Rationale**: Both hooks natively register their generated files as Hatchling build artifacts, support two-stage `sdist -> gitless wheel` builds (`reno-structured-output` reuses the JSON bundled inside the unpacked `sdist`), and require zero custom `hatch_build.py` scripts.
- **Alternatives considered**:
  - *Custom `hatch_build.py` calling `reno` directly*: Duplicates logic already maintained and tested in `reno-structured-output` `0.7.0rc2`.
  - *Committing `release_notes.json` to git*: Causes constant merge conflicts and stale data across branches/PRs.

### 2. Pre-build metadata sync for `flet build web` (local `nox` + GitHub Pages CI)
- **Choice**: Run a deterministic pre-build step before `flet build web` in both `noxfile.py` (`build_web`) and `.github/workflows/pages.yml` that invokes Hatchling's build hooks (e.g., `uv build --wheel --out-dir <temp-dir>` or reinstalling the local editable package via `uv sync --reinstall-package wordle-guru` / running `hatchling` build) so `src/wordle_guru/_version.py` and `src/wordle_guru/resources/release_notes.json` are guaranteed fresh on disk prior to `flet build web`, and verify both files are packaged in `build/web/assets/app/app.zip`.
- **Rationale**: `flet build web` copies `src/` directly rather than running PEP 517 build hooks, and `uv`'s editable install cache does not automatically re-run hooks on every git commit or tag. Explicitly triggering the build hooks (e.g., `uv run --no-project` or `uv build --wheel` into a temp dir, or invoking Hatchling metadata/editable build) ensures CI deploys for tags (`v*`), `main` (`/next/`), and PR previews (`/pr/<N>/`) always embed exact version and release notes—using `fetch-depth: 0` which `pages.yml` already configures.
- **Alternatives considered**:
  - *Relying on `uv run` implicit editable sync*: Unreliable when `pyproject.toml` is unchanged between commits/tags; `uv` can skip rebuilding the editable package.
  - *Embedding release notes only in `build/web/version.json`*: Doesn't work for Python/Pyodide `importlib.resources` and diverges from native desktop/CLI/TUI loading.

### 3. Shared stdlib-only core module (`src/wordle_guru/release_notes.py`)
- **Choice**: Create `src/wordle_guru/release_notes.py` containing:
  - `app_version() -> str`: imports `wordle_guru._version.__version__` first, falls back to `importlib.metadata.version("wordle-guru")`, and finally `"dev"`. Both `tui/main.py` and `gui/main.py` replace their duplicated `_app_version()` helpers with this function, and `cli.py` passes it to `cyclopts.App(version=...)`.
  - Typed dataclasses:
    - `NoteCategory(key: str, label: str, items: tuple[str, ...])`
    - `ReleaseEntry(version: str, released: bool, categories: tuple[NoteCategory, ...])`
    - `ReleaseNotes(available: bool, unreleased: tuple[ReleaseEntry, ...], released: tuple[ReleaseEntry, ...], meta: dict[str, str], raw: dict[str, Any] | None)`
  - Category ordering & human labels: canonical Reno order (`prelude` -> `"Prelude"`, `features` -> `"New Features"`, `fixes` -> `"Bug Fixes"`, `upgrade` -> `"Upgrade Notes"`, `deprecations` -> `"Deprecation Notes"`, `security` -> `"Security Issues"`, `issues` -> `"Known Issues"`, `critical` -> `"Critical Issues"`, `other` -> `"Other Notes"`), preserving any unknown custom Reno sections after canonical ones with title-cased labels.
  - Classification: `meta.released is False` -> `unreleased` (in-work); `meta.released is True` -> `released`, preserving Reno's newest-first order.
  - Text normalization helper (`normalize_note_text(text: str) -> str`): collapses hard-wrapped single newlines into spaces (preserving paragraph breaks) and converts rST double-backtick inline literals (`` ``code`` ``) into single-backtick Markdown (`` `code` ``) or clean display text. Raw JSON remains untouched for `wordle-guru release-notes --json`.
  - Injectable/testable loader (`load_release_notes(raw_data: dict[str, Any] | None = None)`) so GUI, TUI, CLI, and Rich renderer unit tests can pass synthetic released/unreleased/unavailable payloads deterministically without touching git or disk.
- **Rationale**: Zero runtime dependencies, 100% Pyodide/WASM compatible, eliminates duplicate `_app_version()` definitions, and makes all frontend states (tagged release, in-work pre-release, missing resource) trivial to test.

### 4. Shared Rich rendering (`src/wordle_guru/rich_render.py`) and CLI (`src/wordle_guru/cli.py`)
- **Choice**:
  - Add `render_release_notes(version: str, release_notes: ReleaseNotes, *, in_work_only: bool = False)` in `rich_render.py` returning a Rich `Group` renderable (header showing `wordle-guru <version>`, highlighted `"In Work (Unreleased)"` section when present, and released version sections with category headings and bullet items).
  - In `cli.py`, configure `cyclopts.App(version=app_version)` so `wordle-guru --version` works natively, and add `@app.command()` `release_notes(*, in_work: Annotated[bool, cyclopts.Parameter(alias="--unreleased")] = False, as_json: Annotated[bool, cyclopts.Parameter(name="--json")] = False)`.
- **Rationale**: Keeps terminal formatting consistent with existing `rich_render.py` patterns and supports both human-readable inspection and machine-readable `--json` piping.

### 5. Uncluttered TUI and GUI surfaces
- **TUI (`src/wordle_guru/tui/main.py`)**:
  - Accept optional `release_notes: ReleaseNotes | None = None` and `app_version_str: str | None = None` on `WordleGuruTUI.__init__` for deterministic testing.
  - Set `TITLE = f"wordle-guru {version} (Assist)"` and `SUB_TITLE = "in-work"` when `release_notes.has_unreleased` is true (empty otherwise), keeping `Header` single-line unless expanded and adding zero rows to the board.
  - Add `Binding("n", "show_release_notes", "Notes")` pushing a `ReleaseNotesModal(ModalScreen[None])` with a scrollable body rendering version, `"In Work (Unreleased)"`, and released history (using `render_release_notes` inside a `Static` inside `VerticalScroll`, plus a Close button and `Escape`/`q` bindings).
  - Add `--version` (`action="version"`) to `wordle-guru-tui`'s `argparse` parser.
- **GUI (`src/wordle_guru/gui/main.py`)**:
  - Accept optional `release_notes` / `version` via `WordleGuruApp.configure(...)` for unit tests.
  - **Wide viewport**: Render a header `ft.Row` containing `title_text` on the left and a subtle version button/pill (`v<version>` + compact `"in-work"` chip/badge when `has_unreleased` is true) on the right—same horizontal row as the existing title, zero extra vertical height.
  - **Compact/mobile viewport**: Keep `title_text` row hidden as today; add a compact info/notes `ft.IconButton` (`ft.Icons.NEW_RELEASES_OUTLINED` when `has_unreleased` else `ft.Icons.INFO_OUTLINE`, tooltip with version & notes) in `compact_bar`, and show the resolved version + clickable notes link inside the expanded `controls_panel`.
  - **Dialog**: Clicking either control opens a scrollable `ft.AlertDialog` (`page.show_dialog(...)` in Flet 1.2+) displaying current version, a highlighted `"In Work (Unreleased)"` section when present, and all released versions grouped by category, with a `"Close"` action button.

## Risks / Trade-offs

- **[Flet web packaging of gitignored files]** → `flet build web` might ignore `.gitignore`d files depending on how Flet's packager filters `src/`. **Mitigation**: Explicitly verify `build/web/assets/app/app.zip` contains `wordle_guru/_version.pyc` and `wordle_guru/resources/release_notes.json` during `build_web` implementation and CI; if Flet respects `.gitignore`, configure `[tool.flet.app]` or adjust the web build step so both files are guaranteed included.
- **[Pre-release build dependency `reno-structured-output>=0.7.0rc2`]** → Build frontends like `pip` or `uv` may handle pre-release specifiers differently in isolated build environments. **Mitigation**: Use an explicit PEP 440 pre-release floor (`>=0.7.0rc2`) which both `uv` and `pip` accept and which automatically picks up `0.7.0` once released; verify `uv sync`, `uv build`, and `nox -s build` end-to-end.
- **[Uncommitted release notes during local dev]** → `reno` scans committed git history, so a brand-new uncommitted YAML note won't appear in `release_notes.json` until committed and rebuilt. **Mitigation**: Document this clearly and keep `release_notes.py` safe when `release_notes.json` is absent or empty; unit tests inject synthetic payloads directly.
- **[Flet 1.2 dialog API]** → Flet 1.x uses `page.show_dialog(dialog)` / `page.pop_dialog()` (or `dialog.open`). **Mitigation**: Inspect the installed `flet>=1.2.0` API during implementation and cover dialog open/close behavior in `tests/test_gui.py`.
