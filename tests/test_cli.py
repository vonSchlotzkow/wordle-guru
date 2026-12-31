import json
from io import StringIO
from typing import Any

import pytest
from rich.console import Console

from wordle_guru import cli, services
from wordle_guru.model import Word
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


def test_cli_suggest_emits_metadata_only_telemetry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[HttpRequestSpec] = []

    def make_client() -> TelemetryClient:
        return TelemetryClient(
            frontend="cli",
            mode="sync",
            config=TelemetryConfig(
                posthog=ProviderConfig("https://us.i.posthog.com", "phc_test"),
            ),
            sync_sender=lambda spec, _timeout: sent.append(spec),
            environ={},
        )

    monkeypatch.setattr(cli, "_create_telemetry_client", make_client)
    monkeypatch.setattr(
        services,
        "processed_dictionary",
        lambda **_kwargs: [Word("regen", 10), Word("segel", 8)],
    )

    output = _run_cli(
        monkeypatch,
        ["suggest", "--gh", "regen", ".o.x.", "--top-x", "5", "--lang", "de"],
    )

    assert "Telemetry: on (posthog)" in output
    assert len(sent) == 1
    payload = sent[0].payload
    assert payload["event"] == "cli_command_executed"
    props = payload["properties"]
    assert props["frontend"] == "cli"
    assert props["command"] == "suggest"
    assert props["lang"] == "de"
    assert props["wordlength"] == 5  # noqa: PLR2004
    assert props["guess_count"] == 1
    assert props["top_x_set"] is True
    assert props["success"] is True
    assert "regen" not in json.dumps(payload)
    assert ".o.x." not in json.dumps(payload)


def test_cli_is_in_wordlist_omits_user_word_and_survives_telemetry_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[HttpRequestSpec] = []

    def make_client() -> TelemetryClient:
        return TelemetryClient(
            frontend="cli",
            mode="sync",
            config=TelemetryConfig(
                openpanel=ProviderConfig("https://api.openpanel.dev", "op_test"),
            ),
            sync_sender=lambda spec, _timeout: sent.append(spec),
            environ={},
        )

    monkeypatch.setattr(cli, "_create_telemetry_client", make_client)
    monkeypatch.setattr(
        services,
        "processed_dictionary",
        lambda **_kwargs: [Word("crane", 10)],
    )

    output = _run_cli(monkeypatch, ["is-in-wordlist", "crane", "--lang", "en"])
    assert "'crane' is contained in the wordlist." in output
    assert len(sent) == 1
    assert "crane" not in json.dumps(sent[0].payload)
    assert sent[0].payload["payload"]["properties"]["command"] == "is_in_wordlist"

    def broken_client() -> TelemetryClient:
        msg = "telemetry init boom"
        raise RuntimeError(msg)

    monkeypatch.setattr(cli, "_create_telemetry_client", broken_client)
    output_after_error = _run_cli(
        monkeypatch, ["is-in-wordlist", "crane", "--lang", "en"]
    )
    assert "'crane' is contained in the wordlist." in output_after_error


@pytest.mark.parametrize(
    ("config", "env", "expected_status"),
    [
        (TelemetryConfig(), {}, "Telemetry: not configured"),
        (
            TelemetryConfig(
                posthog=ProviderConfig("https://us.i.posthog.com", "phc_test")
            ),
            {},
            "Telemetry: on (posthog)",
        ),
        (
            TelemetryConfig(
                posthog=ProviderConfig("https://us.i.posthog.com", "phc_test")
            ),
            {"DO_NOT_TRACK": "1"},
            "Telemetry: off (opted out)",
        ),
    ],
)
def test_cli_suggest_status_distinguishes_telemetry_states(
    monkeypatch: pytest.MonkeyPatch,
    config: TelemetryConfig,
    env: dict[str, str],
    expected_status: str,
) -> None:
    def make_client() -> TelemetryClient:
        return TelemetryClient(
            frontend="cli",
            mode="sync",
            config=config,
            sync_sender=lambda _spec, _timeout: None,
            environ=env,
        )

    monkeypatch.setattr(cli, "_create_telemetry_client", make_client)
    monkeypatch.setattr(
        services,
        "processed_dictionary",
        lambda **_kwargs: [Word("regen", 10)],
    )

    output = _run_cli(monkeypatch, ["suggest", "--lang", "de"])
    assert expected_status in output
