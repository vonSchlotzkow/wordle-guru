"""Interactive Assist-mode Flet GUI for Wordle Guru."""

import logging
import sys
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version
from typing import Protocol

from wordle_guru import services
from wordle_guru.model import LetterState, Word
from wordle_guru.session import DEFAULT_SUGGESTION_LIMIT, AssistSession

logger = logging.getLogger(__name__)

try:
    import flet as ft
except ImportError:
    logger.exception(
        "To use the Flet GUI of %s, "
        "install with the optional dependency group 'gui', "
        "e.g. 'pip install %s[gui]'.",
        __package__,
        __package__,
    )
    sys.exit(1)


class DictLoader(Protocol):
    """Callable loading a processed dictionary for the given settings."""

    def __call__(self, lang: str, wordlength: int, /, *, asciionly: bool) -> list[Word]:
        """Return processed words matching the requested parameters."""
        ...


class AsyncDictLoader(Protocol):
    """Async callable loading a processed dictionary for the given settings."""

    async def __call__(
        self, lang: str, wordlength: int, /, *, asciionly: bool
    ) -> list[Word]:
        """Return processed words matching the requested parameters."""
        ...


def _is_web_runtime(page: ft.Page | None) -> bool:
    return sys.platform == "emscripten" or (
        page is not None and bool(getattr(page, "web", False))
    )


async def _default_async_dict_loader(
    lang: str, wordlength: int, *, asciionly: bool
) -> list[Word]:
    return await services.processed_dictionary_async(
        lang=lang,
        allowed_length=wordlength,
        asciionly=asciionly,
    )


