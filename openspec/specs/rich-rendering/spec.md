# rich-rendering Specification

## Purpose

Provides shared terminal rendering helpers for guess/hint feedback and ranked suggestion tables so CLI and TUI present consistent visual styling without duplicating formatting logic.

## Requirements

### Requirement: Consistent hint state styling
The system SHALL define a single canonical style mapping for absent (`.`), present (`o`), and correct (`x`) letter states shared by terminal frontends.

#### Scenario: Rendering all three hint states
- **WHEN** a guess and hint containing `.`, `o`, and `x` are rendered
- **THEN** each letter receives the shared style corresponding to its hint state

### Requirement: Render guess and hint feedback
The system SHALL render a guess/hint pair as a reusable Rich renderable suitable for both direct console printing and embedding in terminal UI widgets.

#### Scenario: Valid guess/hint rendering
- **WHEN** a guess and same-length hint are rendered
- **THEN** the output is a Rich renderable displaying each character styled by its hint state

#### Scenario: Mismatched guess and hint length
- **WHEN** a guess and hint with different lengths are passed to the renderer
- **THEN** a `ValueError` is raised

### Requirement: Render ranked suggestions table
The system SHALL build a reusable Rich table with rank (`#`), coverage formatted to three significant digits, and suggestion word columns, supporting an optional row limit.

#### Scenario: Rendering suggestions with a limit
- **WHEN** suggestions are passed with a row limit smaller than the list length
- **THEN** the returned table contains only the first `limit` rows in order with rank, coverage, and word values

#### Scenario: Rendering an empty suggestions list
- **WHEN** an empty suggestions list is rendered
- **THEN** the returned table contains the expected column headers and zero data rows
