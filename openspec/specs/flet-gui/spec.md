# flet-gui Specification

## Purpose

Provides an interactive desktop/web Flet GUI for Wordle Guru Assist mode replacing the static prototype, with live dictionary filtering, clickable tile hints, and safe module entry points.

## Requirements

### Requirement: Live Assist-mode GUI
The Flet GUI SHALL provide v1 Assist mode only (omitting Play mode controls), with live settings controls (language selector for available dictionaries, ASCII-only toggle, word length control from 1 to 10), an interactive guess/hint tile board, a next-guess input with submit button/Enter handling, undo/reset controls, a remaining-candidate counter, and a suggestions table showing up to 50 ranked suggestions by default.

#### Scenario: Startup without hardcoded sample data
- **WHEN** the GUI launches
- **THEN** no hardcoded placeholder guesses or suggestions (`WUMME`, `EMMER`, `ULKIG`) are shown; instead the default dictionary (`de`, length `5`, ASCII-only) loads off the UI thread with a loading indicator and populates the suggestions table when ready

#### Scenario: Submitting a guess and cycling tile hints
- **WHEN** the user enters a valid-length guess and clicks add or presses Enter, then clicks any letter tile
- **THEN** the guess row appears with all-absent (`.`) tiles, clicking a tile cycles `.` -> `o` -> `x` -> `.` with matching color feedback, and the remaining count and suggestions table update immediately

#### Scenario: Selecting a suggestion
- **WHEN** the user clicks/selects a word in the suggestions table
- **THEN** the next-guess input is populated with that word

#### Scenario: Invalid guess and dictionary errors
- **WHEN** the user submits a guess with mismatched length or dictionary loading fails
- **THEN** a visible error/validation message is displayed and the GUI remains usable without crashing

#### Scenario: Undo and reset controls
- **WHEN** the user clicks undo or reset
- **THEN** undo removes the last guess row and reset clears all guess rows, refreshing the remaining count and suggestions table

### Requirement: Import-safe GUI entry point
Importing the GUI module SHALL NOT start the Flet event loop or open a window; launching occurs only through the explicit entry point function or `__main__` execution.

#### Scenario: Importing the GUI module in tests or scripts
- **WHEN** code imports the GUI module
- **THEN** no window opens, no event loop starts, and both the Flet page callback and console script runner are available as callables