_TILE_BGCOLOR: dict[LetterState, str] = {
    LetterState.ABSENT: ft.Colors.GREY_600,
    LetterState.PRESENT: ft.Colors.AMBER_700,
    LetterState.CORRECT: ft.Colors.GREEN_600,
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


def build_letter_tile(
    letter: str,
    state: LetterState,
    on_click: Callable[[ft.Event[ft.Container]], object],
) -> ft.Container:
    """Create a clickable tile container styled for ``state``."""
    return ft.Container(
        content=ft.Text(
            value=letter.upper(),
            text_align=ft.TextAlign.CENTER,
            size=26,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
        ),
        width=52,
        height=52,
        alignment=ft.Alignment.CENTER,
        bgcolor=_TILE_BGCOLOR[state],
        border_radius=6,
        on_click=on_click,
        tooltip="Click to cycle: absent -> present -> correct",
    )


@ft.control
class LetterViz(ft.Container):
    """Single clickable letter tile displaying a guess letter and state."""

    letter: str = ""
    state: LetterState = LetterState.ABSENT

    def init(self) -> None:
        """Configure tile dimensions, label, and color."""
        self.width = 52
        self.height = 52
        self.alignment = ft.Alignment.CENTER
        self.border_radius = 6
        self.bgcolor = _TILE_BGCOLOR[self.state]
        self.content = ft.Text(
            value=self.letter.upper(),
            text_align=ft.TextAlign.CENTER,
            size=26,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
        )


@ft.control
class WordGuess(ft.Container):
    """Row of clickable letter tiles representing one submitted guess."""

    def init(self) -> None:
        """Initialize an empty guess row container."""
        self.content = ft.Row(spacing=6, wrap=True)


@ft.control
class SettingsArea(ft.Container):
    """Top settings toolbar for Assist mode."""

    def init(self) -> None:
        """Build language, ASCII-only, word-length, and action controls."""
        self.lang_dropdown = ft.Dropdown(
            label="Language",
            width=140,
            value=AssistSession().lang,
            options=[
                ft.DropdownOption(key=lang, text=lang.upper())
                for lang in sorted(services.DICTIONARY)
            ],
        )
        self.ascii_checkbox = ft.Checkbox(
            label="ASCII only",
            value=AssistSession().asciionly,
        )
        self.length_label = ft.Text(value=f"Length: {AssistSession().wordlength}")
        self.length_slider = ft.Slider(
            value=AssistSession().wordlength,
            min=1,
            max=10,
            divisions=9,
            label="{value}",
            width=180,
        )
        self.undo_button = ft.OutlinedButton(content="Undo", icon=ft.Icons.UNDO)
        self.reset_button = ft.OutlinedButton(
            content="Reset", icon=ft.Icons.RESTART_ALT
        )
        self.content = ft.Row(
            wrap=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
            controls=[
                self.lang_dropdown,
                self.ascii_checkbox,
                self.length_label,
                self.length_slider,
                ft.VerticalDivider(width=1),
                self.undo_button,
                self.reset_button,
            ],
        )


@ft.control
class GuessingArea(ft.Container):
    """Interactive guess board and next-guess input controls."""

    def init(self) -> None:
        """Build the empty guess rows list, error label, and input row."""
        self.rows_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
        self.error_text = ft.Text(value="", color=ft.Colors.RED_400)
        self.next_guess = ft.TextField(
            label="Next guess",
            hint_text="Enter 5-letter guess",
            expand=True,
        )
        self.add_button = ft.Button(content="Add", icon=ft.Icons.ADD)
        self.content = ft.Column(
            expand=True,
            spacing=10,
            controls=[
                self.rows_column,
                self.error_text,
                ft.Row(
                    controls=[
                        self.next_guess,
                        self.add_button,
                    ],
                    spacing=8,
                ),
            ],
        )
        self.expand = True


@ft.control
class SuggestionArea(ft.Container):
    """Live status indicator and ranked suggestions table."""

    def init(self) -> None:
        """Build the candidate counter, spinner, and data table."""
        self.loading_ring = ft.ProgressRing(width=18, height=18, visible=False)
        self.status_text = ft.Text(value="Loading dictionary...")
        self.table = ft.DataTable(
            columns=[
                ft.DataColumn(label="#", numeric=True),
                ft.DataColumn(label="Coverage", numeric=True),
                ft.DataColumn(label="Word"),
            ],
            rows=[],
        )
        self.content = ft.Column(
            expand=True,
            spacing=8,
            controls=[
                ft.Row(
                    controls=[self.loading_ring, self.status_text],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=8,
                ),
                ft.Column(
                    controls=[self.table],
                    scroll=ft.ScrollMode.AUTO,
                    expand=True,
                ),
            ],
        )
        self.expand = True


@ft.control
class WordleGuruApp(ft.Container):
    """Root Assist-mode Flet application control."""

    def init(self) -> None:
        """Initialize session state, child areas, and event wiring."""
        self.session = AssistSession(limit=DEFAULT_SUGGESTION_LIMIT)
        self._dict_loader: DictLoader = _default_dict_loader
        self._async_dict_loader: AsyncDictLoader = _default_async_dict_loader
        self._load_request_id = 0
        self._loading = False
        self._error_message = ""

        self.settings_area = SettingsArea()
        self.guessing_area = GuessingArea()
        self.suggestions_area = SuggestionArea()

        self._wire_events()

        self.padding = 16
        self.expand = True
        self.content = ft.Column(
            expand=True,
            spacing=12,
            controls=[
                ft.Text(
                    value="Wordle Guru - Assist Mode",
                    size=20,
                    weight=ft.FontWeight.BOLD,
                ),
                self.settings_area,
                ft.Divider(height=1),
                ft.Row(
                    controls=[
                        self.guessing_area,
                        ft.VerticalDivider(width=1),
                        self.suggestions_area,
                    ],
                    expand=True,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    spacing=16,
                ),
            ],
        )
        self.refresh_ui(update_page=False)

    def configure(
        self,
        *,
        session: AssistSession | None = None,
        dict_loader: DictLoader | None = None,
        async_dict_loader: AsyncDictLoader | None = None,
    ) -> None:
        """Inject a custom session or dictionary loader (useful for tests)."""
        if session is not None:
            self.session = session
        if dict_loader is not None:
            self._dict_loader = dict_loader
        if async_dict_loader is not None:
            self._async_dict_loader = async_dict_loader
        self.settings_area.lang_dropdown.value = self.session.lang
        self.settings_area.ascii_checkbox.value = self.session.asciionly
        self.settings_area.length_slider.value = self.session.wordlength
        self.settings_area.length_label.value = f"Length: {self.session.wordlength}"
        self.refresh_ui(update_page=False)

    def _wire_events(self) -> None:
        self.settings_area.lang_dropdown.on_select = self._handle_lang_change
        self.settings_area.ascii_checkbox.on_change = self._handle_ascii_change
        self.settings_area.length_slider.on_change = self._handle_length_preview
        self.settings_area.length_slider.on_change_end = self._handle_length_change
        self.settings_area.undo_button.on_click = lambda _e: self.undo_guess()
        self.settings_area.reset_button.on_click = lambda _e: self.reset_guesses()

        self.guessing_area.next_guess.on_submit = lambda _e: self.submit_guess(
            self.guessing_area.next_guess.value or ""
        )
        self.guessing_area.add_button.on_click = lambda _e: self.submit_guess(
            self.guessing_area.next_guess.value or ""
        )

    def did_mount(self) -> None:
        """Start asynchronous dictionary loading once mounted on a page."""
        self.start_dictionary_load()

    def _mounted_page(self) -> ft.Page | None:
        try:
            return self.page
        except RuntimeError:
            return None

    def _safe_update(self) -> None:
        if self._mounted_page() is not None:
            self.update()

    def start_dictionary_load(self) -> None:
        """Load the active dictionary off the UI thread with stale-result guard."""
        self._load_request_id += 1
        request_id = self._load_request_id
        lang = self.session.lang
        wordlength = self.session.wordlength
        asciionly = self.session.asciionly
        self._loading = True
        self._error_message = ""
        self.refresh_ui()

        def worker() -> None:
            try:
                words = self._dict_loader(lang, wordlength, asciionly=asciionly)
            except Exception as exc:  # noqa: BLE001 - surface load errors in UI
                self._on_dictionary_error(request_id, str(exc))
                return
            self._on_dictionary_loaded(request_id, words)

        async def async_worker() -> None:
            try:
                words = await self._async_dict_loader(
                    lang, wordlength, asciionly=asciionly
                )
            except Exception as exc:  # noqa: BLE001 - surface load errors in UI
                self._on_dictionary_error(request_id, str(exc))
                return
            self._on_dictionary_loaded(request_id, words)

        page = self._mounted_page()
        if page is not None and _is_web_runtime(page):
            page.run_task(async_worker)
        elif page is not None:
            page.run_thread(worker)
        else:
            worker()

    def _on_dictionary_loaded(self, request_id: int, words: list[Word]) -> None:
        if request_id != self._load_request_id:
            return
        self._loading = False
        self._error_message = ""
        self.session.set_wordlist(words)
        self.refresh_ui()

    def _on_dictionary_error(self, request_id: int, message: str) -> None:
        if request_id != self._load_request_id:
            return
        self._loading = False
        self._error_message = f"Dictionary error: {message}"
        self.refresh_ui()

    def apply_settings(
        self,
        *,
        lang: str | None = None,
        wordlength: int | None = None,
        asciionly: bool | None = None,
    ) -> None:
        """Update session settings and reload the dictionary if needed."""
        changed = self.session.set_settings(
            lang=lang,
            wordlength=wordlength,
            asciionly=asciionly,
        )
        self.settings_area.length_label.value = f"Length: {self.session.wordlength}"
        if changed:
            self.guessing_area.error_text.value = ""
            self.refresh_ui()
            self.start_dictionary_load()

    def submit_guess(self, raw_guess: str) -> bool:
        """Validate and append a guess, returning whether submission succeeded."""
        try:
            self.session.add_guess(raw_guess)
        except ValueError as exc:
            self.guessing_area.error_text.value = str(exc)
            self._safe_update()
            return False
        self.guessing_area.error_text.value = ""
        self.guessing_area.next_guess.value = ""
        self.refresh_ui()
        return True

    def toggle_tile(self, row_index: int, col_index: int) -> LetterState:
        """Cycle the tile hint state at ``(row_index, col_index)``."""
        new_state = self.session.cycle_tile(row_index, col_index)
        self.refresh_ui()
        return new_state

    def remove_guess(self, row_index: int) -> None:
        """Remove a specific guess row and refresh suggestions."""
        self.session.remove_guess(row_index)
        self.refresh_ui()

    def undo_guess(self) -> None:
        """Remove the last guess row and refresh suggestions."""
        if self.session.undo() is not None:
            self.guessing_area.error_text.value = ""
            self.refresh_ui()

    def reset_guesses(self) -> None:
        """Clear all guesses while preserving settings and dictionary."""
        self.session.reset()
        self.guessing_area.error_text.value = ""
        self.refresh_ui()

    def select_suggestion(self, word: str) -> None:
        """Prefill the next-guess input field with ``word``."""
        self.guessing_area.next_guess.value = word
        self.guessing_area.error_text.value = ""
        self._safe_update()

    def _handle_lang_change(self, e: ft.Event[ft.Dropdown]) -> None:
        if e.control.value:
            self.apply_settings(lang=str(e.control.value))

    def _handle_ascii_change(self, e: ft.Event[ft.Checkbox]) -> None:
        self.apply_settings(asciionly=bool(e.control.value))

    def _handle_length_preview(self, e: ft.Event[ft.Slider]) -> None:
        length = round(e.control.value or self.session.wordlength)
        self.settings_area.length_label.value = f"Length: {length}"
        self._safe_update()

    def _handle_length_change(self, e: ft.Event[ft.Slider]) -> None:
        length = round(e.control.value or self.session.wordlength)
        self.apply_settings(wordlength=length)

    def _build_guess_rows(self) -> list[ft.Control]:
        rows: list[ft.Control] = []
        for row_idx, entry in enumerate(self.session.entries):
            tiles: list[ft.Control] = [
                build_letter_tile(
                    letter=char,
                    state=state,
                    on_click=lambda _e, r=row_idx, c=col_idx: self.toggle_tile(r, c),
                )
                for col_idx, (char, state) in enumerate(
                    zip(entry.guess, entry.hints, strict=True)
                )
            ]
            tiles.append(
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    tooltip="Remove guess",
                    on_click=lambda _e, r=row_idx: self.remove_guess(r),
                )
            )
            rows.append(
                ft.Row(
                    controls=tiles,
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        return rows

    def _build_suggestion_rows(self) -> list[ft.DataRow]:
        return [
            ft.DataRow(
                cells=[
                    ft.DataCell(str(suggestion.rank)),
                    ft.DataCell(f"{suggestion.coverage:0.3}"),
                    ft.DataCell(suggestion.word),
                ],
                on_tap=lambda _e, word=suggestion.word: self.select_suggestion(word),
            )
            for suggestion in self.session.suggestions
        ]

    def refresh_ui(self, *, update_page: bool = True) -> None:
        """Synchronize all controls with the current ``AssistSession`` state."""
        self.guessing_area.next_guess.hint_text = (
            f"Enter {self.session.wordlength}-letter guess"
        )
        self.guessing_area.rows_column.controls = self._build_guess_rows()

        self.suggestions_area.loading_ring.visible = self._loading
        if self._loading:
            self.suggestions_area.status_text.value = (
                f"Loading '{self.session.lang}' (length {self.session.wordlength})..."
            )
            self.suggestions_area.status_text.color = None
        elif self._error_message:
            self.suggestions_area.status_text.value = self._error_message
            self.suggestions_area.status_text.color = ft.Colors.RED_400
        else:
            shown = len(self.session.suggestions)
            total = self.session.remaining_count
            self.suggestions_area.status_text.value = (
                f"{total:,} matching words (showing top {shown})"
            )
            self.suggestions_area.status_text.color = None

        self.suggestions_area.table.rows = self._build_suggestion_rows()
        if update_page:
            self._safe_update()


def main(page: ft.Page) -> None:
    """Configure the Flet page and mount ``WordleGuruApp``."""
    page.title = f"wordle-guru {_app_version()} (Assist)"
    app = WordleGuruApp()
    page.add(
        ft.SafeArea(
            expand=True,
            content=app,
        )
    )


def run() -> int:
    """Launch the Flet GUI application."""
    ft.run(main)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
