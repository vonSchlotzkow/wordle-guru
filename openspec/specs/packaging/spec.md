# packaging Specification

## Purpose

Defines lightweight optional packaging extras, up-to-date dependency floors, console entry points, and friendly missing-extra errors so users install only the frontends they need.

## Requirements

### Requirement: Optional dependency extras per frontend
The package SHALL keep only core library dependencies (`diskcache>=5.6.4`, `httpx>=0.29.0`) in `[project.dependencies]` and declare separate optional extras for each frontend using recent releases:
- `cli`: `cyclopts>=5.10.0`, `rich>=15.0.0`
- `tui`: `textual>=8.2.8`, `rich>=15.0.0`
- `gui`: `flet>=1.2.0`

#### Scenario: Base package installation
- **WHEN** a user installs `wordle-guru` without extras
- **THEN** `flet`, `textual`, `rich`, and `cyclopts` are not required dependencies

#### Scenario: Installing a single frontend extra
- **WHEN** a user installs `wordle-guru[tui]` (or `[cli]` or `[gui]`)
- **THEN** only that frontend's dependencies are installed alongside the core dependencies

### Requirement: Console scripts and graceful missing-extra errors
The package SHALL expose `wordle-guru`, `wordle-guru-tui`, and `wordle-guru-gui` console scripts, and each optional frontend SHALL print or log an actionable installation message and exit non-zero if its extra dependencies are missing.

#### Scenario: Missing optional extra at launch
- **WHEN** a user invokes a frontend entry point whose optional dependencies are not installed
- **THEN** the command logs a clear message naming the required extra (e.g. `wordle-guru[tui]`) and exits with a non-zero status code rather than failing with an unhandled traceback
