"""Optional, privacy-preserving, metadata-only usage telemetry."""

from __future__ import annotations

import asyncio
import importlib
import importlib.resources
import json
import logging
import os
import queue
import sys
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import urlparse

import httpx

from wordle_guru.release_notes import app_version

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Mapping

logger = logging.getLogger(__name__)

_APP_NAME = "wordle-guru"
RESOURCE_FILENAME = "telemetry_config.json"
WEB_STORAGE_KEY = "wordle_guru_anon_id"
NATIVE_ID_FILENAME = "telemetry_id"

ENV_DO_NOT_TRACK = "DO_NOT_TRACK"
ENV_TELEMETRY = "WORDLE_GURU_TELEMETRY"

CLI_REQUEST_TIMEOUT_SECONDS = 0.8
CLI_TOTAL_BUDGET_SECONDS = 1.0
BACKGROUND_REQUEST_TIMEOUT_SECONDS = 2.0
DEFAULT_FLUSH_TIMEOUT_SECONDS = 0.5
DEFAULT_QUEUE_MAXSIZE = 64

FrontendName = Literal["cli", "tui", "gui_desktop", "gui_web"]
DispatchMode = Literal["sync", "background", "async"]

_FALSY_VALUES = frozenset({"0", "false", "off", "no"})
_DNT_DISABLED_VALUES = frozenset({"0", "false"})
_BROWSER_DNT_ENABLED_VALUES = frozenset({"1", "yes"})


@dataclass(frozen=True, slots=True)
class ProviderConfig:
    """Validated base URL and write-only token for one telemetry provider."""

    url: str
    token: str


@dataclass(frozen=True, slots=True)
class TelemetryConfig:
    """Build-injected telemetry configuration for supported providers."""

    openpanel: ProviderConfig | None = None
    posthog: ProviderConfig | None = None
    deploy_channel: str | None = None

    @property
    def enabled(self) -> bool:
        """Return whether at least one provider is configured."""
        return self.openpanel is not None or self.posthog is not None

    @property
    def provider_names(self) -> tuple[str, ...]:
        """Return the ordered names of configured telemetry providers."""
        providers: list[str] = []
        if self.openpanel is not None:
            providers.append("openpanel")
        if self.posthog is not None:
            providers.append("posthog")
        return tuple(providers)


@dataclass(frozen=True, slots=True)
class HttpRequestSpec:
    """Serialized HTTP POST request for a telemetry provider."""

    provider: Literal["openpanel", "posthog"]
    url: str
    headers: dict[str, str]
    payload: dict[str, Any]


type SyncSender = Callable[[HttpRequestSpec, float], None]
type AsyncSender = Callable[[HttpRequestSpec, float], Coroutine[Any, Any, None]]
type AsyncScheduler = Callable[[Callable[[], Coroutine[Any, Any, None]]], object]


def _is_emscripten() -> bool:
    return sys.platform == "emscripten"


def _normalize_http_url(raw_url: object) -> str | None:
    if not isinstance(raw_url, str):
        return None
    cleaned = raw_url.strip().rstrip("/")
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return cleaned


def _parse_provider(raw: object) -> ProviderConfig | None:
    if not isinstance(raw, dict):
        return None
    url = _normalize_http_url(raw.get("url"))
    raw_token = raw.get("token")
    token = raw_token.strip() if isinstance(raw_token, str) else ""
    if not url or not token:
        return None
    return ProviderConfig(url=url, token=token)


def parse_telemetry_config(data: Mapping[str, Any]) -> TelemetryConfig:
    """Parse a JSON mapping into a validated ``TelemetryConfig``."""
    openpanel = _parse_provider(data.get("openpanel"))
    posthog = _parse_provider(data.get("posthog"))
    raw_channel = data.get("deploy_channel")
    deploy_channel = (
        raw_channel.strip()
        if isinstance(raw_channel, str) and raw_channel.strip()
        else None
    )
    return TelemetryConfig(
        openpanel=openpanel,
        posthog=posthog,
        deploy_channel=deploy_channel,
    )


