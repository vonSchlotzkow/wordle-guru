"""Interactive Assist-mode Textual TUI for Wordle Guru."""

import argparse
import logging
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
    from textual import work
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
    #settings-bar {
        height: auto;
        padding: 0 1;
        align: left middle;
        dock: top;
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
    }
    #guessing-pane {
        width: 1fr;
        padding: 1;
    }
    #suggestions-pane {
        width: 38;
        padding: 1;
        border-left: solid $surface-lighten-2;
    }
    #guess-board {
        height: 1fr;
        min-height: 5;
    }
    .guess-row {
        height: 3;
        margin-bottom: 1;
        align: left middle;
    }
    .tile {
        min-width: 5;
        width: 5;
        height: 3;
        margin-right: 1;
        text-style: bold;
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
    #rich-summary {
        height: auto;
        max-height: 10;
        overflow-y: auto;
        margin: 1 0;
    }
    #validation-error {
        height: 1;
        color: $error;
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

    def compose(self) -> ComposeResult:
        """Build the Assist-mode widget tree."""
        yield Header()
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
        """Configure the suggestions table and begin loading the dictionary."""
        table = self.query_one("#suggestions-table", DataTable)
        table.add_columns("#", "Coverage", "Word")
        self._refresh_views()
        self._start_dictionary_load()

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
        guess_input = self.query_one("#guess-input", Input)
        guess_input.placeholder = f"Enter {self.session.wordlength}-letter guess"
        self._refresh_status()
        self._refresh_board()
        self._refresh_rich_summary()
        self._refresh_suggestions()

    def _submit_guess(self) -> None:
        guess_input = self.query_one("#guess-input", Input)
        error_label = self.query_one("#validation-error", Static)
        try:
            self.session.add_guess(guess_input.value)
        except ValueError as exc:
            error_label.update(str(exc))
            return
        error_label.update("")
        guess_input.value = ""
        self._refresh_views()

    def action_focus_input(self) -> None:
        """Move focus to the next-guess input field."""
        self.query_one("#guess-input", Input).focus()

    def action_undo_guess(self) -> None:
        """Remove the last guess row and refresh suggestions."""
        if self.session.undo() is not None:
            self.query_one("#validation-error", Static).update("")
            self._refresh_views()

    def action_reset_guesses(self) -> None:
        """Clear all guesses while preserving current settings."""
        self.session.reset()
        self.query_one("#validation-error", Static).update("")
        self._refresh_views()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle Enter in the next-guess input."""
        if event.input.id == "guess-input":
            self._submit_guess()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle clicks/activations for tiles, remove, add, undo, and reset."""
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
        elif button.id == "undo-button":
            self.action_undo_guess()
        elif button.id == "reset-button":
            self.action_reset_guesses()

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


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the ``wordle-guru-tui`` console script."""
    parser = argparse.ArgumentParser(
        prog="wordle-guru-tui",
        description="Interactive Assist-mode Textual TUI for Wordle Guru.",
    )
    parser.parse_args(argv)
    WordleGuruTUI().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
