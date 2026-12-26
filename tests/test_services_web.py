import asyncio
import importlib
import sys
from pathlib import Path

import pytest

from wordle_guru import services
from wordle_guru.model import Word


def test_import_creates_no_local_cache_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    importlib.reload(services)
    assert not (tmp_path / ".local-cache").exists()


def test_native_cache_dir_uses_platformdirs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr("platformdirs.user_cache_dir", lambda app: str(tmp_path / app))
    cache_dir = services.get_cache_dir("http")
    assert cache_dir == tmp_path / "wordle-guru" / "http"
    assert ".local-cache" not in str(cache_dir)


def test_emscripten_uses_in_memory_cache_and_async_fetch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    async def fake_fetch(url: str) -> str:
        calls.append(url)
        return "pixel 10\neitel 9\nabc 5\n"

    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setattr(services, "_fetch_text_async", fake_fetch)
    monkeypatch.setattr(services, "_mem_http_cache", {})
    monkeypatch.setattr(services, "_mem_calc_cache", {})

    async def run() -> None:
        first = await services.processed_dictionary_async(
            "de", allowed_length=5, asciionly=True
        )
        second = await services.processed_dictionary_async(
            "de", allowed_length=5, asciionly=True
        )
        assert first == [Word("pixel", 10), Word("eitel", 9)]
        assert second == first
        assert len(calls) == 1

    asyncio.run(run())


def test_async_fetch_error_is_not_cached(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    async def failing_fetch(_url: str) -> str:
        nonlocal calls
        calls += 1
        msg = "boom"
        raise RuntimeError(msg)

    monkeypatch.setattr(sys, "platform", "emscripten")
    monkeypatch.setattr(services, "_fetch_text_async", failing_fetch)
    monkeypatch.setattr(services, "_mem_http_cache", {})
    monkeypatch.setattr(services, "_mem_calc_cache", {})

    async def run() -> None:
        with pytest.raises(RuntimeError, match="boom"):
            await services.processed_dictionary_async(
                "en", allowed_length=5, asciionly=True
            )
        with pytest.raises(RuntimeError, match="boom"):
            await services.processed_dictionary_async(
                "en", allowed_length=5, asciionly=True
            )

    asyncio.run(run())
    expected_calls = 2
    assert calls == expected_calls
