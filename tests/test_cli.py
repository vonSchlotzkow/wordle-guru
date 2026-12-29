import json
from io import StringIO
from typing import Any

import pytest
from rich.console import Console

from wordle_guru import cli
from wordle_guru.release_notes import (
    UNAVAILABLE_NOTES_MESSAGE,
    ReleaseNotes,
    load_release_notes,
)

SAMPLE_PAYLOAD: dict[str, Any] = {
    "meta": {
        "title": "structured release notes",
        "generated_by": "reno_structured_output version 0.7.0rc2",
    },
    "relnotes": {
        "v0.8.0-1": {
            "meta": {"released": False},
            "notes": {
                "features": ["Show bundled release notes in CLI."],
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


def _run_cli(monkeypatch: pytest.MonkeyPatch, args: list[str]) -> str:
    buf = StringIO()
    console = Console(file=buf, width=200, force_terminal=False)
    monkeypatch.setattr(cli.app, "console", console)
    with pytest.raises(SystemExit) as exc_info:
        cli.app(args, exit_on_error=False, console=console)
    assert exc_info.value.code == 0
    return buf.getvalue()


def test_cli_version_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli.app, "version", lambda: "0.8.0.post1.dev1")
    output = _run_cli(monkeypatch, ["--version"])
    assert "0.8.0.post1.dev1" in output


def test_cli_release_notes_full(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "app_version", lambda: "0.8.0.post1.dev1")
    monkeypatch.setattr(
        cli, "load_release_notes", lambda: load_release_notes(SAMPLE_PAYLOAD)
    )
    output = _run_cli(monkeypatch, ["release-notes"])
    assert "wordle-guru 0.8.0.post1.dev1" in output
    assert "In Work (Unreleased)" in output
    assert "Show bundled release notes in CLI." in output
    assert "v0.8.0" in output
    assert "Responsive layouts." in output


@pytest.mark.parametrize("flag", ["--in-work", "--unreleased"])
def test_cli_release_notes_in_work_filter(
    monkeypatch: pytest.MonkeyPatch, flag: str
) -> None:
    monkeypatch.setattr(cli, "app_version", lambda: "0.8.0.post1.dev1")
    monkeypatch.setattr(
        cli, "load_release_notes", lambda: load_release_notes(SAMPLE_PAYLOAD)
    )
    output = _run_cli(monkeypatch, ["release-notes", flag])
    assert "In Work (Unreleased)" in output
    assert "Show bundled release notes in CLI." in output
    assert "Responsive layouts." not in output


def test_cli_release_notes_in_work_empty_on_tagged_release(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tagged_payload = {
        "meta": {},
        "relnotes": {
            "v0.8.0": {
                "meta": {"released": True},
                "notes": {"features": ["Released feature."]},
            }
        },
    }
    monkeypatch.setattr(cli, "app_version", lambda: "0.8.0")
    monkeypatch.setattr(
        cli, "load_release_notes", lambda: load_release_notes(tagged_payload)
    )
    output = _run_cli(monkeypatch, ["release-notes", "--in-work"])
    assert "wordle-guru 0.8.0" in output
    assert "No unreleased in-work entries." in output


def test_cli_release_notes_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        cli, "load_release_notes", lambda: load_release_notes(SAMPLE_PAYLOAD)
    )
    _run_cli(monkeypatch, ["release-notes", "--json"])
    captured = capsys.readouterr()
    assert json.loads(captured.out) == SAMPLE_PAYLOAD


def test_cli_release_notes_missing_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "app_version", lambda: "dev")
    monkeypatch.setattr(
        cli, "load_release_notes", lambda: ReleaseNotes(available=False)
    )
    output = _run_cli(monkeypatch, ["release-notes"])
    assert "wordle-guru dev" in output
    assert UNAVAILABLE_NOTES_MESSAGE in output
