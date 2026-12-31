"""Interactive Assist-mode Flet GUI for Wordle Guru."""

import logging
import sys
import time
from collections.abc import Callable
from typing import Protocol

from wordle_guru import services
from wordle_guru.model import LetterState, Word
from wordle_guru.release_notes import (
    UNAVAILABLE_NOTES_MESSAGE,
    ReleaseEntry,
    ReleaseNotes,
    app_version,
    load_release_notes,
)
from wordle_guru.session import DEFAULT_SUGGESTION_LIMIT, AssistSession
from wordle_guru.telemetry import TelemetryClient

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

NARROW_BREAKPOINT = 720
SHORT_BREAKPOINT = 500
MIN_TILE_SIZE = 28
MAX_TILE_SIZE = 52
SHORT_MAX_TILE_SIZE = 36


def _classify_viewport(
    width: float | None,
    height: float | None,
    view_insets_bottom: float = 0.0,
) -> tuple[bool, bool]:
    """Return ``(is_narrow, is_short)`` for the given viewport metrics."""
    if width is None or height is None or width <= 0 or height <= 0:
        return False, False
    effective_height = max(0.0, height - max(0.0, view_insets_bottom))
    return width < NARROW_BREAKPOINT, effective_height < SHORT_BREAKPOINT


def _extract_viewport(
    page: ft.Page | None,
) -> tuple[float | None, float | None, float]:
    """Safely read ``(width, height, view_insets_bottom)`` from a Flet page."""
    if page is None:
        return None, None, 0.0
    width = getattr(page, "width", None)
    height = getattr(page, "height", None)
    inset_bottom = 0.0
    media = getattr(page, "media", None)
    if media is not None:
        view_insets = getattr(media, "view_insets", None)
        if view_insets is not None:
            raw_bottom = getattr(view_insets, "bottom", 0.0)
            if isinstance(raw_bottom, (int, float)):
                inset_bottom = float(raw_bottom)
    return (
        float(width) if isinstance(width, (int, float)) else None,
        float(height) if isinstance(height, (int, float)) else None,
        inset_bottom,
    )


