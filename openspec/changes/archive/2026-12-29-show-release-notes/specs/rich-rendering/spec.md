# Spec Delta

## ADDED Requirements

### Requirement: Render structured release notes and in-work summary
The Rich rendering module SHALL provide a reusable renderable for displaying the current application version, current in-work (unreleased) entries, and released version history grouped by version and category, supporting an in-work-only mode and an unavailable-notes state.

#### Scenario: Rendering version, in-work entries, and released history
- **WHEN** structured release notes containing both unreleased and released entries are rendered
- **THEN** the returned Rich renderable includes the current application version, a clearly labeled "In Work (Unreleased)" section listing all unreleased categories and items, and each released version with its categories and items in newest-first order

#### Scenario: Rendering in-work-only view with no unreleased entries
- **WHEN** the renderer is invoked with `in_work_only=True` and there are no unreleased entries
- **THEN** the returned Rich renderable includes the current application version and a clear message stating that no unreleased in-work entries are present

#### Scenario: Rendering when bundled release notes are unavailable
- **WHEN** the renderer is invoked with an unavailable release-notes state
- **THEN** the returned Rich renderable displays the current application version and an informative fallback message without raising an error
