"""Interactive Assist-mode Textual TUI for Wordle Guru."""

import argparse
import logging
import os
import sys
from collections.abc import Sequence
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version
from typing import Protocol

from wordle_guru import services
from wordle_guru.model import LetterState, Word
from wordle_guru.session import DEFAULT_SUGGESTION_LIMIT, AssistSession

logger = logging.getLogger(__name__)

try:
    from rich.console import Group
    from textual import events, work
    from textual.app import App, ComposeResult
    from textual.binding import Binding
    from textual.containers import Horizontal, ScrollableContainer, Vertical
    from textual.widgets import (
        Button,
        Checkbox,
        DataTable,
        Footer,
        Header,
        Input,
        LoadingIndicator,
        Select,
        Static,
    )

    from wordle_guru import rich_render
except ImportError:
    logger.exception(
        "To use the Textual TUI of %s, "
        "install with the optional dependency group 'tui', "
        "e.g. 'pip install %s[tui]'.",
        __package__,
        __package__,
    )
    sys.exit(1)


class DictLoader(Protocol):
    """Callable loading a processed dictionary for the given settings."""

    def __call__(self, lang: str, wordlength: int, /, *, asciionly: bool) -> list[Word]:
        """Return processed words matching the requested parameters."""
        ...


_STATE_CLASS: dict[LetterState, str] = {
    LetterState.ABSENT: "state-absent",
    LetterState.PRESENT: "state-present",
    LetterState.CORRECT: "state-correct",
}

NARROW_WIDTH = 80
SHORT_HEIGHT = 28


def _app_version() -> str:
    try:
        return package_version("wordle-guru")
    except PackageNotFoundError:
        return "dev"


def _default_dict_loader(lang: str, wordlength: int, *, asciionly: bool) -> list[Word]:
    return services.processed_dictionary(
        lang=lang,
        allowed_length=wordlength,
        asciionly=asciionly,
    )


class TileButton(Button):
    """Interactive guess letter tile cycling through hint states."""

    def __init__(
        self,
        letter: str,
        state: LetterState,
        row_index: int,
        col_index: int,
    ) -> None:
        """Create a tile button bound to a guess row and letter index."""
        super().__init__(
            letter.upper(),
            id=f"tile-{row_index}-{col_index}",
            classes=f"tile {_STATE_CLASS[state]}",
        )
        self.row_index = row_index
        self.col_index = col_index
        self.active_effect_duration = 0.0
        self.set_state(state)

    def set_state(self, state: LetterState) -> None:
        """Update tile styling to match ``state``."""
        for cls in _STATE_CLASS.values():
            self.remove_class(cls)
        self.add_class(_STATE_CLASS[state])


class RemoveGuessButton(Button):
    """Button removing a specific guess row."""

    def __init__(self, row_index: int) -> None:
        """Create a remove button for ``row_index``."""
        super().__init__(
            "×",  # noqa: RUF001 - intentional multiplication sign icon
            id=f"remove-{row_index}",
            classes="remove-row",
        )
        self.row_index = row_index


