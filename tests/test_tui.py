import asyncio
import os
import sys
from io import StringIO

import pytest
from rich.console import Console
from textual.widgets import Button, DataTable, Input, Static

from wordle_guru.model import LetterState, Word
from wordle_guru.tui.main import WordleGuruTUI, _clear_stale_terminal_size_env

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


def test_tui_startup_validation_and_tile_cycling() -> None:
    async def run() -> None:
        app = WordleGuruTUI(dict_loader=_fake_loader)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.pause()

            status = app.query_one("#status-bar", Static)
            assert f"{len(MOCK_WORDS)} matching words" in str(status.render())

            table = app.query_one("#suggestions-table", DataTable)
            assert table.row_count == len(MOCK_WORDS)

            # Invalid guess shows validation error
            guess_input = app.query_one("#guess-input", Input)
            guess_input.value = "abc"
            await pilot.click("#add-button")
            await pilot.pause()
            err = app.query_one("#validation-error", Static)
            assert "expected 5" in str(err.render())
            assert app.session.entries == []

            # Valid guess submitted with Enter adds tiles and updates Rich summary
            guess_input.value = "regen"
            guess_input.focus()
            await pilot.press("enter")
            await pilot.pause()
            assert len(app.session.entries) == 1
            assert app.session.entries[0].hint_str == "....."

            summary_widget = app.query_one("#rich-summary", Static)
            buf = StringIO()
            Console(file=buf, width=80).print(summary_widget.content)
            assert "regen" in buf.getvalue()

            # Cycle tile (row 0, col 3: 'e') via click then keyboard: . -> o -> x
            await pilot.click("#tile-0-3")
            await pilot.pause()
            assert app.session.entries[0].hints[3] is LetterState.PRESENT
            app.query_one("#tile-0-3").focus()
            await pilot.press("enter")
            await pilot.pause()
            assert app.session.entries[0].hints[3] is LetterState.CORRECT
            assert app.session.entries[0].hint_str == "...x."

            assert table.row_count == 1
            assert "1 matching words" in str(status.render())

    asyncio.run(run())


def test_tui_select_undo_and_reset() -> None:
    async def run() -> None:
        app = WordleGuruTUI(dict_loader=_fake_loader)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.pause()

            guess_input = app.query_one("#guess-input", Input)
            table = app.query_one("#suggestions-table", DataTable)

            guess_input.value = "regen"
            guess_input.focus()
            await pilot.press("enter")
            await pilot.pause()
            await pilot.click("#tile-0-3")
            await pilot.pause()
            app.query_one("#tile-0-3").focus()
            await pilot.press("enter")
            await pilot.pause()

            # Select the suggestion row to prefill next guess
            table.focus()
            await pilot.press("enter")
            await pilot.pause()
            assert guess_input.value == "pixel"

            # Undo removes the guess row via compact bar at default 80x24
            await pilot.click("#compact-undo-button")
            await pilot.pause()
            assert app.session.entries == []
            assert table.row_count == len(MOCK_WORDS)

            # Add again and reset via compact bar
            guess_input.value = "stern"
            await pilot.click("#add-button")
            await pilot.pause()
            assert len(app.session.entries) == 1
            await pilot.click("#compact-reset-button")
            await pilot.pause()
            assert app.session.entries == []
            assert table.row_count == len(MOCK_WORDS)

    asyncio.run(run())


def test_tui_dictionary_load_error() -> None:
    def failing_loader(_lang: str, _wordlength: int, *, asciionly: bool) -> list[Word]:
        _ = asciionly
        msg = "offline"
        raise RuntimeError(msg)

    async def run() -> None:
        app = WordleGuruTUI(dict_loader=failing_loader)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.pause()
            status = app.query_one("#status-bar", Static)
            assert "Dictionary error: offline" in str(status.render())
            assert app.query_one("#add-button", Button).disabled is False

    asyncio.run(run())


MAX_WIDE_SUGGESTIONS_WIDTH = 38
MIN_WIDE_GUESSING_WIDTH = 80
TALL_TILE_OUTER_HEIGHT = 3
MIN_STACKED_PANE_WIDTH = 44
WIDE_SHORT_TILE_WIDTH = 5
COMPACT_TERMINAL_WIDTH = 48


