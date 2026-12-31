import asyncio
import json
from collections.abc import Callable
from typing import Any, cast

import flet as ft
import pytest

from wordle_guru.gui import main as gui_main
from wordle_guru.model import LetterState, Word
from wordle_guru.release_notes import (
    UNAVAILABLE_NOTES_MESSAGE,
    ReleaseNotes,
    load_release_notes,
)
from wordle_guru.telemetry import (
    HttpRequestSpec,
    ProviderConfig,
    TelemetryClient,
    TelemetryConfig,
)

MOCK_WORDS = [
    Word("pixel", 10),
    Word("eitel", 9),
    Word("regen", 8),
    Word("stern", 7),
    Word("crane", 6),
]


def _trigger_row_tap(row: ft.DataRow) -> None:
    assert row.on_tap is not None
    assert row.on_double_tap is None
    assert row.on_select_change is None
    handler = cast("Callable[[Any], Any]", row.on_tap)
    handler(None)


def _fake_loader(_lang: str, wordlength: int, *, asciionly: bool) -> list[Word]:
    _ = asciionly
    return [w for w in MOCK_WORDS if len(w.word) == wordlength]


def test_gui_module_is_import_safe_and_exposes_entrypoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = False

    def fake_run(target: Callable[[ft.Page], None]) -> None:
        nonlocal called
        called = True
        assert target is gui_main.main

    assert callable(gui_main.main)
    assert callable(gui_main.run)
    assert not called

    monkeypatch.setattr(ft, "run", fake_run)
    assert gui_main.run() == 0
    assert called


def test_gui_app_has_no_placeholders_and_no_play_mode() -> None:
    app = gui_main.WordleGuruApp()
    assert app.suggestions_area.table.rows == []
    assert app.guessing_area.rows_column.controls == []
    assert not hasattr(app.settings_area, "mode_dropdown")


def test_gui_app_assist_workflow() -> None:
    app = gui_main.WordleGuruApp()
    app.configure(dict_loader=_fake_loader)
    app.start_dictionary_load()

    assert app.session.remaining_count == len(MOCK_WORDS)
    assert len(app.suggestions_area.table.rows) == len(MOCK_WORDS)
    assert f"{len(MOCK_WORDS)} matching words" in (
        app.suggestions_area.status_text.value or ""
    )

    # Invalid guess shows error message and adds no row
    assert app.submit_guess("abc") is False
    assert "expected 5" in (app.guessing_area.error_text.value or "")
    assert app.guessing_area.rows_column.controls == []

    # Valid guess adds clickable tile row
    assert app.submit_guess("regen") is True
    assert app.guessing_area.error_text.value == ""
    assert len(app.guessing_area.rows_column.controls) == 1

    # Cycle tile (row 0, col 3: 'e'): . -> o -> x
    assert app.toggle_tile(0, 3) is LetterState.PRESENT
    assert app.toggle_tile(0, 3) is LetterState.CORRECT
    assert app.session.entries[0].hint_str == "...x."
    assert app.session.remaining_count == 1
    assert len(app.suggestions_area.table.rows) == 1

    # Selecting a suggestion via row on_tap prefills the input without auto-submit
    app.guessing_area.error_text.value = "old error"
    _trigger_row_tap(app.suggestions_area.table.rows[0])
    assert app.guessing_area.next_guess.value == "pixel"
    assert app.guessing_area.error_text.value == ""
    assert len(app.session.entries) == 1

    # Undo and reset refresh suggestions
    app.undo_guess()
    assert app.session.entries == []
    assert len(app.suggestions_area.table.rows) == len(MOCK_WORDS)

    app.submit_guess("stern")
    assert len(app.guessing_area.rows_column.controls) == 1
    app.reset_guesses()
    assert app.session.entries == []
    assert len(app.suggestions_area.table.rows) == len(MOCK_WORDS)