def _read_bundled_config_text() -> str:
    resource = (
        importlib.resources.files("wordle_guru")
        .joinpath("resources")
        .joinpath(RESOURCE_FILENAME)
    )
    return resource.read_text(encoding="utf-8")


def load_telemetry_config(
    raw_data: Mapping[str, Any] | None = None,
) -> TelemetryConfig:
    """Load build-injected telemetry configuration, defaulting to disabled."""
    if raw_data is not None:
        return parse_telemetry_config(raw_data)
    try:
        raw_text = _read_bundled_config_text()
        parsed = json.loads(raw_text)
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return TelemetryConfig()
    if not isinstance(parsed, dict):
        return TelemetryConfig()
    return parse_telemetry_config(parsed)


def openpanel_track_url(base_url: str) -> str:
    """Return the normalized OpenPanel ``/track`` ingestion URL."""
    cleaned = base_url.strip().rstrip("/")
    if cleaned.endswith("/track"):
        return cleaned
    return f"{cleaned}/track"


def posthog_capture_url(base_url: str) -> str:
    """Return the normalized PostHog ``/i/v0/e/`` ingestion URL."""
    cleaned = base_url.strip().rstrip("/")
    if cleaned.endswith(("/i/v0/e", "/capture")):
        return f"{cleaned}/"
    return f"{cleaned}/i/v0/e/"


def build_openpanel_request(
    provider: ProviderConfig,
    *,
    event: str,
    distinct_id: str,
    properties: Mapping[str, Any],
    user_agent: str | None = None,
) -> HttpRequestSpec:
    """Construct the OpenPanel HTTP track request payload and headers."""
    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "openpanel-client-id": provider.token,
    }
    if user_agent:
        headers["User-Agent"] = user_agent
    return HttpRequestSpec(
        provider="openpanel",
        url=openpanel_track_url(provider.url),
        headers=headers,
        payload={
            "type": "track",
            "payload": {
                "name": event,
                "profileId": distinct_id,
                "properties": dict(properties),
            },
        },
    )


def build_posthog_request(
    provider: ProviderConfig,
    *,
    event: str,
    distinct_id: str,
    properties: Mapping[str, Any],
    timestamp: str | None = None,
) -> HttpRequestSpec:
    """Construct the PostHog HTTP capture request payload and headers."""
    ts = timestamp or datetime.now(tz=UTC).isoformat()
    return HttpRequestSpec(
        provider="posthog",
        url=posthog_capture_url(provider.url),
        headers={"Content-Type": "application/json"},
        payload={
            "api_key": provider.token,
            "event": event,
            "distinct_id": distinct_id,
            "properties": dict(properties),
            "timestamp": ts,
        },
    )


def _is_browser_opted_out() -> bool:
    try:
        js_mod = importlib.import_module("js")
        navigator = getattr(getattr(js_mod, "window", None), "navigator", None)
        if navigator is None:
            return False
        dnt = getattr(navigator, "doNotTrack", None)
        if isinstance(dnt, str) and dnt.strip().lower() in _BROWSER_DNT_ENABLED_VALUES:
            return True
        gpc = getattr(navigator, "globalPrivacyControl", False)
        if bool(gpc):
            return True
    except Exception:  # noqa: BLE001 - browser globals may be restricted
        return False
    return False


def is_opted_out(environ: Mapping[str, str] | None = None) -> bool:
    """Return whether runtime opt-out signals disable telemetry."""
    env = os.environ if environ is None else environ

    dnt_raw = env.get(ENV_DO_NOT_TRACK)
    if dnt_raw is not None:
        dnt_val = dnt_raw.strip().lower()
        if dnt_val and dnt_val not in _DNT_DISABLED_VALUES:
            return True

    telemetry_raw = env.get(ENV_TELEMETRY)
    if telemetry_raw is not None and telemetry_raw.strip().lower() in _FALSY_VALUES:
        return True

    if _is_emscripten():
        return _is_browser_opted_out()

    return False


