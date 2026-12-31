"""Custom Hatchling build hook for injecting build-time telemetry configuration."""

from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

if TYPE_CHECKING:
    from collections.abc import Mapping

TELEMETRY_RESOURCE_REL_PATH = Path("src/wordle_guru/resources/telemetry_config.json")
TELEMETRY_WHEEL_PATH = "wordle_guru/resources/telemetry_config.json"

ENV_OPENPANEL_URL = "WORDLE_GURU_OPENPANEL_URL"
ENV_OPENPANEL_TOKEN = "WORDLE_GURU_OPENPANEL_TOKEN"  # noqa: S105 - env var name
ENV_POSTHOG_URL = "WORDLE_GURU_POSTHOG_URL"
ENV_POSTHOG_TOKEN = "WORDLE_GURU_POSTHOG_TOKEN"  # noqa: S105 - env var name
ENV_DEPLOY_CHANNEL = "WORDLE_GURU_DEPLOY_CHANNEL"


def _load_build_hook_base() -> type[Any]:
    try:
        mod = importlib.import_module("hatchling.builders.hooks.plugin.interface")
    except ImportError:

        class _FallbackBuildHook:
            root: str = "."
            target_name: str = "wheel"

        return _FallbackBuildHook
    return mod.BuildHookInterface


_BuildHookBase: type[Any] = _load_build_hook_base()


def _normalize_http_url(raw_url: str | None) -> str | None:
    if not raw_url:
        return None
    cleaned = raw_url.strip().rstrip("/")
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return cleaned


def _normalize_provider(
    raw_url: str | None,
    raw_token: str | None,
) -> dict[str, str] | None:
    url = _normalize_http_url(raw_url)
    token = raw_token.strip() if raw_token else ""
    if not url or not token:
        return None
    return {"url": url, "token": token}


def build_telemetry_payload(
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build a JSON-serializable telemetry config dict from build-time env vars."""
    env = os.environ if environ is None else environ
    payload: dict[str, Any] = {}

    openpanel = _normalize_provider(
        env.get(ENV_OPENPANEL_URL),
        env.get(ENV_OPENPANEL_TOKEN),
    )
    if openpanel is not None:
        payload["openpanel"] = openpanel

    posthog = _normalize_provider(
        env.get(ENV_POSTHOG_URL),
        env.get(ENV_POSTHOG_TOKEN),
    )
    if posthog is not None:
        payload["posthog"] = posthog

    if payload:
        channel = (env.get(ENV_DEPLOY_CHANNEL) or "").strip()
        if channel:
            payload["deploy_channel"] = channel

    return payload


def sync_telemetry_config_file(
    root: str | Path,
    *,
    target_name: str,
    build_data: dict[str, Any],
    environ: Mapping[str, str] | None = None,
    version: str = "standard",
) -> Path | None:
    """Write or clean the gitignored telemetry config resource for a build target.

    Returns the written file path when telemetry config was injected into a wheel,
    or ``None`` when no config was injected (unconfigured build or ``sdist``).
    """
    if target_name != "wheel":
        return None

    target_path = Path(root) / TELEMETRY_RESOURCE_REL_PATH
    payload = build_telemetry_payload(environ)

    if not payload:
        if version != "editable":
            target_path.unlink(missing_ok=True)
        return None

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    force_include = build_data.setdefault("force_include", {})
    force_include[str(target_path)] = TELEMETRY_WHEEL_PATH
    return target_path


class CustomBuildHook(_BuildHookBase):
    """Hatchling custom build hook injecting build-time telemetry settings."""

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        """Generate or clean ``telemetry_config.json`` before packaging."""
        sync_telemetry_config_file(
            self.root,
            target_name=self.target_name,
            build_data=build_data,
            version=version,
        )
