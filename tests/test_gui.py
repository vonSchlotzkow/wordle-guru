from collections.abc import Callable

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

    # Selecting a suggestion prefills the input field
    app.select_suggestion("pixel")
    assert app.guessing_area.next_guess.value == "pixel"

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