def test_gui_app_handles_dictionary_load_error() -> None:
    def failing_loader(_lang: str, _wordlength: int, *, asciionly: bool) -> list[Word]:
        _ = asciionly
        msg = "network down"
        raise RuntimeError(msg)

    app = gui_main.WordleGuruApp()
    app.configure(dict_loader=failing_loader)
    app.start_dictionary_load()

    assert "Dictionary error: network down" in (
        app.suggestions_area.status_text.value or ""
    )
    assert app.suggestions_area.loading_ring.visible is False


def test_gui_web_runtime_uses_run_task_and_guards_stale_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scheduled: list[Callable[[], Any]] = []
    threads_started: list[Any] = []

    class FakeWebPage:
        web = True

        def run_task(self, handler: Callable[[], Any]) -> None:
            scheduled.append(handler)

        def run_thread(self, handler: Callable[[], Any]) -> None:
            threads_started.append(handler)

    async def fake_async_loader(
        _lang: str, wordlength: int, *, asciionly: bool
    ) -> list[Word]:
        _ = asciionly
        return [w for w in MOCK_WORDS if len(w.word) == wordlength]

    app = gui_main.WordleGuruApp()
    app.configure(async_dict_loader=fake_async_loader)
    monkeypatch.setattr(app, "_mounted_page", FakeWebPage)
    monkeypatch.setattr(app, "update", lambda: None)

    app.start_dictionary_load()
    app.start_dictionary_load()

    expected_tasks = 2
    assert len(scheduled) == expected_tasks
    assert threads_started == []

    # Simulate stale first request finishing after newer request
    app._on_dictionary_loaded(1, [Word("wrong", 1)])  # noqa: SLF001
    assert app.session.wordlist == []

    asyncio.run(scheduled[-1]())
    assert app.session.remaining_count == len(MOCK_WORDS)
    assert len(app.suggestions_area.table.rows) == len(MOCK_WORDS)


def test_gui_web_runtime_handles_async_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scheduled: list[Callable[[], Any]] = []

    class FakeWebPage:
        web = True

        def run_task(self, handler: Callable[[], Any]) -> None:
            scheduled.append(handler)

    async def failing_async_loader(
        _lang: str, _wordlength: int, *, asciionly: bool
    ) -> list[Word]:
        _ = asciionly
        msg = "cors blocked"
        raise RuntimeError(msg)

    app = gui_main.WordleGuruApp()
    app.configure(async_dict_loader=failing_async_loader)
    monkeypatch.setattr(app, "_mounted_page", FakeWebPage)
    monkeypatch.setattr(app, "update", lambda: None)

    app.start_dictionary_load()
    assert len(scheduled) == 1
    asyncio.run(scheduled[0]())

    assert "Dictionary error: cors blocked" in (
        app.suggestions_area.status_text.value or ""
    )
    assert app.suggestions_area.loading_ring.visible is False


def test_gui_suggestion_table_scrolling_and_tap_prefill_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tasks_scheduled: list[Any] = []
    updated = False

    class FakePage:
        def run_task(self, handler: Callable[[], Any]) -> None:
            tasks_scheduled.append(handler)

    app = gui_main.WordleGuruApp()
    app.configure(dict_loader=_fake_loader)
    app.start_dictionary_load()

    table = app.suggestions_area.table
    assert table.scroll == ft.ScrollMode.AUTO
    assert table.expand is True
    assert isinstance(app.suggestions_area.content, ft.Column)
    assert table in app.suggestions_area.content.controls

    monkeypatch.setattr(app, "_mounted_page", FakePage)

    def mark_updated() -> None:
        nonlocal updated
        updated = True

    monkeypatch.setattr(app, "update", mark_updated)

    expected_word = app.session.suggestions[0].word
    _trigger_row_tap(table.rows[0])

    assert app.guessing_area.next_guess.value == expected_word
    assert app.session.entries == []
    assert updated is True
    assert tasks_scheduled == []


