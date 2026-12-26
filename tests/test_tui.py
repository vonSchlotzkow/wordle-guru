import asyncio
from io import StringIO

from rich.console import Console
from textual.widgets import Button, DataTable, Input, Static

from wordle_guru.model import LetterState, Word
from wordle_guru.tui.main import WordleGuruTUI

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

            # Undo removes the guess row
            await pilot.click("#undo-button")
            await pilot.pause()
            assert app.session.entries == []
            assert table.row_count == len(MOCK_WORDS)

            # Add again and reset
            guess_input.value = "stern"
            await pilot.click("#add-button")
            await pilot.pause()
            assert len(app.session.entries) == 1
            await pilot.click("#reset-button")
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
