import asyncio
import sys
import threading
import time
import types
import uuid
from pathlib import Path
from typing import Any

import pytest

from wordle_guru import telemetry


def _fake_module(name: str, **attrs: object) -> types.ModuleType:
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    return mod


def test_load_telemetry_config_missing_resource_returns_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _missing() -> str:
        raise FileNotFoundError

    monkeypatch.setattr(telemetry, "_read_bundled_config_text", _missing)
    cfg = telemetry.load_telemetry_config()
    assert cfg.enabled is False
    assert cfg.openpanel is None
    assert cfg.posthog is None
    assert cfg.deploy_channel is None


def test_parse_telemetry_config_supports_cloud_self_hosted_and_skips_partial() -> None:
    cfg = telemetry.parse_telemetry_config(
        {
            "openpanel": {
                "url": "https://op.selfhosted.example///",
                "token": " op-client-id ",
            },
            "posthog": {
                "url": "https://eu.i.posthog.com/",
                "token": "phc_eu_key",
            },
            "deploy_channel": "release",
        }
    )
    assert cfg.enabled is True
    assert cfg.openpanel == telemetry.ProviderConfig(
        "https://op.selfhosted.example",
        "op-client-id",
    )
    assert cfg.posthog == telemetry.ProviderConfig(
        "https://eu.i.posthog.com",
        "phc_eu_key",
    )
    assert cfg.deploy_channel == "release"

    partial = telemetry.parse_telemetry_config(
        {
            "openpanel": {"url": "https://api.openpanel.dev", "token": ""},
            "posthog": {"url": "ftp://invalid.example", "token": "phc_bad"},
        }
    )
    assert partial.enabled is False


def test_endpoint_normalization_and_wire_payloads() -> None:
    assert (
        telemetry.openpanel_track_url("https://api.openpanel.dev/")
        == "https://api.openpanel.dev/track"
    )
    assert (
        telemetry.openpanel_track_url("https://op.local/track/")
        == "https://op.local/track"
    )
    assert (
        telemetry.posthog_capture_url("https://us.i.posthog.com")
        == "https://us.i.posthog.com/i/v0/e/"
    )
    assert (
        telemetry.posthog_capture_url("https://ph.local/i/v0/e/")
        == "https://ph.local/i/v0/e/"
    )

    op_req = telemetry.build_openpanel_request(
        telemetry.ProviderConfig("https://api.openpanel.dev", "op-123"),
        event="app_started",
        distinct_id="anon-1",
        properties={"frontend": "tui"},
        user_agent="wordle-guru/1.0 (darwin)",
    )
    assert op_req.url == "https://api.openpanel.dev/track"
    assert op_req.headers["openpanel-client-id"] == "op-123"
    assert op_req.headers["Content-Type"] == "application/json"
    assert op_req.headers["User-Agent"] == "wordle-guru/1.0 (darwin)"
    assert op_req.payload == {
        "type": "track",
        "payload": {
            "name": "app_started",
            "profileId": "anon-1",
            "properties": {"frontend": "tui"},
        },
    }

    ph_req = telemetry.build_posthog_request(
        telemetry.ProviderConfig("https://eu.i.posthog.com", "phc_123"),
        event="app_started",
        distinct_id="anon-1",
        properties={"frontend": "tui"},
        timestamp="2026-12-31T10:00:00+00:00",
    )
    assert ph_req.url == "https://eu.i.posthog.com/i/v0/e/"
    assert ph_req.payload == {
        "api_key": "phc_123",
        "event": "app_started",
        "distinct_id": "anon-1",
        "properties": {"frontend": "tui"},
        "timestamp": "2026-12-31T10:00:00+00:00",
    }


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({}, False),
        ({"DO_NOT_TRACK": "1"}, True),
        ({"DO_NOT_TRACK": "true"}, True),
        ({"DO_NOT_TRACK": "0"}, False),
        ({"DO_NOT_TRACK": "false"}, False),
        ({"WORDLE_GURU_TELEMETRY": "0"}, True),
        ({"WORDLE_GURU_TELEMETRY": "FALSE"}, True),
        ({"WORDLE_GURU_TELEMETRY": "off"}, True),
        ({"WORDLE_GURU_TELEMETRY": "no"}, True),
        ({"WORDLE_GURU_TELEMETRY": "1"}, False),
    ],
)
def test_native_opt_out_env_vars(
    monkeypatch: pytest.MonkeyPatch,
    env: dict[str, str],
    expected: bool,
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    assert telemetry.is_opted_out(env) is expected


def test_emscripten_browser_opt_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "emscripten")

    def _install_fake_js(*, dnt: str | None = None, gpc: bool = False) -> None:
        nav = types.SimpleNamespace(doNotTrack=dnt, globalPrivacyControl=gpc)
        fake_js = _fake_module("js", window=types.SimpleNamespace(navigator=nav))
        monkeypatch.setitem(sys.modules, "js", fake_js)

    _install_fake_js(dnt="1", gpc=False)
    assert telemetry.is_opted_out({}) is True

    _install_fake_js(dnt="0", gpc=True)
    assert telemetry.is_opted_out({}) is True

    _install_fake_js(dnt="0", gpc=False)
    assert telemetry.is_opted_out({}) is False