def test_gui_viewport_classification_and_tile_scaling() -> None:
    # Unmounted / unknown dimensions default to wide+tall
    assert gui_main._classify_viewport(None, None) == (False, False)  # noqa: SLF001
    assert gui_main._classify_viewport(0, 800) == (False, False)  # noqa: SLF001
    assert gui_main._classify_viewport(1024, 768) == (False, False)  # noqa: SLF001
    assert gui_main._classify_viewport(390, 844) == (True, False)  # noqa: SLF001
    # Narrow + short via shrunk height or bottom view inset (virtual keyboard)
    assert gui_main._classify_viewport(390, 420) == (True, True)  # noqa: SLF001
    assert gui_main._classify_viewport(390, 760, 320) == (True, True)  # noqa: SLF001
    # Wide + short (landscape phone)
    assert gui_main._classify_viewport(844, 390) == (False, True)  # noqa: SLF001

    short_five = gui_main._compute_tile_size(  # noqa: SLF001
        360, 5, is_narrow=True, is_short=True
    )
    assert short_five == gui_main.SHORT_MAX_TILE_SIZE

    narrow_ten = gui_main._compute_tile_size(  # noqa: SLF001
        320, 10, is_narrow=True, is_short=False
    )
    assert narrow_ten == gui_main.MIN_TILE_SIZE

    narrow_one = gui_main._compute_tile_size(  # noqa: SLF001
        320, 1, is_narrow=True, is_short=False
    )
    assert narrow_one == gui_main.MAX_TILE_SIZE

    narrow_seven = gui_main._compute_tile_size(  # noqa: SLF001
        360, 7, is_narrow=True, is_short=False
    )
    assert gui_main.MIN_TILE_SIZE < narrow_seven < gui_main.MAX_TILE_SIZE


def test_gui_responsive_narrow_tall_and_settings_toggle() -> None:
    app = gui_main.WordleGuruApp()
    app.configure(dict_loader=_fake_loader)
    app.start_dictionary_load()

    # Wide+tall default preserves title, full settings, side-by-side layout, table
    assert app.title_text.visible is True
    assert app.settings_area.compact_bar.visible is False
    assert app.settings_area.controls_panel.visible is True
    assert isinstance(app.body_container.content, ft.Row)
    assert app.suggestions_area.table.visible is True
    assert app.suggestions_area.chip_strip.visible is False
    assert app.guessing_area.error_text.visible is False

    # Add a guess with a matching hint so suggestions remain available
    assert app.submit_guess("regen") is True
    assert app.toggle_tile(0, 3) is LetterState.PRESENT
    assert app.toggle_tile(0, 3) is LetterState.CORRECT
    app.guessing_area.next_guess.value = "pix"

    # Narrow+tall: stacks vertically, pins input at bottom, collapses settings
    app.update_viewport(width=390, height=800, update_page=False)
    assert app.title_text.visible is False
    assert app.settings_area.compact_bar.visible is True
    assert app.settings_area.controls_panel.visible is False
    assert isinstance(app.body_container.content, ft.Column)
    assert app.body_container.content.controls[-1] is app.guessing_area.input_row
    assert app.suggestions_area.table.visible is True
    assert app.suggestions_area.chip_strip.visible is False
    assert app.session.entries[0].guess == "regen"
    assert app.guessing_area.next_guess.value == "pix"

    # Expanding/collapsing settings preserves guesses and input
    app.toggle_settings(update_page=False)
    assert app.settings_area.controls_panel.visible is True
    app.toggle_settings(update_page=False)
    assert app.settings_area.controls_panel.visible is False
    assert app.session.entries[0].guess == "regen"
    assert app.guessing_area.next_guess.value == "pix"

    # Wide+short (landscape phone) keeps side-by-side with slim header & table
    app.update_viewport(width=844, height=390, update_page=False)
    assert app.title_text.visible is False
    assert app.settings_area.compact_bar.visible is True
    assert isinstance(app.body_container.content, ft.Row)
    assert app.suggestions_area.table.visible is True
    assert app.suggestions_area.chip_strip.visible is False
    assert app.guessing_area.error_text.visible is False

    # Back to wide+tall restores desktop chrome
    app.update_viewport(width=1024, height=768, update_page=False)
    assert app.title_text.visible is True
    assert app.settings_area.compact_bar.visible is False
    assert app.settings_area.controls_panel.visible is True
    assert isinstance(app.body_container.content, ft.Row)
    assert app.suggestions_area.table.visible is True