class WordleGuruTUI(App[None]):
    """Full-screen Textual Assist-mode UI for Wordle Guru."""

    TITLE = f"wordle-guru {_app_version()} (Assist)"
    CSS = """
    #compact-settings-bar {
        display: none;
        height: 1;
        padding: 0 1;
        background: $surface;
        align: left middle;
    }
    .narrow #compact-settings-bar,
    .short #compact-settings-bar {
        display: block;
    }
    #compact-settings-summary {
        width: 1fr;
        height: 1;
        content-align: left middle;
        color: $text-muted;
    }
    .compact-btn {
        height: 1;
        min-width: 5;
        width: auto;
        border: none;
        padding: 0 1;
        margin-left: 1;
    }
    #settings-bar {
        height: auto;
        padding: 0 1;
        align: left middle;
    }
    .narrow #settings-bar,
    .short #settings-bar {
        display: none;
    }
    .narrow #settings-bar.expanded {
        display: block;
        layout: vertical;
        height: auto;
    }
    .short #settings-bar.expanded {
        display: block;
    }
    #lang-select {
        width: 14;
        margin-right: 1;
    }
    #length-select {
        width: 12;
        margin-right: 1;
    }
    #ascii-checkbox {
        margin-right: 2;
    }
    #undo-button, #reset-button {
        margin-right: 1;
        min-width: 8;
    }
    #status-bar {
        height: 1;
        padding: 0 1;
        background: $boost;
        color: $text-muted;
    }
    #status-bar.error {
        color: $error;
        text-style: bold;
    }
    #loading-indicator {
        height: 1;
        display: none;
    }
    #loading-indicator.visible {
        display: block;
    }
    #main-area {
        height: 1fr;
        layout: horizontal;
    }
    .narrow #main-area {
        layout: vertical;
    }
    #guessing-pane {
        width: 1fr;
        height: 1fr;
        padding: 1;
    }
    .narrow #guessing-pane,
    .short #guessing-pane {
        padding: 0 1;
    }
    #suggestions-pane {
        width: 38;
        max-width: 45%;
        height: 1fr;
        padding: 1;
        border-left: solid $surface-lighten-2;
    }
    .short #suggestions-pane {
        padding: 0 1;
    }
    .narrow #suggestions-pane {
        width: 1fr;
        max-width: 100%;
        height: 1fr;
        padding: 0 1;
        border-left: none;
        border-top: solid $surface-lighten-2;
    }
    #guess-board {
        height: 1fr;
        min-height: 1;
    }
    .guess-row {
        height: 3;
        margin-bottom: 1;
        align: left middle;
    }
    .short .guess-row {
        height: 1;
        margin-bottom: 0;
    }
    .tile {
        min-width: 5;
        width: 5;
        height: 3;
        margin-right: 1;
        text-style: bold;
    }
    .short .tile {
        min-width: 5;
        width: 5;
        height: 1;
        border: none;
        padding: 0;
    }
    .state-absent {
        background: $surface-lighten-2;
        color: $text;
    }
    .state-present {
        background: #b59f3b;
        color: #111111;
    }
    .state-correct {
        background: #538d4e;
        color: #ffffff;
    }
    .remove-row {
        min-width: 4;
        width: 4;
        height: 3;
    }
    .short .remove-row {
        min-width: 3;
        width: 3;
        height: 1;
        border: none;
        padding: 0;
    }
    #rich-summary {
        height: auto;
        max-height: 10;
        overflow-y: auto;
        margin: 1 0;
    }
    .short #rich-summary {
        display: none;
        margin: 0;
        max-height: 6;
    }
    .short #rich-summary.force-visible {
        display: block;
    }
    #validation-error {
        display: none;
        height: 1;
        color: $error;
    }
    #validation-error.visible {
        display: block;
    }
    #input-row {
        height: 3;
    }
    #guess-input {
        width: 1fr;
        margin-right: 1;
    }
    #add-button {
        min-width: 9;
        width: auto;
    }
    #suggestions-table {
        height: 1fr;
    }
    """

    BINDINGS = (
        Binding("a", "focus_input", "Focus input"),
        Binding("u", "undo_guess", "Undo"),
        Binding("r", "reset_guesses", "Reset"),
        Binding("c", "toggle_settings", "Settings"),
        Binding("h", "toggle_summary", "Summary"),
        Binding("q", "quit", "Quit"),
    )

    def __init__(
        self,
        *,
        session: AssistSession | None = None,
        dict_loader: DictLoader | None = None,
    ) -> None:
        """Initialize the TUI with an optional session and dictionary loader."""
        super().__init__()
        self.session = session or AssistSession(limit=DEFAULT_SUGGESTION_LIMIT)
        self._dict_loader: DictLoader = dict_loader or _default_dict_loader
        self._load_request_id = 0
        self._loading = False
        self._error_message = ""
        self._was_compact = False
        self._settings_expanded = False
        self._summary_expanded = False

    def compose(self) -> ComposeResult:
        """Build the Assist-mode widget tree."""
        yield Header()
        with Horizontal(id="compact-settings-bar"):
            yield Static(self._format_settings_summary(), id="compact-settings-summary")
            yield Button("Undo", id="compact-undo-button", classes="compact-btn")
            yield Button(
                "Reset",
                id="compact-reset-button",
                variant="warning",
                classes="compact-btn",
            )
            yield Button("Cfg", id="settings-toggle-button", classes="compact-btn")
        with Horizontal(id="settings-bar"):
            yield Select(
                [(lang, lang) for lang in sorted(services.DICTIONARY)],
                value=self.session.lang,
                allow_blank=False,
                id="lang-select",
            )
            yield Select(
                [(str(n), n) for n in range(1, 11)],
                value=self.session.wordlength,
                allow_blank=False,
                id="length-select",
            )
            yield Checkbox(
                "ASCII only",
                value=self.session.asciionly,
                id="ascii-checkbox",
            )
            yield Button("Undo", id="undo-button")
            yield Button("Reset", id="reset-button", variant="warning")
        yield Static("Loading dictionary...", id="status-bar")
        yield LoadingIndicator(id="loading-indicator")
        with Horizontal(id="main-area"):
            with Vertical(id="guessing-pane"):
                yield ScrollableContainer(id="guess-board")
                yield Static("", id="rich-summary")
                yield Static("", id="validation-error")
                with Horizontal(id="input-row"):
                    yield Input(
                        placeholder=f"Enter {self.session.wordlength}-letter guess",
                        id="guess-input",
                    )
                    yield Button("Add", id="add-button", variant="primary")
            with Vertical(id="suggestions-pane"):
                yield DataTable(id="suggestions-table", cursor_type="row")
        yield Footer()

    def on_mount(self) -> None:
        """Configure the suggestions table, apply layout mode, and load dictionary."""
        table = self.query_one("#suggestions-table", DataTable)
        table.add_columns("#", "Coverage", "Word")
        self._apply_responsive_classes(self.size.width, self.size.height)
        self._refresh_views()
        self._start_dictionary_load()

    def on_resize(self, event: events.Resize) -> None:
        """Update responsive CSS classes when the terminal is resized."""
        if not self.screen_stack or not self.screen.is_mounted:
            return
        self._apply_responsive_classes(event.size.width, event.size.height)

    def _format_settings_summary(self) -> str:
        parts = [self.session.lang, str(self.session.wordlength)]
        if self.session.asciionly:
            parts.append("ASCII")
        return " | ".join(parts)

    def _apply_responsive_classes(self, width: int, height: int) -> None:
        is_narrow = width < NARROW_WIDTH
        is_short = height < SHORT_HEIGHT
        is_compact = is_narrow or is_short
        if is_compact and not self._was_compact:
            self._settings_expanded = False
        self._was_compact = is_compact
        self.screen.set_class(is_narrow, "narrow")
        self.screen.set_class(is_short, "short")
        self.query_one("#settings-bar", Horizontal).set_class(
            is_compact and self._settings_expanded, "expanded"
        )
        self.query_one("#rich-summary", Static).set_class(
            is_short and self._summary_expanded, "force-visible"
        )

    def _set_validation_error(self, message: str) -> None:
        error_label = self.query_one("#validation-error", Static)
        error_label.update(message)
        error_label.set_class(bool(message), "visible")

    def _start_dictionary_load(self) -> None:
        self._load_request_id += 1
        request_id = self._load_request_id
        self._loading = True
        self._error_message = ""
        self._refresh_status()
        self._load_dictionary_worker(
            request_id=request_id,
            lang=self.session.lang,
            wordlength=self.session.wordlength,
            asciionly=self.session.asciionly,
        )

    @work(thread=True)
    def _load_dictionary_worker(
        self,
        *,
        request_id: int,
        lang: str,
        wordlength: int,
        asciionly: bool,
    ) -> None:
        try:
            words = self._dict_loader(lang, wordlength, asciionly=asciionly)
        except Exception as exc:  # noqa: BLE001 - surface load errors in UI
            self.call_from_thread(self._on_dictionary_error, request_id, str(exc))
            return
        self.call_from_thread(self._on_dictionary_loaded, request_id, words)

    def _on_dictionary_loaded(self, request_id: int, words: list[Word]) -> None:
        if request_id != self._load_request_id:
            return
        self._loading = False
        self._error_message = ""
        self.session.set_wordlist(words)
        self._refresh_views()

    def _on_dictionary_error(self, request_id: int, message: str) -> None:
        if request_id != self._load_request_id:
            return
        self._loading = False
        self._error_message = f"Dictionary error: {message}"
        self._refresh_status()

    def _refresh_status(self) -> None:
        status = self.query_one("#status-bar", Static)
        spinner = self.query_one("#loading-indicator", LoadingIndicator)
        spinner.set_class(self._loading, "visible")
        status.set_class(bool(self._error_message), "error")
        if self._loading:
            status.update(
                f"Loading '{self.session.lang}' (length {self.session.wordlength})..."
            )
        elif self._error_message:
            status.update(self._error_message)
        else:
            shown = len(self.session.suggestions)
            total = self.session.remaining_count
            status.update(f"Ready - {total:,} matching words (showing top {shown})")

    def _refresh_board(self) -> None:
        board = self.query_one("#guess-board", ScrollableContainer)
        board.remove_children()
        for row_idx, entry in enumerate(self.session.entries):
            tiles = [
                TileButton(char, state, row_idx, col_idx)
                for col_idx, (char, state) in enumerate(
                    zip(entry.guess, entry.hints, strict=True)
                )
            ]
            row = Horizontal(
                *tiles,
                RemoveGuessButton(row_idx),
                classes="guess-row",
            )
            board.mount(row)

    def _refresh_rich_summary(self) -> None:
        summary = self.query_one("#rich-summary", Static)
        if not self.session.entries:
            summary.update("")
            return
        panels = [
            rich_render.render_guess_hint(entry.guess, entry.hint_str)
            for entry in self.session.entries
        ]
        summary.update(Group(*panels))

    def _refresh_suggestions(self) -> None:
        table = self.query_one("#suggestions-table", DataTable)
        table.clear(columns=False)
        for suggestion in self.session.suggestions:
            table.add_row(
                str(suggestion.rank),
                f"{suggestion.coverage:0.3}",
                suggestion.word,
                key=suggestion.word,
            )

    def _refresh_views(self) -> None:
        self.query_one("#compact-settings-summary", Static).update(
            self._format_settings_summary()
        )
        guess_input = self.query_one("#guess-input", Input)
        guess_input.placeholder = f"Enter {self.session.wordlength}-letter guess"
        self._refresh_status()
        self._refresh_board()
        self._refresh_rich_summary()
        self._refresh_suggestions()

    def _submit_guess(self) -> None:
        guess_input = self.query_one("#guess-input", Input)
        try:
            self.session.add_guess(guess_input.value)
        except ValueError as exc:
            self._set_validation_error(str(exc))
            return
        self._set_validation_error("")
        guess_input.value = ""
        self._refresh_views()

    def action_focus_input(self) -> None:
        """Move focus to the next-guess input field."""
        self.query_one("#guess-input", Input).focus()

    def action_undo_guess(self) -> None:
        """Remove the last guess row and refresh suggestions."""
        if self.session.undo() is not None:
            self._set_validation_error("")
            self._refresh_views()

    def action_reset_guesses(self) -> None:
        """Clear all guesses while preserving current settings."""
        self.session.reset()
        self._set_validation_error("")
        self._refresh_views()

    def action_toggle_settings(self) -> None:
        """Expand or collapse the full settings bar in compact modes."""
        if not self._was_compact:
            return
        self._settings_expanded = not self._settings_expanded
        self.query_one("#settings-bar", Horizontal).set_class(
            self._settings_expanded, "expanded"
        )

    def action_toggle_summary(self) -> None:
        """Toggle visibility of the Rich summary panel on short terminals."""
        if not self.screen.has_class("short"):
            return
        self._summary_expanded = not self._summary_expanded
        self.query_one("#rich-summary", Static).set_class(
            self._summary_expanded, "force-visible"
        )

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle Enter in the next-guess input."""
        if event.input.id == "guess-input":
            self._submit_guess()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle clicks/activations for tiles, remove, add, undo, reset, and cfg."""
        button = event.button
        if isinstance(button, TileButton):
            new_state = self.session.cycle_tile(button.row_index, button.col_index)
            button.set_state(new_state)
            self._refresh_status()
            self._refresh_rich_summary()
            self._refresh_suggestions()
        elif isinstance(button, RemoveGuessButton):
            self.session.remove_guess(button.row_index)
            self._refresh_views()
        elif button.id == "add-button":
            self._submit_guess()
        elif button.id in {"undo-button", "compact-undo-button"}:
            self.action_undo_guess()
        elif button.id in {"reset-button", "compact-reset-button"}:
            self.action_reset_guesses()
        elif button.id == "settings-toggle-button":
            self.action_toggle_settings()

    def on_select_changed(self, event: Select.Changed) -> None:
        """Reload the dictionary when language or word length changes."""
        if event.value == Select.BLANK:
            return
        if event.select.id == "lang-select":
            changed = self.session.set_settings(lang=str(event.value))
        elif event.select.id == "length-select" and isinstance(event.value, int):
            changed = self.session.set_settings(wordlength=event.value)
        else:
            return

        if changed:
            self._refresh_views()
            self._start_dictionary_load()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        """Reload the dictionary when ASCII-only filtering toggles."""
        if event.checkbox.id != "ascii-checkbox":
            return
        if self.session.set_settings(asciionly=event.value):
            self._refresh_views()
            self._start_dictionary_load()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Prefill and focus the guess input with the selected suggestion."""
        if event.row_key.value is None:
            return
        guess_input = self.query_one("#guess-input", Input)
        guess_input.value = str(event.row_key.value)
        guess_input.focus()


def _clear_stale_terminal_size_env() -> None:
    """Drop stale ``LINES``/``COLUMNS`` env vars when a real TTY size is available."""
    if not sys.stdout.isatty():
        return
    try:
        size = os.get_terminal_size()
    except (OSError, ValueError):
        return
    if size.columns > 0 and size.lines > 0:
        os.environ.pop("COLUMNS", None)
        os.environ.pop("LINES", None)


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the ``wordle-guru-tui`` console script."""
    parser = argparse.ArgumentParser(
        prog="wordle-guru-tui",
        description="Interactive Assist-mode Textual TUI for Wordle Guru.",
    )
    parser.parse_args(argv)
    _clear_stale_terminal_size_env()
    WordleGuruTUI().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