def test_native_distinct_id_persists_and_reuses(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    id_file = tmp_path / "wordle-guru" / "telemetry_id"
    monkeypatch.setattr(telemetry, "get_native_id_path", lambda: id_file)

    first = telemetry.resolve_distinct_id()
    second = telemetry.resolve_distinct_id()
    assert first == second
    assert str(uuid.UUID(first)) == first
    assert id_file.read_text(encoding="utf-8").strip() == first


def test_native_distinct_id_falls_back_to_ephemeral_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")

    def _broken_path() -> Path:
        msg = "read-only filesystem"
        raise OSError(msg)

    monkeypatch.setattr(telemetry, "get_native_id_path", _broken_path)
    ephemeral = telemetry.resolve_distinct_id()
    assert str(uuid.UUID(ephemeral)) == ephemeral


def test_web_distinct_id_persists_and_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "emscripten")
    backing: dict[str, str] = {}

    class FakeStorage:
        def getItem(self, key: str) -> str | None:  # noqa: N802
            return backing.get(key)

        def setItem(self, key: str, value: str) -> None:  # noqa: N802
            backing[key] = value

    fake_js = _fake_module(
        "js",
        window=types.SimpleNamespace(localStorage=FakeStorage()),
    )
    monkeypatch.setitem(sys.modules, "js", fake_js)

    first = telemetry.resolve_distinct_id()
    second = telemetry.resolve_distinct_id()
    assert first == second
    assert backing[telemetry.WEB_STORAGE_KEY] == first

    class BlockedStorage:
        def getItem(self, key: str) -> str | None:  # noqa: N802
            _ = key
            msg = "SecurityError"
            raise RuntimeError(msg)

    fake_js.__dict__["window"] = types.SimpleNamespace(localStorage=BlockedStorage())
    fallback = telemetry.resolve_distinct_id()
    assert str(uuid.UUID(fallback)) == fallback


def test_opt_out_suppresses_delivery_and_id_creation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    id_file = tmp_path / "wordle-guru" / "telemetry_id"
    monkeypatch.setattr(telemetry, "get_native_id_path", lambda: id_file)

    sent: list[telemetry.HttpRequestSpec] = []
    client = telemetry.TelemetryClient(
        frontend="cli",
        mode="sync",
        config=telemetry.TelemetryConfig(
            openpanel=telemetry.ProviderConfig("https://api.openpanel.dev", "op-1"),
        ),
        sync_sender=lambda spec, _timeout: sent.append(spec),
        environ={"DO_NOT_TRACK": "1"},
    )
    client.track("cli_command_executed", {"command": "suggest"})
    assert sent == []
    assert not id_file.exists()


def test_dual_provider_sync_fanout_and_failure_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(
        telemetry, "get_native_id_path", lambda: tmp_path / "telemetry_id"
    )

    received: list[telemetry.HttpRequestSpec] = []
    lock = threading.Lock()

    def fake_sender(spec: telemetry.HttpRequestSpec, timeout: float) -> None:
        assert timeout <= 1.0
        if spec.provider == "openpanel":
            msg = "simulated openpanel outage"
            raise RuntimeError(msg)
        with lock:
            received.append(spec)

    client = telemetry.TelemetryClient(
        frontend="cli",
        mode="sync",
        config=telemetry.TelemetryConfig(
            openpanel=telemetry.ProviderConfig("https://api.openpanel.dev", "op-1"),
            posthog=telemetry.ProviderConfig("https://us.i.posthog.com", "phc_1"),
            deploy_channel="release",
        ),
        app_version_str="1.2.3",
        sync_sender=fake_sender,
        environ={},
    )
    client.track("cli_command_executed", {"command": "suggest", "guess_count": 2})

    assert len(received) == 1
    assert received[0].provider == "posthog"
    props = received[0].payload["properties"]
    assert props["frontend"] == "cli"
    assert props["app_version"] == "1.2.3"
    assert props["deploy_channel"] == "release"
    assert props["command"] == "suggest"
    assert props["guess_count"] == 2  # noqa: PLR2004


