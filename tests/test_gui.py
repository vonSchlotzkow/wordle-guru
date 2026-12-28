import asyncio
from collections.abc import Callable
from typing import Any, cast

import flet as ft
import pytest

from wordle_guru.gui import main as gui_main
from wordle_guru.model import LetterState, Word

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
