import asyncio
import json
import os
import sys
from io import StringIO

import pytest
from rich.console import Console
from textual.widgets import Button, Checkbox, DataTable, Input, Select, Static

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
from wordle_guru.tui import main as tui_main
from wordle_guru.tui.main import (
    ReleaseNotesModal,
    WordleGuruTUI,
    _clear_stale_terminal_size_env,
)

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

            # Valid guess submitted with Enter adds tiles once (no duplicate summary)
            guess_input.value = "regen"
            guess_input.focus()
            await pilot.press("enter")
            await pilot.pause()
            assert len(app.session.entries) == 1
            assert app.session.entries[0].hint_str == "....."
            assert not app.query("#rich-summary")
            assert str(app.query_one("#tile-0-0", Button).label) == "R"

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
            assert not app.query("#rich-summary")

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
            assert not short_app.query("#rich-summary")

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


def _render_static(widget: Static) -> str:
    buf = StringIO()
    Console(file=buf, width=200).print(widget.content)
    return buf.getvalue()


def test_tui_header_and_release_notes_modal_with_unreleased_entries() -> None:
    notes = load_release_notes(
        {
            "meta": {"title": "structured release notes"},
            "relnotes": {
                "v0.8.0-1": {
                    "meta": {"released": False},
                    "notes": {
                        "features": ["Show bundled release notes in TUI."],
                    },
                },
                "v0.8.0": {
                    "meta": {"released": True},
                    "notes": {
                        "features": ["Responsive layouts."],
                    },
                },
            },
        }
    )

    async def run() -> None:
        app = WordleGuruTUI(
            dict_loader=_fake_loader,
            release_notes=notes,
            app_version_str="0.8.0.post1.dev1",
        )
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.pause()

            assert "0.8.0.post1.dev1" in app.title
            assert app.sub_title == "in-work"

            # Add a guess and draft input text before opening modal
            guess_input = app.query_one("#guess-input", Input)
            guess_input.value = "regen"
            guess_input.focus()
            await pilot.press("enter")
            await pilot.pause()
            guess_input.value = "pix"

            # Move focus off the input so 'n' triggers the binding
            app.query_one("#suggestions-table").focus()
            await pilot.press("n")
            await pilot.pause()

            assert isinstance(app.screen, ReleaseNotesModal)
            body = app.screen.query_one("#release-notes-body", Static)
            rendered = _render_static(body)
            assert "0.8.0.post1.dev1" in rendered
            assert "In Work (Unreleased)" in rendered
            assert "Show bundled release notes in TUI." in rendered
            assert "v0.8.0" in rendered
            assert "Responsive layouts." in rendered

            # Dismissing with Escape preserves guesses and input
            await pilot.press("escape")
            await pilot.pause()
            assert not isinstance(app.screen, ReleaseNotesModal)
            assert len(app.session.entries) == 1
            assert app.query_one("#guess-input", Input).value == "pix"

            # Re-open and dismiss via Close button
            await pilot.press("n")
            await pilot.pause()
            assert isinstance(app.screen, ReleaseNotesModal)
            await pilot.click("#close-release-notes")
            await pilot.pause()
            assert not isinstance(app.screen, ReleaseNotesModal)

    asyncio.run(run())