def _parse_valid_uuid(raw: object) -> str | None:
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        return str(uuid.UUID(cleaned))
    except ValueError:
        return None


def get_native_id_path() -> Path:
    """Return the OS-appropriate persistent anonymous telemetry ID path."""
    from platformdirs import user_data_dir  # noqa: PLC0415 - lazy non-WASM import

    return Path(user_data_dir(_APP_NAME)) / NATIVE_ID_FILENAME


def _resolve_web_distinct_id() -> str:
    try:
        js_mod = importlib.import_module("js")
        storage = getattr(getattr(js_mod, "window", None), "localStorage", None)
        if storage is not None:
            existing = _parse_valid_uuid(storage.getItem(WEB_STORAGE_KEY))
            if existing is not None:
                return existing
            generated = str(uuid.uuid4())
            storage.setItem(WEB_STORAGE_KEY, generated)
            return generated
    except Exception:  # noqa: BLE001 - private browsing or sandbox restrictions
        logger.debug("Falling back to ephemeral telemetry ID on web", exc_info=True)
    return str(uuid.uuid4())


def _resolve_native_distinct_id() -> str:
    try:
        id_path = get_native_id_path()
        if id_path.exists():
            existing = _parse_valid_uuid(id_path.read_text(encoding="utf-8"))
            if existing is not None:
                return existing
        generated = str(uuid.uuid4())
        id_path.parent.mkdir(parents=True, exist_ok=True)
        id_path.write_text(f"{generated}\n", encoding="utf-8")
    except Exception:  # noqa: BLE001 - read-only filesystem or permission error
        logger.debug("Falling back to ephemeral telemetry ID on native", exc_info=True)
        return str(uuid.uuid4())
    else:
        return generated


def resolve_distinct_id() -> str:
    """Return a persisted anonymous UUIDv4, falling back to an ephemeral UUIDv4."""
    if _is_emscripten():
        return _resolve_web_distinct_id()
    return _resolve_native_distinct_id()


def _default_sync_send(
    spec: HttpRequestSpec,
    timeout: float,
    *,
    client: httpx.Client | None = None,
) -> None:
    if client is not None:
        response = client.post(
            spec.url,
            json=spec.payload,
            headers=spec.headers,
            timeout=timeout,
        )
        response.raise_for_status()
        return

    with httpx.Client(timeout=timeout) as temp_client:
        response = temp_client.post(
            spec.url,
            json=spec.payload,
            headers=spec.headers,
        )
        response.raise_for_status()


async def _default_async_send(
    spec: HttpRequestSpec,
    request_timeout: float,
) -> None:
    if _is_emscripten():
        pyodide_http = importlib.import_module("pyodide.http")
        response = await pyodide_http.pyfetch(
            spec.url,
            method="POST",
            headers=spec.headers,
            body=json.dumps(spec.payload),
        )
        if not response.ok:
            msg = f"Telemetry HTTP {response.status} from {spec.provider}"
            raise RuntimeError(msg)
        return

    async with httpx.AsyncClient(timeout=request_timeout) as client:
        response = await client.post(
            spec.url,
            json=spec.payload,
            headers=spec.headers,
        )
        response.raise_for_status()


def _common_metadata(
    *,
    frontend: FrontendName,
    version: str,
    deploy_channel: str | None,
) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "frontend": frontend,
        "app_version": version,
        "platform": sys.platform,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
    }
    if deploy_channel:
        metadata["deploy_channel"] = deploy_channel
    return metadata


