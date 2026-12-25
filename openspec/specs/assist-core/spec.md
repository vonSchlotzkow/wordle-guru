# assist-core Specification

## Purpose

Provides presentation-independent Assist-mode session state and word suggestion ranking so the CLI, Textual TUI, and Flet GUI produce consistent filtering, scoring, and state transitions.

## Requirements

### Requirement: Rank matching word suggestions
The system SHALL filter a dictionary against all active guess/hint constraints and rank remaining candidates in descending order of letter-space coverage.

#### Scenario: Filtering with no guesses
- **WHEN** no guess/hint entries are present for the selected language, word length, and ASCII setting
- **THEN** all words in the processed dictionary are eligible and returned sorted by descending letter-space coverage, with an optional limit on the number of returned suggestions and the full remaining candidate count reported

#### Scenario: Filtering with one or more guesses
- **WHEN** one or more guess/hint entries are present
- **THEN** only words matching every constraint are included in the remaining count and ranked suggestions

#### Scenario: Empty match set
- **WHEN** guess/hint constraints match no words in the dictionary
- **THEN** the remaining candidate count is zero and the suggestion list is empty without raising an error

### Requirement: Manage Assist session configuration
The system SHALL track the selected language (default `de`), word length (default `5`), and ASCII-only flag (default `True`), and reset incompatible guesses when word length changes.

#### Scenario: Changing word length with existing guesses
- **WHEN** the user changes the word length to a different value while guesses of the previous length exist
- **THEN** existing guesses of the previous length are cleared so all active constraints match the new word length, and suggestions are recomputed for the new length

#### Scenario: Changing language or ASCII setting
- **WHEN** the user changes the language or toggles ASCII-only filtering
- **THEN** the active dictionary is updated and remaining counts and suggestions are recomputed against the existing guesses

### Requirement: Add and edit guess/hint entries
The system SHALL allow adding guesses matching the configured word length, reject guesses with mismatched length, and cycle individual tile hint states in order absent (`.`) -> present (`o`) -> correct (`x`) -> absent (`.`).

#### Scenario: Adding a valid guess
- **WHEN** the user submits a guess whose length equals the configured word length
- **THEN** the guess is normalized to lowercase, appended with an all-absent hint (`.` repeated for the word length), and suggestions are recomputed

#### Scenario: Rejecting an invalid-length guess
- **WHEN** the user submits an empty guess or a guess whose length differs from the configured word length
- **THEN** the guess is rejected with a clear validation error and existing guesses are unchanged

#### Scenario: Cycling a tile hint state
- **WHEN** the user toggles a tile at a given row and letter position
- **THEN** its state advances `.` -> `o` -> `x` -> `.` and suggestions are recomputed immediately without re-downloading or re-parsing the dictionary

### Requirement: Remove, undo, and reset guesses
The system SHALL support removing the last guess (undo), removing a specific guess row, and resetting all guesses while preserving the active settings.

#### Scenario: Undoing the last guess
- **WHEN** the user invokes undo while at least one guess exists
- **THEN** the most recently added guess is removed and suggestions are recomputed

#### Scenario: Undoing when empty
- **WHEN** the user invokes undo with no guesses present
- **THEN** the session remains unchanged with no error

#### Scenario: Resetting the session
- **WHEN** the user invokes reset
- **THEN** all guess/hint entries are cleared, active language/word-length/ASCII settings are preserved, and suggestions reflect the unfiltered dictionary