def test_tui_header_omits_in_work_on_tagged_release_and_handles_missing_notes() -> None:
    tagged_notes = load_release_notes(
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

    async def run() -> None:
        tagged_app = WordleGuruTUI(
            dict_loader=_fake_loader,
            release_notes=tagged_notes,
            app_version_str="0.8.0",
        )
        async with tagged_app.run_test(size=(100, 32)) as pilot:
            await pilot.pause()
            assert "0.8.0" in tagged_app.title
            assert tagged_app.sub_title == ""

        unavailable_app = WordleGuruTUI(
            dict_loader=_fake_loader,
            release_notes=ReleaseNotes(available=False),
            app_version_str="dev",
        )
        async with unavailable_app.run_test(size=(100, 32)) as pilot:
            await pilot.pause()
            assert unavailable_app.sub_title == ""
            await pilot.press("n")
            await pilot.pause()
            assert isinstance(unavailable_app.screen, ReleaseNotesModal)
            body = unavailable_app.screen.query_one("#release-notes-body", Static)
            rendered = _render_static(body)
            assert "dev" in rendered
            assert UNAVAILABLE_NOTES_MESSAGE in rendered
            await pilot.press("q")
            await pilot.pause()
            assert not isinstance(unavailable_app.screen, ReleaseNotesModal)

    asyncio.run(run())


def test_tui_cli_version_flag(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(tui_main, "app_version", lambda: "0.8.0.post1.dev1")
    with pytest.raises(SystemExit) as exc_info:
        tui_main.main(["--version"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert "0.8.0.post1.dev1" in captured.out


async def _exercise_tui_telemetry_flow(client: TelemetryClient) -> None:
    app = WordleGuruTUI(dict_loader=_fake_loader, telemetry=client)
    async with app.run_test(size=(120, 35)) as pilot:
        await pilot.pause()
        await pilot.pause()

        guess_input = app.query_one("#guess-input", Input)
        guess_input.value = "regen"
        await pilot.click("#add-button")
        await pilot.pause()

        # Cycling a tile must NOT emit telemetry; cycle 'e' -> o -> x so 'pixel' fits
        await pilot.click("#tile-0-3")
        await pilot.pause()
        await pilot.click("#tile-0-3")
        await pilot.pause()

        table = app.query_one("#suggestions-table", DataTable)
        table.focus()
        await pilot.press("enter")
        await pilot.pause()

        await pilot.click("#remove-0")
        await pilot.pause()

        guess_input.value = "stern"
        await pilot.click("#add-button")
        await pilot.pause()
        await pilot.click("#undo-button")
        await pilot.pause()

        guess_input.value = "crane"
        await pilot.click("#add-button")
        await pilot.pause()
        await pilot.click("#reset-button")
        await pilot.pause()

        app.query_one("#lang-select", Select).value = "en"
        await pilot.pause()
        app.query_one("#ascii-checkbox", Checkbox).value = False
        await pilot.pause()

        await pilot.press("n")
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()


def test_tui_telemetry_emits_metadata_only_events_and_omits_tile_clicks() -> None:
    sent: list[HttpRequestSpec] = []
    client = TelemetryClient(
        frontend="tui",
        mode="background",
        config=TelemetryConfig(
            posthog=ProviderConfig("https://us.i.posthog.com", "phc_tui"),
        ),
        sync_sender=lambda spec, _timeout: sent.append(spec),
        environ={},
    )

    asyncio.run(_exercise_tui_telemetry_flow(client))
    client.flush(timeout=1.0)

    event_names = [spec.payload["event"] for spec in sent]
    expected_events = {
        "app_started",
        "dictionary_loaded",
        "guess_submitted",
        "suggestion_selected",
        "guess_removed",
        "guess_undone",
        "session_reset",
        "settings_changed",
        "release_notes_opened",
    }
    assert expected_events <= set(event_names)
    assert "tile_cycled" not in event_names

    serialized = json.dumps([spec.payload for spec in sent])
    for secret_word in ("regen", "stern", "crane", "pixel", "eitel"):
        assert secret_word not in serialized

    selected_event = next(
        spec.payload for spec in sent if spec.payload["event"] == "suggestion_selected"
    )
    assert selected_event["properties"]["frontend"] == "tui"
    assert isinstance(selected_event["properties"]["rank"], int)


def test_tui_telemetry_dictionary_error_and_broken_sender_resilience() -> None:
    def failing_loader(_lang: str, _wordlength: int, *, asciionly: bool) -> list[Word]:
        _ = asciionly
        msg = "offline"
        raise ConnectionError(msg)

    sent: list[HttpRequestSpec] = []

    def flaky_sender(spec: HttpRequestSpec, _timeout: float) -> None:
        sent.append(spec)
        msg = "telemetry network down"
        raise RuntimeError(msg)

    client = TelemetryClient(
        frontend="tui",
        mode="background",
        config=TelemetryConfig(
            openpanel=ProviderConfig("https://api.openpanel.dev", "op_tui"),
        ),
        sync_sender=flaky_sender,
        environ={},
    )

    async def run() -> None:
        app = WordleGuruTUI(dict_loader=failing_loader, telemetry=client)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.pause()
            status = app.query_one("#status-bar", Static)
            rendered = str(status.render())
            assert "Dictionary error: offline" in rendered
            assert "Telemetry: on (openpanel)" in rendered

    asyncio.run(run())
    client.flush(timeout=1.0)

    failed_events = [
        spec.payload["payload"]
        for spec in sent
        if spec.payload["payload"]["name"] == "dictionary_load_failed"
    ]
    assert len(failed_events) == 1
    assert failed_events[0]["properties"]["error_type"] == "ConnectionError"


@pytest.mark.parametrize(
    ("config", "env", "expected_status"),
    [
        (TelemetryConfig(), {}, "Telemetry: not configured"),
        (
            TelemetryConfig(
                openpanel=ProviderConfig("https://api.openpanel.dev", "op_tui")
            ),
            {},
            "Telemetry: on (openpanel)",
        ),
        (
            TelemetryConfig(
                openpanel=ProviderConfig("https://api.openpanel.dev", "op_tui")
            ),
            {"DO_NOT_TRACK": "1"},
            "Telemetry: off (opted out)",
        ),
    ],
)
def test_tui_status_bar_distinguishes_telemetry_states(
    config: TelemetryConfig,
    env: dict[str, str],
    expected_status: str,
) -> None:
    client = TelemetryClient(
        frontend="tui",
        mode="background",
        config=config,
        sync_sender=lambda _spec, _timeout: None,
        environ=env,
    )

    async def run() -> None:
        app = WordleGuruTUI(dict_loader=_fake_loader, telemetry=client)
        async with app.run_test(size=(120, 35)) as pilot:
            await pilot.pause()
            await pilot.pause()
            status = app.query_one("#status-bar", Static)
            assert expected_status in str(status.render())

    asyncio.run(run())