class TelemetryClient:
    """Provider-agnostic, non-blocking, fail-silent telemetry client."""

    def __init__(  # noqa: PLR0913 - keyword-only configuration and DI hooks
        self,
        *,
        frontend: FrontendName,
        mode: DispatchMode = "background",
        config: TelemetryConfig | None = None,
        app_version_str: str | None = None,
        sync_sender: SyncSender | None = None,
        async_sender: AsyncSender | None = None,
        async_scheduler: AsyncScheduler | None = None,
        environ: Mapping[str, str] | None = None,
        queue_maxsize: int = DEFAULT_QUEUE_MAXSIZE,
    ) -> None:
        """Initialize a telemetry client for ``frontend`` and ``mode``."""
        self.frontend: FrontendName = frontend
        self.mode: DispatchMode = mode
        self._config = load_telemetry_config() if config is None else config
        self._version = app_version() if app_version_str is None else app_version_str
        self._sync_sender = sync_sender
        self._async_sender = async_sender
        self._async_scheduler = async_scheduler
        self._environ = environ
        self._distinct_id: str | None = None
        self._id_lock = threading.Lock()
        self._queue: queue.Queue[list[HttpRequestSpec] | None] = queue.Queue(
            maxsize=queue_maxsize
        )
        self._worker_thread: threading.Thread | None = None
        self._worker_lock = threading.Lock()
        self._closed = False
        self._background_tasks: set[asyncio.Task[None]] = set()

    @property
    def enabled(self) -> bool:
        """Return whether telemetry is configured and not opted out."""
        return self._config.enabled and not is_opted_out(self._environ)

    def status_label(self, *, compact: bool = False) -> str:
        """Return a concise, side-effect-free telemetry status string for UI display."""
        if not self._config.enabled:
            return "Telemetry: unconfigured" if compact else "Telemetry: not configured"
        if is_opted_out(self._environ):
            return "Telemetry: opted out" if compact else "Telemetry: off (opted out)"
        if compact:
            return "Telemetry: on"
        providers = ", ".join(self._config.provider_names)
        return f"Telemetry: on ({providers})"

    def set_async_scheduler(self, scheduler: AsyncScheduler | None) -> None:
        """Attach or replace the async task scheduler (e.g. ``page.run_task``)."""
        self._async_scheduler = scheduler

    def _get_distinct_id(self) -> str:
        with self._id_lock:
            if self._distinct_id is None:
                self._distinct_id = resolve_distinct_id()
            return self._distinct_id

    def build_requests(
        self,
        event: str,
        properties: Mapping[str, Any] | None = None,
    ) -> list[HttpRequestSpec]:
        """Build provider request specs for ``event`` without sending."""
        if not self.enabled:
            return []

        merged = _common_metadata(
            frontend=self.frontend,
            version=self._version,
            deploy_channel=self._config.deploy_channel,
        )
        if properties:
            for key, value in properties.items():
                if value is not None:
                    merged[key] = value

        distinct_id = self._get_distinct_id()
        user_agent = (
            None
            if _is_emscripten()
            else f"{_APP_NAME}/{self._version} ({sys.platform})"
        )
        requests: list[HttpRequestSpec] = []
        if self._config.openpanel is not None:
            requests.append(
                build_openpanel_request(
                    self._config.openpanel,
                    event=event,
                    distinct_id=distinct_id,
                    properties=merged,
                    user_agent=user_agent,
                )
            )
        if self._config.posthog is not None:
            requests.append(
                build_posthog_request(
                    self._config.posthog,
                    event=event,
                    distinct_id=distinct_id,
                    properties=merged,
                )
            )
        return requests

    def _send_one_sync(
        self,
        spec: HttpRequestSpec,
        timeout: float,
        *,
        client: httpx.Client | None = None,
    ) -> None:
        try:
            if self._sync_sender is not None:
                self._sync_sender(spec, timeout)
            else:
                _default_sync_send(spec, timeout, client=client)
        except Exception:  # noqa: BLE001 - telemetry must never interrupt app UX
            logger.debug(
                "Telemetry delivery failed for %s (%s)",
                spec.provider,
                spec.url,
                exc_info=True,
            )

    def _send_batch_bounded_sync(
        self,
        specs: list[HttpRequestSpec],
        *,
        request_timeout: float = CLI_REQUEST_TIMEOUT_SECONDS,
        total_budget: float = CLI_TOTAL_BUDGET_SECONDS,
    ) -> None:
        if not specs:
            return
        if len(specs) == 1:
            self._send_one_sync(specs[0], request_timeout)
            return

        deadline = time.monotonic() + total_budget
        threads: list[threading.Thread] = []
        for spec in specs:
            thread = threading.Thread(
                target=self._send_one_sync,
                args=(spec, request_timeout),
                daemon=True,
                name=f"wordle-guru-telemetry-{spec.provider}",
            )
            thread.start()
            threads.append(thread)

        for thread in threads:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            thread.join(timeout=remaining)

    def _ensure_worker_started(self) -> None:
        with self._worker_lock:
            if self._closed:
                return
            if self._worker_thread is not None and self._worker_thread.is_alive():
                return
            thread = threading.Thread(
                target=self._worker_loop,
                daemon=True,
                name="wordle-guru-telemetry-worker",
            )
            thread.start()
            self._worker_thread = thread

    def _worker_loop(self) -> None:
        client: httpx.Client | None = None
        if self._sync_sender is None:
            client = httpx.Client(timeout=BACKGROUND_REQUEST_TIMEOUT_SECONDS)
        try:
            while True:
                batch = self._queue.get()
                try:
                    if batch is None:
                        return
                    for spec in batch:
                        self._send_one_sync(
                            spec,
                            BACKGROUND_REQUEST_TIMEOUT_SECONDS,
                            client=client,
                        )
                finally:
                    self._queue.task_done()
        finally:
            if client is not None:
                client.close()

    async def _send_batch_async(self, specs: list[HttpRequestSpec]) -> None:
        sender = self._async_sender or _default_async_send
        for spec in specs:
            try:
                await sender(spec, BACKGROUND_REQUEST_TIMEOUT_SECONDS)
            except Exception:  # noqa: BLE001 - telemetry must never interrupt app UX
                logger.debug(
                    "Async telemetry delivery failed for %s (%s)",
                    spec.provider,
                    spec.url,
                    exc_info=True,
                )

    async def track_async(
        self,
        event: str,
        properties: Mapping[str, Any] | None = None,
    ) -> None:
        """Asynchronously send a single telemetry event without raising."""
        specs = self.build_requests(event, properties)
        if not specs:
            return
        await self._send_batch_async(specs)

    def track(
        self,
        event: str,
        properties: Mapping[str, Any] | None = None,
    ) -> None:
        """Emit a metadata-only telemetry event according to ``self.mode``."""
        if self._closed:
            return
        specs = self.build_requests(event, properties)
        if not specs:
            return

        if self.mode == "sync":
            self._send_batch_bounded_sync(specs)
            return

        if self.mode == "async":
            self._schedule_async_batch(specs)
            return

        self._ensure_worker_started()
        try:
            self._queue.put_nowait(specs)
        except queue.Full:
            logger.debug("Telemetry queue full; dropping event %s", event)

    def _schedule_async_batch(self, specs: list[HttpRequestSpec]) -> None:
        async def _runner() -> None:
            await self._send_batch_async(specs)

        if self._async_scheduler is not None:
            try:
                self._async_scheduler(_runner)
            except Exception:  # noqa: BLE001 - scheduler errors never disrupt UI
                logger.debug("Telemetry async scheduler failed", exc_info=True)
            return

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            logger.debug("No running event loop for async telemetry batch; skipping")
            return
        task = loop.create_task(_runner())
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

    def flush(self, timeout: float = DEFAULT_FLUSH_TIMEOUT_SECONDS) -> None:
        """Wait up to ``timeout`` seconds for queued native background events."""
        if self.mode != "background":
            return
        deadline = time.monotonic() + max(0.0, timeout)
        while self._queue.unfinished_tasks > 0:
            if time.monotonic() >= deadline:
                break
            time.sleep(0.01)

    def close(self, timeout: float = DEFAULT_FLUSH_TIMEOUT_SECONDS) -> None:
        """Flush pending background events and stop the worker thread."""
        if self._closed:
            return
        self._closed = True
        if self.mode != "background":
            return
        worker = self._worker_thread
        if worker is None or not worker.is_alive():
            return
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            self.flush(timeout=timeout)
            return
        worker.join(timeout=max(0.0, timeout))