def test_gui_responsive_keyboard_open_shows_chips_and_prefills(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = gui_main.WordleGuruApp()
    app.configure(dict_loader=_fake_loader)
    app.start_dictionary_load()
    assert app.submit_guess("regen") is True
    assert app.toggle_tile(0, 3) is LetterState.PRESENT
    assert app.toggle_tile(0, 3) is LetterState.CORRECT

    # Narrow+short via virtual keyboard inset switches to chip strip
    app.update_viewport(
        width=390, height=800, view_insets_bottom=350, update_page=False
    )
    assert app.title_text.visible is False
    assert app.settings_area.compact_bar.visible is True
    assert isinstance(app.body_container.content, ft.Column)
    assert app.suggestions_area.chip_strip.visible is True
    assert app.suggestions_area.table.visible is False
    assert app.suggestions_area.expand is False

    # Guess rows scroll horizontally and cap tile height in short mode
    guess_row = app.guessing_area.rows_column.controls[0]
    assert isinstance(guess_row, ft.Row)
    assert guess_row.scroll == ft.ScrollMode.AUTO
    first_tile = guess_row.controls[0]
    assert isinstance(first_tile, ft.Container)
    assert first_tile.height == gui_main.SHORT_MAX_TILE_SIZE

    # Tapping a suggestion chip prefills without auto-submit or forcing focus
    tasks_scheduled: list[Any] = []

    class FakePage:
        def run_task(self, handler: Callable[[], Any]) -> None:
            tasks_scheduled.append(handler)

    monkeypatch.setattr(app, "_mounted_page", FakePage)
    monkeypatch.setattr(app, "update", lambda: None)

    app._set_error("bad guess")  # noqa: SLF001
    assert app.guessing_area.error_text.visible is True
    chip = app.suggestions_area.chip_strip.controls[0]
    assert isinstance(chip, ft.Chip)
    assert chip.on_click is not None
    expected_word = app.session.suggestions[0].word
    cast("Callable[[Any], Any]", chip.on_click)(None)
    assert app.guessing_area.next_guess.value == expected_word
    assert app.guessing_area.error_text.value == ""
    assert app.guessing_area.error_text.visible is False
    assert len(app.session.entries) == 1
    assert tasks_scheduled == []


def test_gui_did_mount_binds_resize_and_media_handlers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeInsets:
        bottom = 320

    class FakeMedia:
        view_insets = FakeInsets()

    class FakeMobilePage:
        web = True
        width = 360
        height = 740
        media = FakeMedia()
        on_resize: Any = None
        on_media_change: Any = None

        def run_task(self, _handler: Callable[[], Any]) -> None:
            pass

    page = FakeMobilePage()
    app = gui_main.WordleGuruApp()
    app.configure(dict_loader=_fake_loader)
    monkeypatch.setattr(app, "_mounted_page", lambda: page)
    monkeypatch.setattr(app, "update", lambda: None)

    app.did_mount()

    assert page.on_resize is not None
    assert page.on_media_change is not None
    assert app.suggestions_area.chip_strip.visible is True
    assert app.settings_area.compact_bar.visible is True

    # Simulate keyboard closing via media change
    page.media.view_insets.bottom = 0
    page.on_media_change(None)
    assert app.suggestions_area.table.visible is True
    assert app.suggestions_area.chip_strip.visible is False

    # Simulate keyboard opening via browser resize event
    resize_event = cast("Any", type("ResizeEvt", (), {"width": 360, "height": 420})())
    page.on_resize(resize_event)
    assert app.suggestions_area.chip_strip.visible is True
    assert app.suggestions_area.table.visible is False


def test_gui_long_word_tiles_scale_to_min_and_scroll() -> None:
    app = gui_main.WordleGuruApp()
    app.configure(
        dict_loader=lambda _l, n, *, asciionly: (
            [Word("a" * n, 1)] if asciionly else []
        )
    )
    app.apply_settings(wordlength=10)
    app.update_viewport(width=320, height=700, update_page=False)
    assert app.submit_guess("abcdefghij") is True
    row = app.guessing_area.rows_column.controls[0]
    assert isinstance(row, ft.Row)
    assert row.scroll == ft.ScrollMode.AUTO
    tile = row.controls[0]
    assert isinstance(tile, ft.Container)
    assert tile.width == gui_main.MIN_TILE_SIZE
    assert tile.height == gui_main.MIN_TILE_SIZE


def _collect_text_values(control: object) -> list[str]:
    texts: list[str] = []
    if isinstance(control, ft.Text) and control.value is not None:
        texts.append(str(control.value))
    content = getattr(control, "content", None)
    if content is not None:
        texts.extend(_collect_text_values(content))
    controls = getattr(control, "controls", None)
    if isinstance(controls, list):
        for child in controls:
            texts.extend(_collect_text_values(child))
    title = getattr(control, "title", None)
    if title is not None:
        texts.extend(_collect_text_values(title))
    return texts


def test_gui_version_in_work_controls_and_dialog_state_preservation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    notes = load_release_notes(
        {
            "meta": {"title": "structured release notes"},
            "relnotes": {
                "v0.8.0-1": {
                    "meta": {"released": False},
                    "notes": {
                        "features": ["Show bundled release notes in GUI."],
                        "fixes": ["Fix web version fallback."],
                    },
                },
                "v0.8.0": {
                    "meta": {"released": True},
                    "notes": {"features": ["Responsive layouts."]},
                },
            },
        }
    )

    shown_dialogs: list[ft.AlertDialog] = []
    pop_count = 0

    class FakeDialogPage:
        def show_dialog(self, dialog: ft.AlertDialog) -> None:
            shown_dialogs.append(dialog)

        def pop_dialog(self) -> None:
            nonlocal pop_count
            pop_count += 1

        def run_thread(self, target: Callable[[], object]) -> None:
            target()

    app = gui_main.WordleGuruApp()
    app.configure(
        dict_loader=_fake_loader,
        release_notes=notes,
        app_version_str="0.8.0.post1.dev1",
    )
    monkeypatch.setattr(app, "_mounted_page", FakeDialogPage)
    monkeypatch.setattr(app, "update", lambda: None)

    app.start_dictionary_load()
    assert app.submit_guess("regen") is True
    app.guessing_area.next_guess.value = "pix"

    # Wide viewport shows header row with version button and in-work badge
    app.update_viewport(width=1100, height=800, update_page=False)
    assert app.header_row.visible is True
    assert app.version_button.content == "v0.8.0.post1.dev1"
    assert app.in_work_badge.visible is True
    assert app.settings_area.expanded_version_button.visible is False

    # Compact viewport hides header row and exposes compact info icon + expanded version
    app.update_viewport(width=420, height=780, update_page=False)
    assert app.header_row.visible is False
    assert app.settings_area.compact_bar.visible is True
    assert app.settings_area.compact_info_button.icon == ft.Icons.NEW_RELEASES_OUTLINED
    assert app.settings_area.expanded_version_button.visible is True
    assert "0.8.0.post1.dev1" in str(app.settings_area.expanded_version_button.content)
    assert "in-work" in str(app.settings_area.expanded_version_button.content)

    # Opening dialog from compact info button renders version, in-work, and releases
    assert app.settings_area.compact_info_button.on_click is not None
    cast("Callable[[Any], Any]", app.settings_area.compact_info_button.on_click)(None)
    assert len(shown_dialogs) == 1
    dialog = shown_dialogs[0]
    assert dialog.scrollable is True
    joined = "\n".join(_collect_text_values(dialog))
    assert "0.8.0.post1.dev1" in joined
    assert "In Work (Unreleased)" in joined
    assert "Show bundled release notes in GUI." in joined
    assert "Fix web version fallback." in joined
    assert "v0.8.0" in joined
    assert "Responsive layouts." in joined

    # Closing dialog preserves guesses and draft input
    close_btn = dialog.actions[0]
    assert isinstance(close_btn, ft.TextButton)
    assert close_btn.on_click is not None
    cast("Callable[[Any], Any]", close_btn.on_click)(None)
    assert pop_count == 1
    assert len(app.session.entries) == 1
    assert app.guessing_area.next_guess.value == "pix"


def test_gui_tagged_release_omits_in_work_and_unavailable_fallback() -> None:
    tagged = load_release_notes(
        {
            "meta": {},
            "relnotes": {
                "v0.8.0": {
                    "meta": {"released": True},
                    "notes": {"features": ["Released feature."]},
                }
            },
        }
    )
    app = gui_main.WordleGuruApp()
    app.configure(
        dict_loader=_fake_loader,
        release_notes=tagged,
        app_version_str="0.8.0",
    )
    assert app.in_work_badge.visible is False
    assert app.version_button.content == "v0.8.0"
    assert app.settings_area.compact_info_button.icon == ft.Icons.INFO_OUTLINE
    assert app.settings_area.expanded_version_button.content == "v0.8.0"

    # Unavailable notes still open a readable dialog with the app version
    app.configure(
        release_notes=ReleaseNotes(available=False),
        app_version_str="dev",
    )
    dialog = app.open_release_notes()
    joined = "\n".join(_collect_text_values(dialog))
    assert "dev" in joined
    assert UNAVAILABLE_NOTES_MESSAGE in joined


def test_gui_desktop_telemetry_events_omit_words_and_tile_clicks() -> None:
    sent: list[HttpRequestSpec] = []
    client = TelemetryClient(
        frontend="gui_desktop",
        mode="background",
        config=TelemetryConfig(
            posthog=ProviderConfig("https://us.i.posthog.com", "phc_gui"),
        ),
        sync_sender=lambda spec, _timeout: sent.append(spec),
        environ={},
    )

    app = gui_main.WordleGuruApp()
    app.configure(dict_loader=_fake_loader, telemetry=client)
    app.did_mount()

    assert "Telemetry: on (posthog)" in (app.suggestions_area.status_text.value or "")
    assert "Telemetry: on" in (app.settings_area.compact_status_text.value or "")

    assert app.submit_guess("regen") is True
    # Tile cycling must NOT emit telemetry
    app.toggle_tile(0, 3)
    app.toggle_tile(0, 3)

    app.select_suggestion("pixel")
    app.remove_guess(0)
    app.submit_guess("stern")
    app.undo_guess()
    app.submit_guess("crane")
    app.reset_guesses()
    app.apply_settings(lang="en", asciionly=False)
    app.open_release_notes()
    app.will_unmount()

    event_names = [spec.payload["event"] for spec in sent]
    assert "app_started" in event_names
    assert "dictionary_loaded" in event_names
    assert "guess_submitted" in event_names
    assert "suggestion_selected" in event_names
    assert "guess_removed" in event_names
    assert "guess_undone" in event_names
    assert "session_reset" in event_names
    assert "settings_changed" in event_names
    assert "release_notes_opened" in event_names
    assert "tile_cycled" not in event_names

    serialized = json.dumps([spec.payload for spec in sent])
    for secret_word in ("regen", "stern", "crane", "pixel", "eitel"):
        assert secret_word not in serialized

    selected = next(
        spec.payload for spec in sent if spec.payload["event"] == "suggestion_selected"
    )
    assert selected["properties"]["frontend"] == "gui_desktop"
    assert selected["properties"]["rank"] == 1


def test_gui_web_telemetry_uses_run_task_and_handles_load_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scheduled: list[Callable[[], Any]] = []
    sent: list[HttpRequestSpec] = []

    class FakeWebPage:
        web = True
        width = 1024
        height = 768
        on_resize = None
        on_media_change = None

        def run_task(self, handler: Callable[[], Any]) -> None:
            scheduled.append(handler)

        def show_dialog(self, _dialog: ft.AlertDialog) -> None:
            pass

    async def failing_async_loader(
        _lang: str, _wordlength: int, *, asciionly: bool
    ) -> list[Word]:
        _ = asciionly
        msg = "cors failure"
        raise RuntimeError(msg)

    async def fake_async_sender(spec: HttpRequestSpec, _timeout: float) -> None:
        sent.append(spec)
        if spec.provider == "openpanel":
            msg = "simulated web telemetry error"
            raise RuntimeError(msg)

    client = TelemetryClient(
        frontend="gui_web",
        mode="async",
        config=TelemetryConfig(
            openpanel=ProviderConfig("https://op.example", "op_web"),
            posthog=ProviderConfig("https://ph.example", "phc_web"),
        ),
        async_sender=fake_async_sender,
        environ={},
    )

    app = gui_main.WordleGuruApp()
    app.configure(async_dict_loader=failing_async_loader, telemetry=client)
    monkeypatch.setattr(app, "_mounted_page", FakeWebPage)
    monkeypatch.setattr(app, "update", lambda: None)

    app.did_mount()

    # Drain all scheduled async tasks (app_started, dictionary load, load_failed)
    idx = 0
    while idx < len(scheduled):
        asyncio.run(scheduled[idx]())
        idx += 1

    assert client._worker_thread is None  # noqa: SLF001 - web path uses run_task only
    posthog_events = [spec.payload for spec in sent if spec.provider == "posthog"]
    event_names = [evt["event"] for evt in posthog_events]
    assert "app_started" in event_names
    assert "dictionary_load_failed" in event_names
    failed = next(
        evt for evt in posthog_events if evt["event"] == "dictionary_load_failed"
    )
    assert failed["properties"]["frontend"] == "gui_web"
    assert failed["properties"]["error_type"] == "RuntimeError"


@pytest.mark.parametrize(
    ("config", "env", "expected_wide", "expected_compact"),
    [
        (
            TelemetryConfig(),
            {},
            "Telemetry: not configured",
            "Telemetry: unconfigured",
        ),
        (
            TelemetryConfig(
                posthog=ProviderConfig("https://us.i.posthog.com", "phc_gui")
            ),
            {},
            "Telemetry: on (posthog)",
            "Telemetry: on",
        ),
        (
            TelemetryConfig(
                posthog=ProviderConfig("https://us.i.posthog.com", "phc_gui")
            ),
            {"DO_NOT_TRACK": "1"},
            "Telemetry: off (opted out)",
            "Telemetry: opted out",
        ),
    ],
)
def test_gui_status_distinguishes_telemetry_states_in_wide_and_compact(
    config: TelemetryConfig,
    env: dict[str, str],
    expected_wide: str,
    expected_compact: str,
) -> None:
    client = TelemetryClient(
        frontend="gui_desktop",
        mode="background",
        config=config,
        sync_sender=lambda _spec, _timeout: None,
        environ=env,
    )
    app = gui_main.WordleGuruApp()
    app.configure(dict_loader=_fake_loader, telemetry=client)
    app.did_mount()

    assert expected_wide in (app.suggestions_area.status_text.value or "")
    assert expected_compact in (app.settings_area.compact_status_text.value or "")
    app.will_unmount()
