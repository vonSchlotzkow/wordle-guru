# release-notes Specification

## Purpose

Provides runtime access to the current application version and bundled structured Reno release notes—separating unreleased in-work entries from released version history—and exposes them via the CLI.

## Requirements

### Requirement: Resolve current application version across runtimes
The system SHALL resolve the current `wordle-guru` application version at runtime from the build-generated version metadata, falling back to installed distribution metadata and finally `"dev"` if neither is available, so native installs and static browser/WASM builds report the same version without requiring git at runtime.

#### Scenario: Version available from bundled build metadata
- **WHEN** the application runs in an environment with bundled version metadata (including static Flet web builds without `.dist-info`)
- **THEN** the resolved version equals the build-generated VCS version string rather than `"dev"`

#### Scenario: Fallback when build-generated version is absent
- **WHEN** the build-generated version module is absent but distribution metadata is installed
- **THEN** the resolved version equals the installed package version

#### Scenario: Fallback in unbuilt bare source checkout
- **WHEN** neither build-generated version metadata nor installed distribution metadata is available
- **THEN** the resolved version falls back to `"dev"` without raising an error

### Requirement: Load and classify bundled structured release notes
The system SHALL load bundled structured release notes JSON produced by `reno-structured-output` using only the Python standard library, classifying entries with `meta.released == false` as current in-work (unreleased) notes and entries with `meta.released == true` as released version history in their original newest-first order, grouping all present Reno note categories (prioritizing features before fixes, upgrades, deprecations, security, issues, and other categories).

#### Scenario: Parsing unreleased and released versions
- **WHEN** bundled release notes contain an entry with `meta.released == false` and one or more entries with `meta.released == true`
- **THEN** the loader exposes the unreleased entry under in-work notes and the tagged entries under released history in newest-first order, preserving every category present in each entry's `notes` mapping

#### Scenario: Tagged release with no unreleased notes
- **WHEN** every entry in the bundled release notes has `meta.released == true`
- **THEN** the in-work notes collection is empty and all released versions remain available in newest-first order

#### Scenario: Missing or unbuilt release notes resource
- **WHEN** the bundled release notes resource does not exist (such as an unbuilt source checkout)
- **THEN** the loader returns an empty/unavailable release-notes state without raising an unhandled exception

#### Scenario: Normalizing Reno note text for display
- **WHEN** release note items contain reStructuredText inline literals (double backticks) or multi-line wrapped YAML blocks
- **THEN** the loader provides readable normalized text suitable for terminal and GUI display while preserving raw structured data for JSON output

### Requirement: CLI version and release-notes commands
The CLI (`wordle-guru`) SHALL expose the current application version via `--version` and provide a `release-notes` subcommand displaying the current app version, any current in-work (unreleased) entries, and full released history, with options to show only in-work entries or emit raw structured JSON.

#### Scenario: Displaying CLI version
- **WHEN** the user runs `wordle-guru --version`
- **THEN** the CLI prints the resolved application version and exits with status 0

#### Scenario: Viewing full release notes in the CLI
- **WHEN** the user runs `wordle-guru release-notes`
- **THEN** the CLI outputs the current application version, an "In Work (Unreleased)" section when unreleased entries exist, and the released version history grouped by version and category

#### Scenario: Filtering to in-work entries only
- **WHEN** the user runs `wordle-guru release-notes --in-work` (or `--unreleased`)
- **THEN** the CLI displays the current application version and only unreleased entries (or a clear message indicating there are no unreleased in-work entries when on a tagged release)

#### Scenario: Emitting raw structured JSON
- **WHEN** the user runs `wordle-guru release-notes --json`
- **THEN** the CLI outputs valid JSON containing the bundled structured release-notes payload (or an empty structured fallback if unavailable) suitable for scripting

#### Scenario: Missing bundled release notes in CLI
- **WHEN** the user runs `wordle-guru release-notes` in an environment where bundled release notes are missing
- **THEN** the CLI still displays the current application version alongside a clear message explaining that bundled release notes are unavailable, without crashing