def test_tui_responsive_wide_tall_120x35() -> None:
    async def run() -> None:
        app = WordleGuruTUI(dict_loader=_fake_loader)
        async with app.run_test(size=(120, 35)) as pilot:
            await pilot.pause()
            await pilot.pause()

            assert not app.screen.has_class("narrow")
            assert not app.screen.has_class("short")
            assert app.query_one("#settings-bar").display is True
            assert app.query_one("#compact-settings-bar").display is False
            assert (
                app.query_one("#suggestions-pane").size.width
                <= MAX_WIDE_SUGGESTIONS_WIDTH
            )
            assert app.query_one("#guessing-pane").size.width >= MIN_WIDE_GUESSING_WIDTH
            assert app.query_one("#rich-summary").display is True

            guess_input = app.query_one("#guess-input", Input)
            guess_input.value = "regen"
            guess_input.focus()
            await pilot.press("enter")
            await pilot.pause()
            assert app.query_one("#tile-0-0").outer_size.height == (
                TALL_TILE_OUTER_HEIGHT
            )

    asyncio.run(run())


def test_tui_responsive_short_80x24() -> None:
    async def run() -> None:
        short_app = WordleGuruTUI(dict_loader=_fake_loader)
        async with short_app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.pause()

            assert not short_app.screen.has_class("narrow")
            assert short_app.screen.has_class("short")
            assert short_app.query_one("#compact-settings-bar").display is True
            assert short_app.query_one("#settings-bar").display is False
            assert short_app.query_one("#validation-error").display is False
            assert short_app.query_one("#rich-summary").display is False

            guess_input = short_app.query_one("#guess-input", Input)
            guess_input.value = "regen"
            guess_input.focus()
            await pilot.press("enter")
            await pilot.pause()
            assert short_app.query_one("#tile-0-0").outer_size.height == 1
            assert short_app.query_one("#tile-0-0").outer_size.width == (
                WIDE_SHORT_TILE_WIDTH
            )
            assert short_app.query_one("#guess-board").size.height > 0
            assert short_app.query_one("#suggestions-table").size.height > 0
            assert short_app.query_one("#input-row").size.height > 0

            # Toggle Rich summary with 'h'
            short_app.query_one("#suggestions-table").focus()
            await pilot.press("h")
            await pilot.pause()
            assert short_app.query_one("#rich-summary").display is True
            await pilot.press("h")
            await pilot.pause()
            assert short_app.query_one("#rich-summary").display is False

            # Toggle settings panel via button and 'c' key without losing state
            guess_input.value = "pix"
            await pilot.click("#settings-toggle-button")
            await pilot.pause()
            assert short_app.query_one("#settings-bar").display is True
            assert len(short_app.session.entries) == 1
            assert guess_input.value == "pix"

            short_app.query_one("#suggestions-table").focus()
            await pilot.press("c")
            await pilot.pause()
            assert short_app.query_one("#settings-bar").display is False
            assert len(short_app.session.entries) == 1
            assert guess_input.value == "pix"

    asyncio.run(run())


def test_tui_responsive_narrow_short_48x20_stacks_vertically() -> None:
    async def run() -> None:
        app = WordleGuruTUI(dict_loader=_fake_loader)
        async with app.run_test(size=(48, 20)) as pilot:
            await pilot.pause()
            await pilot.pause()

            assert app.screen.has_class("narrow")
            assert app.screen.has_class("short")
            assert app.query_one("#compact-settings-bar").display is True
            assert app.query_one("#settings-bar").display is False

            guessing = app.query_one("#guessing-pane")
            suggestions = app.query_one("#suggestions-pane")
            assert guessing.region.y < suggestions.region.y
            assert guessing.size.width >= MIN_STACKED_PANE_WIDTH
            assert suggestions.size.width >= MIN_STACKED_PANE_WIDTH
            assert guessing.size.height > 0
            assert suggestions.size.height > 0

            guess_input = app.query_one("#guess-input", Input)
            guess_input.value = "regen"
            guess_input.focus()
            await pilot.press("enter")
            await pilot.pause()
            assert app.query_one("#tile-0-0").outer_size.height == 1
            assert app.query_one("#guess-board").size.height > 0
            assert app.query_one("#suggestions-table").size.height > 0
            assert app.query_one("#input-row").size.height > 0

            # Validation error becomes visible only when active
            guess_input.value = "ab"
            await pilot.click("#add-button")
            await pilot.pause()
            assert app.query_one("#validation-error").display is True

            # Expanded settings bar stacks vertically in narrow mode (no right clip)
            await pilot.click("#settings-toggle-button")
            await pilot.pause()
            assert app.query_one("#settings-bar").display is True
            for sel in (
                "#lang-select",
                "#length-select",
                "#ascii-checkbox",
                "#undo-button",
                "#reset-button",
            ):
                region = app.query_one(sel).region
                assert region.x + region.width <= COMPACT_TERMINAL_WIDTH

    asyncio.run(run())


def test_clear_stale_terminal_size_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LINES", "24")
    monkeypatch.setenv("COLUMNS", "80")
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setattr(os, "get_terminal_size", lambda: os.terminal_size((55, 42)))

    _clear_stale_terminal_size_env()

    assert "LINES" not in os.environ
    assert "COLUMNS" not in os.environ