def test_background_mode_dispatches_and_flushes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(
        telemetry, "get_native_id_path", lambda: tmp_path / "telemetry_id"
    )

    received: list[telemetry.HttpRequestSpec] = []

    def fake_sender(spec: telemetry.HttpRequestSpec, _timeout: float) -> None:
        received.append(spec)

    client = telemetry.TelemetryClient(
        frontend="tui",
        mode="background",
        config=telemetry.TelemetryConfig(
            openpanel=telemetry.ProviderConfig("https://op.local", "op-id"),
        ),
        sync_sender=fake_sender,
        environ={},
    )
    client.track("app_started", {"lang": "de"})
    client.flush(timeout=1.0)
    client.close(timeout=1.0)

    assert len(received) == 1
    assert received[0].payload["payload"]["name"] == "app_started"


def test_sync_dual_provider_respects_total_budget(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(
        telemetry, "get_native_id_path", lambda: tmp_path / "telemetry_id"
    )

    def slow_sender(_spec: telemetry.HttpRequestSpec, _timeout: float) -> None:
        time.sleep(0.3)

    client = telemetry.TelemetryClient(
        frontend="cli",
        mode="sync",
        config=telemetry.TelemetryConfig(
            openpanel=telemetry.ProviderConfig("https://op.local", "op-id"),
            posthog=telemetry.ProviderConfig("https://ph.local", "phc_id"),
        ),
        sync_sender=slow_sender,
        environ={},
    )
    start = time.monotonic()
    client.track("cli_command_executed", {"command": "word_list"})
    elapsed = time.monotonic() - start
    assert elapsed < 0.8  # noqa: PLR2004 - concurrent dispatch finishes well under 1s


def test_emscripten_async_dispatch_uses_pyfetch_without_threads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "emscripten")

    calls: list[dict[str, Any]] = []

    class FakeResponse:
        ok = True
        status = 200

    async def fake_pyfetch(url: str, **kwargs: object) -> FakeResponse:
        calls.append({"url": url, **kwargs})
        return FakeResponse()

    fake_pyodide = _fake_module("pyodide")
    fake_pyodide_http = _fake_module("pyodide.http", pyfetch=fake_pyfetch)
    fake_js = _fake_module(
        "js",
        window=types.SimpleNamespace(
            navigator=types.SimpleNamespace(
                doNotTrack="0",
                globalPrivacyControl=False,
            ),
            localStorage=None,
        ),
    )
    monkeypatch.setitem(sys.modules, "pyodide", fake_pyodide)
    monkeypatch.setitem(sys.modules, "pyodide.http", fake_pyodide_http)
    monkeypatch.setitem(sys.modules, "js", fake_js)

    scheduled: list[Any] = []
    client = telemetry.TelemetryClient(
        frontend="gui_web",
        mode="async",
        config=telemetry.TelemetryConfig(
            openpanel=telemetry.ProviderConfig("https://op.example", "op-web"),
            posthog=telemetry.ProviderConfig("https://ph.example", "phc_web"),
        ),
        async_scheduler=lambda fn: scheduled.append(fn),
        environ={},
    )

    client.track("app_started", {"viewport_mode": "wide"})
    assert len(scheduled) == 1
    assert client._worker_thread is None  # noqa: SLF001 - no OS thread spawned on WASM

    asyncio.run(scheduled[0]())
    assert [c["url"] for c in calls] == [
        "https://op.example/track",
        "https://ph.example/i/v0/e/",
    ]
    assert "User-Agent" not in calls[0]["headers"]


def test_status_label_reflects_disabled_enabled_and_opted_out_states(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    id_file = tmp_path / "wordle-guru" / "telemetry_id"
    monkeypatch.setattr(telemetry, "get_native_id_path", lambda: id_file)

    unconfigured = telemetry.TelemetryClient(
        frontend="tui",
        config=telemetry.TelemetryConfig(),
        environ={},
    )
    assert unconfigured.status_label() == "Telemetry: not configured"
    assert unconfigured.status_label(compact=True) == "Telemetry: unconfigured"

    dual_cfg = telemetry.TelemetryConfig(
        openpanel=telemetry.ProviderConfig("https://op.example", "op-1"),
        posthog=telemetry.ProviderConfig("https://ph.example", "phc_1"),
    )
    enabled = telemetry.TelemetryClient(
        frontend="gui_web",
        config=dual_cfg,
        environ={},
    )
    assert enabled.status_label() == "Telemetry: on (openpanel, posthog)"
    assert enabled.status_label(compact=True) == "Telemetry: on"

    opted_out = telemetry.TelemetryClient(
        frontend="gui_desktop",
        config=dual_cfg,
        environ={"DO_NOT_TRACK": "1"},
    )
    assert opted_out.status_label() == "Telemetry: off (opted out)"
    assert opted_out.status_label(compact=True) == "Telemetry: opted out"

    # Querying status must remain side-effect-free and never create ID storage.
    assert not id_file.exists()
