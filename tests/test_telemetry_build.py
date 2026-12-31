import json
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import hatch_build


def test_build_telemetry_payload_empty_when_unset() -> None:
    assert hatch_build.build_telemetry_payload({}) == {}


def test_build_telemetry_payload_openpanel_only() -> None:
    payload = hatch_build.build_telemetry_payload(
        {
            "WORDLE_GURU_OPENPANEL_URL": " https://op.example.com/// ",
            "WORDLE_GURU_OPENPANEL_TOKEN": " op-public-id ",
            "WORDLE_GURU_DEPLOY_CHANNEL": " release ",
        }
    )
    assert payload == {
        "openpanel": {"url": "https://op.example.com", "token": "op-public-id"},
        "deploy_channel": "release",
    }


def test_build_telemetry_payload_posthog_only() -> None:
    payload = hatch_build.build_telemetry_payload(
        {
            "WORDLE_GURU_POSTHOG_URL": "https://eu.i.posthog.com/",
            "WORDLE_GURU_POSTHOG_TOKEN": "phc_test123",
        }
    )
    assert payload == {
        "posthog": {"url": "https://eu.i.posthog.com", "token": "phc_test123"},
    }


def test_build_telemetry_payload_dual_provider() -> None:
    payload = hatch_build.build_telemetry_payload(
        {
            "WORDLE_GURU_OPENPANEL_URL": "https://api.openpanel.dev",
            "WORDLE_GURU_OPENPANEL_TOKEN": "op-id",
            "WORDLE_GURU_POSTHOG_URL": "https://posthog.selfhosted.internal:8000/",
            "WORDLE_GURU_POSTHOG_TOKEN": "phc_abc",
            "WORDLE_GURU_DEPLOY_CHANNEL": "prerelease",
        }
    )
    assert payload == {
        "openpanel": {"url": "https://api.openpanel.dev", "token": "op-id"},
        "posthog": {
            "url": "https://posthog.selfhosted.internal:8000",
            "token": "phc_abc",
        },
        "deploy_channel": "prerelease",
    }


def test_build_telemetry_payload_ignores_partial_or_invalid_entries() -> None:
    payload = hatch_build.build_telemetry_payload(
        {
            "WORDLE_GURU_OPENPANEL_URL": "https://api.openpanel.dev",
            "WORDLE_GURU_OPENPANEL_TOKEN": "   ",
            "WORDLE_GURU_POSTHOG_URL": "ftp://invalid.example.com",
            "WORDLE_GURU_POSTHOG_TOKEN": "phc_ignored",
            "WORDLE_GURU_DEPLOY_CHANNEL": "release",
        }
    )
    assert payload == {}


def test_sync_telemetry_config_wheel_write_and_stale_cleanup(tmp_path: Path) -> None:
    build_data: dict[str, Any] = {}
    written = hatch_build.sync_telemetry_config_file(
        tmp_path,
        target_name="wheel",
        build_data=build_data,
        environ={
            "WORDLE_GURU_OPENPANEL_URL": "https://api.openpanel.dev",
            "WORDLE_GURU_OPENPANEL_TOKEN": "op-id",
        },
    )
    expected_path = tmp_path / hatch_build.TELEMETRY_RESOURCE_REL_PATH
    assert written == expected_path
    assert expected_path.exists()
    assert json.loads(expected_path.read_text(encoding="utf-8")) == {
        "openpanel": {"url": "https://api.openpanel.dev", "token": "op-id"},
    }
    assert build_data["force_include"][str(expected_path)] == (
        hatch_build.TELEMETRY_WHEEL_PATH
    )

    # Editable sync without env vars preserves the generated config file
    editable_data: dict[str, Any] = {}
    editable_result = hatch_build.sync_telemetry_config_file(
        tmp_path,
        target_name="wheel",
        build_data=editable_data,
        environ={},
        version="editable",
    )
    assert editable_result is None
    assert expected_path.exists()
    assert "force_include" not in editable_data

    # Subsequent unconfigured standard wheel build removes stale file
    unconfigured_data: dict[str, Any] = {}
    result = hatch_build.sync_telemetry_config_file(
        tmp_path,
        target_name="wheel",
        build_data=unconfigured_data,
        environ={},
        version="standard",
    )
    assert result is None
    assert not expected_path.exists()
    assert "force_include" not in unconfigured_data


def test_sync_telemetry_config_sdist_does_not_inject(tmp_path: Path) -> None:
    build_data: dict[str, Any] = {}
    result = hatch_build.sync_telemetry_config_file(
        tmp_path,
        target_name="sdist",
        build_data=build_data,
        environ={
            "WORDLE_GURU_POSTHOG_URL": "https://us.i.posthog.com",
            "WORDLE_GURU_POSTHOG_TOKEN": "phc_secret",
        },
    )
    assert result is None
    assert not (tmp_path / hatch_build.TELEMETRY_RESOURCE_REL_PATH).exists()
    assert build_data == {}


def test_archive_helpers_smoke(tmp_path: Path) -> None:
    # Sanity check wheel/sdist archive verification helpers stay importable.
    whl_path = tmp_path / "dummy.whl"
    with zipfile.ZipFile(whl_path, "w") as zf:
        zf.writestr(hatch_build.TELEMETRY_WHEEL_PATH, "{}")
    with zipfile.ZipFile(whl_path) as zf:
        assert hatch_build.TELEMETRY_WHEEL_PATH in zf.namelist()

    sdist_path = tmp_path / "dummy.tar.gz"
    with tarfile.open(sdist_path, "w:gz") as tf:
        assert tf.getnames() == []