def _compute_tile_size(
    available_width: float | None,
    wordlength: int,
    *,
    is_narrow: bool,
    is_short: bool,
) -> int:
    """Compute square letter-tile size fitting ``available_width`` safely."""
    max_size = SHORT_MAX_TILE_SIZE if is_short else MAX_TILE_SIZE
    if wordlength <= 0 or available_width is None or available_width <= 0:
        return max_size
    is_compact = is_narrow or is_short
    outer_padding = 8 if is_compact else 16
    remove_btn_width = 36 if is_compact else 44
    gap = 4 if is_compact else 6
    pane_width = available_width if is_narrow else available_width * 0.5
    usable = pane_width - 2 * outer_padding - remove_btn_width - (wordlength - 1) * gap
    fitted = int(usable // wordlength)
    return max(MIN_TILE_SIZE, min(max_size, fitted))


def _default_dict_loader(lang: str, wordlength: int, *, asciionly: bool) -> list[Word]:
    return services.processed_dictionary(
        lang=lang,
        allowed_length=wordlength,
        asciionly=asciionly,
    )


def _build_entry_controls(
    entry: ReleaseEntry,
    *,
    heading: str,
    heading_color: str | None = None,
) -> list[ft.Control]:
    controls: list[ft.Control] = [
        ft.Text(
            value=heading,
            size=15,
            weight=ft.FontWeight.BOLD,
            color=heading_color,
        )
    ]
    for category in entry.categories:
        controls.append(
            ft.Text(
                value=category.label,
                size=13,
                weight=ft.FontWeight.W_600,
            )
        )
        controls.extend(
            ft.Text(
                value=f"• {item}",
                size=13,
                selectable=True,
            )
            for item in category.items
        )
    return controls


def build_release_notes_dialog(
    version: str,
    release_notes: ReleaseNotes,
    on_close: Callable[[object], object],
) -> ft.AlertDialog:
    """Build a scrollable dialog showing app version, in-work, and release notes."""
    title_controls: list[ft.Control] = [
        ft.Text(
            value=f"wordle-guru v{version}",
            size=18,
            weight=ft.FontWeight.BOLD,
        )
    ]
    if release_notes.has_unreleased:
        title_controls.append(
            ft.Container(
                content=ft.Text(
                    value="in-work",
                    size=11,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.BLACK,
                ),
                bgcolor=ft.Colors.AMBER_400,
                border_radius=10,
                padding=ft.Padding.symmetric(horizontal=8, vertical=2),
            )
        )

    body_controls: list[ft.Control] = [
        ft.Text(
            value=f"Version: {version}",
            size=13,
            color=ft.Colors.GREY_400,
            selectable=True,
        )
    ]

    if not release_notes.available:
        body_controls.append(
            ft.Text(
                value=UNAVAILABLE_NOTES_MESSAGE,
                size=13,
                color=ft.Colors.GREY_400,
            )
        )
    else:
        for entry in release_notes.unreleased:
            in_work_section = ft.Container(
                content=ft.Column(
                    spacing=6,
                    tight=True,
                    controls=_build_entry_controls(
                        entry,
                        heading="In Work (Unreleased)",
                        heading_color=ft.Colors.AMBER_400,
                    ),
                ),
                border=ft.Border.all(1, ft.Colors.AMBER_700),
                border_radius=8,
                padding=10,
            )
            body_controls.append(in_work_section)

        for idx, entry in enumerate(release_notes.released):
            if idx > 0 or release_notes.has_unreleased:
                body_controls.append(ft.Divider(height=1))
            body_controls.extend(
                _build_entry_controls(
                    entry,
                    heading=entry.version,
                )
            )

        if not release_notes.unreleased and not release_notes.released:
            body_controls.append(
                ft.Text(
                    value="No release notes available.",
                    size=13,
                    color=ft.Colors.GREY_400,
                )
            )

    return ft.AlertDialog(
        title=ft.Row(
            controls=title_controls,
            spacing=8,
            wrap=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        content=ft.Container(
            width=520,
            content=ft.Column(
                spacing=10,
                tight=True,
                controls=body_controls,
            ),
        ),
        scrollable=True,
        actions=[
            ft.TextButton(content="Close", on_click=on_close),
        ],
    )


def build_letter_tile(
    letter: str,
    state: LetterState,
    on_click: Callable[[ft.Event[ft.Container]], object],
    *,
    size: int = MAX_TILE_SIZE,
) -> ft.Container:
    """Create a clickable tile container styled for ``state``."""
    return ft.Container(
        content=ft.Text(
            value=letter.upper(),
            text_align=ft.TextAlign.CENTER,
            size=max(14, round(size * 0.5)),
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
        ),
        width=size,
        height=size,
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
    """Top settings toolbar for Assist mode with compact collapsible bar."""

    def init(self) -> None:
        """Build language, ASCII-only, word-length, and action controls."""
        defaults = AssistSession()
        self.lang_dropdown = ft.Dropdown(
            label="Language",
            width=140,
            value=defaults.lang,
            options=[
                ft.DropdownOption(key=lang, text=lang.upper())
                for lang in sorted(services.DICTIONARY)
            ],
        )
        self.ascii_checkbox = ft.Checkbox(
            label="ASCII only",
            value=defaults.asciionly,
        )
        self.length_label = ft.Text(value=f"Length: {defaults.wordlength}")
        self.length_slider = ft.Slider(
            value=defaults.wordlength,
            min=1,
            max=10,
            divisions=9,
            label="{value}",
            width=180,
        )
        self.action_divider = ft.VerticalDivider(width=1)
        self.undo_button = ft.OutlinedButton(content="Undo", icon=ft.Icons.UNDO)
        self.reset_button = ft.OutlinedButton(
            content="Reset", icon=ft.Icons.RESTART_ALT
        )
        self.expanded_version_button = ft.TextButton(
            content="vdev",
            icon=ft.Icons.INFO_OUTLINE,
            tooltip="Show release notes",
            visible=False,
        )
        self.controls_panel = ft.Container(
            content=ft.Row(
                wrap=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
                controls=[
                    self.lang_dropdown,
                    self.ascii_checkbox,
                    self.length_label,
                    self.length_slider,
                    self.action_divider,
                    self.undo_button,
                    self.reset_button,
                    self.expanded_version_button,
                ],
            )
        )

        self.compact_loading_ring = ft.ProgressRing(width=16, height=16, visible=False)
        self.compact_status_text = ft.Text(
            value="Loading...",
            size=13,
            overflow=ft.TextOverflow.ELLIPSIS,
            max_lines=1,
            expand=True,
        )
        self.summary_text = ft.Text(
            value=self._format_summary(defaults),
            size=12,
            color=ft.Colors.GREY_400,
        )
        self.compact_undo_button = ft.IconButton(
            icon=ft.Icons.UNDO,
            tooltip="Undo last guess",
            icon_size=20,
        )
        self.compact_reset_button = ft.IconButton(
            icon=ft.Icons.RESTART_ALT,
            tooltip="Reset guesses",
            icon_size=20,
        )
        self.compact_info_button = ft.IconButton(
            icon=ft.Icons.INFO_OUTLINE,
            tooltip="Version & release notes",
            icon_size=20,
        )
        self.settings_toggle_button = ft.IconButton(
            icon=ft.Icons.TUNE,
            tooltip="Toggle settings",
            icon_size=20,
        )
        self.compact_bar = ft.Row(
            visible=False,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
            controls=[
                self.compact_loading_ring,
                self.compact_status_text,
                self.summary_text,
                self.compact_undo_button,
                self.compact_reset_button,
                self.compact_info_button,
                self.settings_toggle_button,
            ],
        )
        self.content = ft.Column(
            spacing=6,
            tight=True,
            controls=[self.compact_bar, self.controls_panel],
        )

    @staticmethod
    def _format_summary(session: AssistSession) -> str:
        parts = [session.lang.upper(), str(session.wordlength)]
        if session.asciionly:
            parts.append("ASCII")
        return " · ".join(parts)

    def update_summary(self, session: AssistSession) -> None:
        """Refresh the compact settings summary label."""
        self.summary_text.value = self._format_summary(session)

    def update_version_controls(self, version: str, *, has_unreleased: bool) -> None:
        """Update compact info icon and expanded-settings version control."""
        icon = (
            ft.Icons.NEW_RELEASES_OUTLINED if has_unreleased else ft.Icons.INFO_OUTLINE
        )
        self.compact_info_button.icon = icon
        self.compact_info_button.icon_color = (
            ft.Colors.AMBER_400 if has_unreleased else None
        )
        self.compact_info_button.tooltip = (
            f"v{version} (in-work) — Release notes"
            if has_unreleased
            else f"v{version} — Release notes"
        )
        self.expanded_version_button.icon = icon
        self.expanded_version_button.content = (
            f"v{version} · in-work" if has_unreleased else f"v{version}"
        )

    def set_mode(self, *, is_compact: bool, expanded: bool) -> None:
        """Switch between full toolbar and compact collapsible header."""
        self.compact_bar.visible = is_compact
        self.action_divider.visible = not is_compact
        self.undo_button.visible = not is_compact
        self.reset_button.visible = not is_compact
        self.expanded_version_button.visible = is_compact
        self.controls_panel.visible = (not is_compact) or expanded


@ft.control
class GuessingArea(ft.Container):
    """Interactive guess board and next-guess input controls."""

    def init(self) -> None:
        """Build the empty guess rows list, error label, and input row."""
        self.rows_column = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
        self.error_text = ft.Text(value="", color=ft.Colors.RED_400, visible=False)
        self.next_guess = ft.TextField(
            label="Next guess",
            hint_text="Enter 5-letter guess",
            expand=True,
        )
        self.add_button = ft.Button(content="Add", icon=ft.Icons.ADD)
        self.input_row = ft.Row(
            controls=[
                self.next_guess,
                self.add_button,
            ],
            spacing=8,
        )
        self.content = ft.Column(
            expand=True,
            spacing=10,
            controls=[
                self.rows_column,
                self.error_text,
                self.input_row,
            ],
        )
        self.expand = True


@ft.control
class SuggestionArea(ft.Container):
    """Live status indicator, ranked suggestions table, and compact chip strip."""

    def init(self) -> None:
        """Build the candidate counter, spinner, data table, and chip strip."""
        self.loading_ring = ft.ProgressRing(width=18, height=18, visible=False)
        self.status_text = ft.Text(value="Loading dictionary...")
        self.status_row = ft.Row(
            controls=[self.loading_ring, self.status_text],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        )
        self.chip_strip = ft.Row(
            controls=[],
            scroll=ft.ScrollMode.AUTO,
            spacing=6,
            visible=False,
        )
        self.table = ft.DataTable(
            columns=[
                ft.DataColumn(label="#", numeric=True),
                ft.DataColumn(label="Coverage", numeric=True),
                ft.DataColumn(label="Word"),
            ],
            rows=[],
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )
        self.content = ft.Column(
            expand=True,
            spacing=8,
            controls=[
                self.status_row,
                self.chip_strip,
                self.table,
            ],
        )
        self.expand = True

    def set_mode(
        self,
        *,
        is_narrow: bool,
        is_short: bool,
    ) -> None:
        """Configure table vs. chip strip density for the current viewport."""
        is_compact = is_narrow or is_short
        use_chips = is_narrow and is_short
        self.status_row.visible = not is_compact
        self.chip_strip.visible = use_chips
        self.table.visible = not use_chips
        self.expand = not use_chips
        if isinstance(self.content, ft.Column):
            self.content.expand = not use_chips
            self.content.spacing = 4 if is_compact else 8
        if is_compact:
            self.table.column_spacing = 16
            self.table.horizontal_margin = 8
            self.table.heading_row_height = 36
            self.table.data_row_min_height = 36
            self.table.data_row_max_height = 42
        else:
            self.table.column_spacing = 56
            self.table.horizontal_margin = 24
            self.table.heading_row_height = 56
            self.table.data_row_min_height = 48
            self.table.data_row_max_height = 48


@ft.control
class WordleGuruApp(ft.Container):
    """Root Assist-mode Flet application control."""

    def init(self) -> None:
        """Initialize session state, child areas, and event wiring."""
        self.session = AssistSession(limit=DEFAULT_SUGGESTION_LIMIT)
        self._dict_loader: DictLoader = _default_dict_loader
        self._async_dict_loader: AsyncDictLoader = _default_async_dict_loader
        self._app_version = app_version()
        self._release_notes = load_release_notes()
        self._telemetry: TelemetryClient | None = None
        self._telemetry_injected = False
        self._active_dialog: ft.AlertDialog | None = None
        self._load_request_id = 0
        self._load_started_at = 0.0
        self._loading = False
        self._error_message = ""
        self._viewport_width: float | None = None
        self._viewport_height: float | None = None
        self._view_insets_bottom = 0.0
        self._is_narrow = False
        self._is_short = False
        self._settings_expanded = False
        self._body_stacked: bool | None = None

        self.title_text = ft.Text(
            value="Wordle Guru - Assist Mode",
            size=20,
            weight=ft.FontWeight.BOLD,
            expand=True,
        )
        self.in_work_badge = ft.Container(
            content=ft.Text(
                value="in-work",
                size=11,
                weight=ft.FontWeight.BOLD,
                color=ft.Colors.BLACK,
            ),
            bgcolor=ft.Colors.AMBER_400,
            border_radius=10,
            padding=ft.Padding.symmetric(horizontal=8, vertical=2),
            tooltip="Includes unreleased in-work changes",
            visible=False,
        )
        self.version_button = ft.TextButton(
            content=f"v{self._app_version}",
            icon=ft.Icons.INFO_OUTLINE,
            tooltip="Show release notes",
        )
        self.header_row = ft.Row(
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
            controls=[
                self.title_text,
                self.in_work_badge,
                self.version_button,
            ],
        )
        self.header_divider = ft.Divider(height=1)
        self.main_vdivider = ft.VerticalDivider(width=1)
        self.main_hdivider = ft.Divider(height=1)
        self.settings_area = SettingsArea()
        self.guessing_area = GuessingArea()
        self.suggestions_area = SuggestionArea()
        self.body_container = ft.Container(expand=True)
        self.root_column = ft.Column(
            expand=True,
            spacing=12,
            controls=[
                self.header_row,
                self.settings_area,
                self.header_divider,
                self.body_container,
            ],
        )

        self._wire_events()
        self._sync_version_controls()

        self.padding = 16
        self.expand = True
        self.content = self.root_column
        self._apply_layout_mode(refresh_rows=False)
        self.refresh_ui(update_page=False)

    def configure(  # noqa: PLR0913 - keyword-only DI hooks for tests
        self,
        *,
        session: AssistSession | None = None,
        dict_loader: DictLoader | None = None,
        async_dict_loader: AsyncDictLoader | None = None,
        release_notes: ReleaseNotes | None = None,
        app_version_str: str | None = None,
        telemetry: TelemetryClient | None = None,
    ) -> None:
        """Inject custom session, loaders, version, release notes, or telemetry."""
        if session is not None:
            self.session = session
        if dict_loader is not None:
            self._dict_loader = dict_loader
        if async_dict_loader is not None:
            self._async_dict_loader = async_dict_loader
        if release_notes is not None:
            self._release_notes = release_notes
        if app_version_str is not None:
            self._app_version = app_version_str
        if telemetry is not None:
            self._telemetry = telemetry
            self._telemetry_injected = True
        self.settings_area.lang_dropdown.value = self.session.lang
        self.settings_area.ascii_checkbox.value = self.session.asciionly
        self.settings_area.length_slider.value = self.session.wordlength
        self.settings_area.length_label.value = f"Length: {self.session.wordlength}"
        self._sync_version_controls()
        self.refresh_ui(update_page=False)

    def _get_telemetry(self) -> TelemetryClient:
        page = self._mounted_page()
        is_web = _is_web_runtime(page)
        scheduler = (
            (lambda handler: page.run_task(handler))
            if is_web and page is not None
            else None
        )
        if self._telemetry is None:
            self._telemetry = TelemetryClient(
                frontend="gui_web" if is_web else "gui_desktop",
                mode="async" if is_web else "background",
                app_version_str=self._app_version,
                async_scheduler=scheduler,
            )
        elif (
            not self._telemetry_injected and is_web and self._telemetry.mode != "async"
        ):
            self._telemetry.close()
            self._telemetry = TelemetryClient(
                frontend="gui_web",
                mode="async",
                app_version_str=self._app_version,
                async_scheduler=scheduler,
            )
        elif (
            scheduler is not None
            and self._telemetry.mode == "async"
            and self._telemetry._async_scheduler is None  # noqa: SLF001
        ):
            self._telemetry.set_async_scheduler(scheduler)
        return self._telemetry

    def _track(self, event: str, **properties: object) -> None:
        try:
            self._get_telemetry().track(event, properties)
        except Exception:  # noqa: BLE001 - telemetry must never disrupt GUI UX
            logger.debug("GUI telemetry failed for %s", event, exc_info=True)

    def _telemetry_status_labels(self) -> tuple[str, str]:
        try:
            client = self._get_telemetry()
            return client.status_label(), client.status_label(compact=True)
        except Exception:  # noqa: BLE001 - status rendering must never fail
            return "Telemetry: not configured", "Telemetry: unconfigured"

    def _viewport_mode(self) -> str:
        if self._is_narrow:
            return "narrow"
        if self._is_short:
            return "short"
        return "wide"

    def _sync_version_controls(self) -> None:
        has_unreleased = self._release_notes.has_unreleased
        self.in_work_badge.visible = has_unreleased
        self.version_button.content = f"v{self._app_version}"
        self.version_button.icon = (
            ft.Icons.NEW_RELEASES_OUTLINED if has_unreleased else ft.Icons.INFO_OUTLINE
        )
        self.settings_area.update_version_controls(
            self._app_version,
            has_unreleased=has_unreleased,
        )

    def open_release_notes(self) -> ft.AlertDialog:
        """Open the scrollable release-notes dialog."""
        self._track(
            "release_notes_opened",
            has_unreleased=self._release_notes.has_unreleased,
        )
        dialog = build_release_notes_dialog(
            self._app_version,
            self._release_notes,
            on_close=lambda _e: self.close_release_notes(),
        )
        dialog.open = True
        self._active_dialog = dialog
        page = self._mounted_page()
        if page is not None:
            page.show_dialog(dialog)
        return dialog

    def close_release_notes(self) -> None:
        """Close the currently open release-notes dialog."""
        if self._active_dialog is not None:
            self._active_dialog.open = False
        self._active_dialog = None
        page = self._mounted_page()
        if page is not None:
            page.pop_dialog()

    def _wire_events(self) -> None:
        self.version_button.on_click = lambda _e: self.open_release_notes()
        self.in_work_badge.on_click = lambda _e: self.open_release_notes()
        self.settings_area.compact_info_button.on_click = (
            lambda _e: self.open_release_notes()
        )
        self.settings_area.expanded_version_button.on_click = (
            lambda _e: self.open_release_notes()
        )
        self.settings_area.lang_dropdown.on_select = self._handle_lang_change
        self.settings_area.ascii_checkbox.on_change = self._handle_ascii_change
        self.settings_area.length_slider.on_change = self._handle_length_preview
        self.settings_area.length_slider.on_change_end = self._handle_length_change
        self.settings_area.undo_button.on_click = lambda _e: self.undo_guess()
        self.settings_area.reset_button.on_click = lambda _e: self.reset_guesses()
        self.settings_area.compact_undo_button.on_click = lambda _e: self.undo_guess()
        self.settings_area.compact_reset_button.on_click = (
            lambda _e: self.reset_guesses()
        )
        self.settings_area.settings_toggle_button.on_click = (
            lambda _e: self.toggle_settings()
        )

        self.guessing_area.next_guess.on_submit = lambda _e: self.submit_guess(
            self.guessing_area.next_guess.value or ""
        )
        self.guessing_area.add_button.on_click = lambda _e: self.submit_guess(
            self.guessing_area.next_guess.value or ""
        )

    def did_mount(self) -> None:
        """Bind viewport listeners and start async dictionary loading."""
        page = self._mounted_page()
        if page is not None:
            page.on_resize = self._handle_page_resize
            page.on_media_change = self._handle_media_change
            width, height, inset_bottom = _extract_viewport(page)
            self.update_viewport(
                width=width,
                height=height,
                view_insets_bottom=inset_bottom,
                update_page=False,
            )
        self._track(
            "app_started",
            lang=self.session.lang,
            wordlength=self.session.wordlength,
            asciionly=self.session.asciionly,
            viewport_mode=self._viewport_mode(),
        )
        self.start_dictionary_load()

    def will_unmount(self) -> None:
        """Flush pending background telemetry events when the GUI unmounts."""
        if self._telemetry is None:
            return
        try:
            self._telemetry.close()
        except Exception:  # noqa: BLE001 - telemetry shutdown must never raise
            logger.debug("GUI telemetry close failed", exc_info=True)

    def _set_error(self, message: str) -> None:
        self.guessing_area.error_text.value = message
        self.guessing_area.error_text.visible = bool(message)

    def _handle_page_resize(self, e: ft.PageResizeEvent) -> None:
        width = float(e.width) if isinstance(e.width, (int, float)) else None
        height = float(e.height) if isinstance(e.height, (int, float)) else None
        _, _, inset_bottom = _extract_viewport(self._mounted_page())
        self.update_viewport(
            width=width,
            height=height,
            view_insets_bottom=inset_bottom,
        )

    def _handle_media_change(self, _e: object) -> None:
        width, height, inset_bottom = _extract_viewport(self._mounted_page())
        self.update_viewport(
            width=width,
            height=height,
            view_insets_bottom=inset_bottom,
        )

    def toggle_settings(self, *, update_page: bool = True) -> None:
        """Expand or collapse the settings controls panel in compact modes."""
        self._settings_expanded = not self._settings_expanded
        self.settings_area.set_mode(
            is_compact=self._is_narrow or self._is_short,
            expanded=self._settings_expanded,
        )
        if update_page:
            self._safe_update()

    def update_viewport(
        self,
        *,
        width: float | None,
        height: float | None,
        view_insets_bottom: float = 0.0,
        update_page: bool = True,
    ) -> None:
        """Update responsive layout mode from viewport metrics."""
        prev_compact = self._is_narrow or self._is_short
        self._viewport_width = width
        self._viewport_height = height
        self._view_insets_bottom = max(0.0, view_insets_bottom)
        self._is_narrow, self._is_short = _classify_viewport(
            width, height, self._view_insets_bottom
        )
        is_compact = self._is_narrow or self._is_short
        if is_compact and not prev_compact:
            self._settings_expanded = False
        self._apply_layout_mode(refresh_rows=True)
        if update_page:
            self._safe_update()

    def _apply_layout_mode(self, *, refresh_rows: bool) -> None:
        is_narrow = self._is_narrow
        is_short = self._is_short
        is_compact = is_narrow or is_short

        self.padding = 8 if is_compact else 16
        self.root_column.spacing = 6 if is_compact else 12
        self.header_row.visible = not is_compact
        self.title_text.visible = not is_compact
        self.settings_area.set_mode(
            is_compact=is_compact,
            expanded=self._settings_expanded,
        )
        self.suggestions_area.set_mode(
            is_narrow=is_narrow,
            is_short=is_short,
        )
        self.guessing_area.rows_column.spacing = 4 if is_compact else 8
        self.guessing_area.next_guess.dense = is_compact
        self.guessing_area.next_guess.content_padding = (
            ft.Padding.symmetric(horizontal=10, vertical=8) if is_compact else None
        )
        self.guessing_area.input_row.spacing = 6 if is_compact else 8
        if isinstance(self.guessing_area.content, ft.Column):
            self.guessing_area.content.spacing = 6 if is_compact else 10
        self.guessing_area.error_text.visible = bool(
            self.guessing_area.error_text.value
        )

        if self._body_stacked != is_narrow:
            self._body_stacked = is_narrow
            if is_narrow:
                self.guessing_area.content = ft.Column(
                    expand=True,
                    spacing=4 if is_compact else 6,
                    controls=[self.guessing_area.rows_column],
                )
                self.body_container.content = ft.Column(
                    expand=True,
                    spacing=6,
                    controls=[
                        self.guessing_area,
                        self.main_hdivider,
                        self.suggestions_area,
                        self.guessing_area.error_text,
                        self.guessing_area.input_row,
                    ],
                )
            else:
                self.guessing_area.content = ft.Column(
                    expand=True,
                    spacing=6 if is_compact else 10,
                    controls=[
                        self.guessing_area.rows_column,
                        self.guessing_area.error_text,
                        self.guessing_area.input_row,
                    ],
                )
                self.body_container.content = ft.Row(
                    controls=[
                        self.guessing_area,
                        self.main_vdivider,
                        self.suggestions_area,
                    ],
                    expand=True,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    spacing=8 if is_compact else 16,
                )

        if refresh_rows:
            self.guessing_area.rows_column.controls = self._build_guess_rows()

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
        self._load_started_at = time.monotonic()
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
                self._on_dictionary_error(request_id, str(exc), type(exc).__name__)
                return
            self._on_dictionary_loaded(request_id, words)

        async def async_worker() -> None:
            try:
                words = await self._async_dict_loader(
                    lang, wordlength, asciionly=asciionly
                )
            except Exception as exc:  # noqa: BLE001 - surface load errors in UI
                self._on_dictionary_error(request_id, str(exc), type(exc).__name__)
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
        duration_ms = round((time.monotonic() - self._load_started_at) * 1000)
        self._loading = False
        self._error_message = ""
        self.session.set_wordlist(words)
        self._track(
            "dictionary_loaded",
            lang=self.session.lang,
            wordlength=self.session.wordlength,
            asciionly=self.session.asciionly,
            word_count=len(words),
            duration_ms=max(0, duration_ms),
        )
        self.refresh_ui()

    def _on_dictionary_error(
        self,
        request_id: int,
        message: str,
        error_type: str = "Exception",
    ) -> None:
        if request_id != self._load_request_id:
            return
        self._loading = False
        self._error_message = f"Dictionary error: {message}"
        self._track(
            "dictionary_load_failed",
            lang=self.session.lang,
            wordlength=self.session.wordlength,
            asciionly=self.session.asciionly,
            error_type=error_type,
        )
        self.refresh_ui()

    def apply_settings(
        self,
        *,
        lang: str | None = None,
        wordlength: int | None = None,
        asciionly: bool | None = None,
    ) -> None:
        """Update session settings and reload the dictionary if needed."""
        changed_fields: list[str] = []
        if lang is not None and lang != self.session.lang:
            changed_fields.append("lang")
        if wordlength is not None and wordlength != self.session.wordlength:
            changed_fields.append("wordlength")
        if asciionly is not None and asciionly != self.session.asciionly:
            changed_fields.append("asciionly")

        changed = self.session.set_settings(
            lang=lang,
            wordlength=wordlength,
            asciionly=asciionly,
        )
        self.settings_area.length_label.value = f"Length: {self.session.wordlength}"
        if changed:
            self._track(
                "settings_changed",
                lang=self.session.lang,
                wordlength=self.session.wordlength,
                asciionly=self.session.asciionly,
                changed_fields=changed_fields,
            )
            self._set_error("")
            self.refresh_ui()
            self.start_dictionary_load()

    def submit_guess(self, raw_guess: str) -> bool:
        """Validate and append a guess, returning whether submission succeeded."""
        try:
            self.session.add_guess(raw_guess)
        except ValueError as exc:
            self._set_error(str(exc))
            self._safe_update()
            return False
        self._set_error("")
        self.guessing_area.next_guess.value = ""
        self._track(
            "guess_submitted",
            lang=self.session.lang,
            wordlength=self.session.wordlength,
            guess_count=len(self.session.entries),
            remaining_count=self.session.remaining_count,
        )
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
        self._track(
            "guess_removed",
            guess_count=len(self.session.entries),
            remaining_count=self.session.remaining_count,
        )
        self.refresh_ui()

    def undo_guess(self) -> None:
        """Remove the last guess row and refresh suggestions."""
        if self.session.undo() is not None:
            self._set_error("")
            self._track(
                "guess_undone",
                guess_count=len(self.session.entries),
                remaining_count=self.session.remaining_count,
            )
            self.refresh_ui()

    def reset_guesses(self) -> None:
        """Clear all guesses while preserving settings and dictionary."""
        cleared_count = len(self.session.entries)
        self.session.reset()
        self._set_error("")
        self._track("session_reset", cleared_guess_count=cleared_count)
        self.refresh_ui()

    def select_suggestion(self, word: str) -> None:
        """Prefill the next-guess input field with ``word``."""
        rank = next(
            (s.rank for s in self.session.suggestions if s.word == word),
            None,
        )
        self._track(
            "suggestion_selected",
            rank=rank,
            remaining_count=self.session.remaining_count,
        )
        self.guessing_area.next_guess.value = word
        self._set_error("")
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
        is_compact = self._is_narrow or self._is_short
        tile_size = _compute_tile_size(
            self._viewport_width,
            self.session.wordlength,
            is_narrow=self._is_narrow,
            is_short=self._is_short,
        )
        tile_spacing = 4 if is_compact else 6
        remove_icon_size = 18 if is_compact else 22
        rows: list[ft.Control] = []
        for row_idx, entry in enumerate(self.session.entries):
            tiles: list[ft.Control] = [
                build_letter_tile(
                    letter=char,
                    state=state,
                    size=tile_size,
                    on_click=lambda _e, r=row_idx, c=col_idx: self.toggle_tile(r, c),
                )
                for col_idx, (char, state) in enumerate(
                    zip(entry.guess, entry.hints, strict=True)
                )
            ]
            tiles.append(
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    icon_size=remove_icon_size,
                    tooltip="Remove guess",
                    on_click=lambda _e, r=row_idx: self.remove_guess(r),
                )
            )
            rows.append(
                ft.Row(
                    controls=tiles,
                    spacing=tile_spacing,
                    scroll=ft.ScrollMode.AUTO,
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

    def _build_suggestion_chips(self) -> list[ft.Control]:
        return [
            ft.Chip(
                label=ft.Text(suggestion.word, size=13),
                tooltip=f"#{suggestion.rank} ({suggestion.coverage:0.3})",
                on_click=lambda _e, word=suggestion.word: self.select_suggestion(word),
                visual_density=ft.VisualDensity.COMPACT,
                padding=ft.Padding.symmetric(horizontal=6, vertical=0),
            )
            for suggestion in self.session.suggestions
        ]

    def refresh_ui(self, *, update_page: bool = True) -> None:
        """Synchronize all controls with the current ``AssistSession`` state."""
        self.settings_area.update_summary(self.session)
        self.guessing_area.next_guess.hint_text = (
            f"Enter {self.session.wordlength}-letter guess"
        )
        self.guessing_area.rows_column.controls = self._build_guess_rows()

        self.suggestions_area.loading_ring.visible = self._loading
        self.settings_area.compact_loading_ring.visible = self._loading
        if self._loading:
            status_msg = (
                f"Loading '{self.session.lang}' (length {self.session.wordlength})..."
            )
            compact_msg = f"Loading {self.session.lang}..."
            status_color = None
        elif self._error_message:
            status_msg = self._error_message
            compact_msg = self._error_message
            status_color = ft.Colors.RED_400
        else:
            shown = len(self.session.suggestions)
            total = self.session.remaining_count
            status_msg = f"{total:,} matching words (showing top {shown})"
            compact_msg = f"{total:,} left"
            status_color = None

        telemetry_full, telemetry_compact = self._telemetry_status_labels()
        self.suggestions_area.status_text.value = f"{status_msg} | {telemetry_full}"
        self.suggestions_area.status_text.color = status_color
        self.settings_area.compact_status_text.value = (
            f"{compact_msg} | {telemetry_compact}"
        )
        self.settings_area.compact_status_text.color = status_color

        self.suggestions_area.table.rows = self._build_suggestion_rows()
        self.suggestions_area.chip_strip.controls = self._build_suggestion_chips()
        if update_page:
            self._safe_update()


def main(page: ft.Page) -> None:
    """Configure the Flet page and mount ``WordleGuruApp``."""
    page.title = f"wordle-guru {app_version()} (Assist)"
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
