"""Services orchestrate functionalities in presentation-independent form."""

import importlib
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from io import StringIO
from logging import getLogger
from pathlib import Path
from typing import Any

from httpx import AsyncClient, Client

from wordle_guru.calculation import WordleMatcher
from wordle_guru.model import Word

logger = getLogger(__name__)

# more wordlists:
# https://codeberg.org/davidak/wortliste/src/branch/master/wortliste.txt
# https://github.com/davidak/wortliste
# https://gist.github.com/MarvinJWendt/2f4f4154b8ae218600eb091a5706b5f4
#
# https://text.wortschatz-leipzig.de/#open


dict_base_url = "https://raw.githubusercontent.com/wolfgarbe/SymSpell/refs/heads/master/SymSpell.FrequencyDictionary/"
DICTIONARY = {
    "de": f"{dict_base_url}de-100k.txt",
    "en": f"{dict_base_url}en-80k.txt",
    "es": f"{dict_base_url}es-100l.txt",
    "fr": f"{dict_base_url}fr-100k.txt",
    "he": f"{dict_base_url}he-100k.txt",
    "it": f"{dict_base_url}it-100k.txt",
    "ru": f"{dict_base_url}ru-100k.txt",
    "zh": f"{dict_base_url}zh-50k.txt",
}

_APP_NAME = "wordle-guru"
_MISSING = object()
_native_caches: dict[str, Any] = {}
_mem_http_cache: dict[str, str] = {}
_mem_calc_cache: dict[tuple[str, int, bool], list[Word]] = {}


def _is_emscripten() -> bool:
    return sys.platform == "emscripten"


def get_cache_dir(namespace: str) -> Path:
    """Return the OS-appropriate user cache directory for ``namespace``."""
    from platformdirs import user_cache_dir  # noqa: PLC0415 - lazy non-WASM import

    return Path(user_cache_dir(_APP_NAME)) / namespace


def _get_native_cache(namespace: str) -> Any:  # noqa: ANN401 - diskcache.Cache is lazy
    cache = _native_caches.get(namespace)
    if cache is None:
        from diskcache import Cache  # noqa: PLC0415 - lazy non-WASM import

        cache_dir = get_cache_dir(namespace)
        cache = Cache(str(cache_dir))
        _native_caches[namespace] = cache
    return cache


def _cache_get(namespace: str, key: Any) -> tuple[bool, Any]:  # noqa: ANN401
    if _is_emscripten():
        store: dict[Any, Any] = (
            _mem_http_cache if namespace == "http" else _mem_calc_cache
        )
        if key in store:
            return True, store[key]
        return False, None

    value = _get_native_cache(namespace).get(key, default=_MISSING)
    if value is _MISSING:
        return False, None
    return True, value


def _cache_set(namespace: str, key: Any, value: Any) -> None:  # noqa: ANN401
    if _is_emscripten():
        store: dict[Any, Any] = (
            _mem_http_cache if namespace == "http" else _mem_calc_cache
        )
        store[key] = value
        return

    _get_native_cache(namespace).set(key, value)


async def _fetch_text_async(url: str) -> str:
    if _is_emscripten():
        try:
            pyodide_http = importlib.import_module("pyodide.http")
        except ImportError:
            pass
        else:
            response = await pyodide_http.pyfetch(url)
            if not response.ok:
                msg = f"Failed to fetch dictionary ({response.status}): {url}"
                raise RuntimeError(msg)
            return await response.string()

    async with AsyncClient(follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.text


def get_raw_dictionary(lang: str) -> str:
    """Fetch and cache the raw SymSpell dictionary text for ``lang``."""
    hit, cached = _cache_get("http", lang)
    if hit:
        return cached
    text = Client(follow_redirects=True).get(DICTIONARY[lang]).raise_for_status().text
    _cache_set("http", lang, text)
    return text


async def get_raw_dictionary_async(lang: str) -> str:
    """Asynchronously fetch and cache the raw dictionary text for ``lang``."""
    hit, cached = _cache_get("http", lang)
    if hit:
        return cached
    text = await _fetch_text_async(DICTIONARY[lang])
    _cache_set("http", lang, text)
    return text


def parse_dictionary(rawdict: str) -> Iterable[Word]:
    buf = StringIO(rawdict)
    return (
        Word(word=t[0], count=int(t[1]))
        for t in (line.strip().split(" ") for line in buf.readlines())
    )


def filter_length(wordlist: Iterable[Word], allowed_length: int) -> Iterable[Word]:
    if allowed_length:
        return (w for w in wordlist if len(w.word) == allowed_length)
    return wordlist


def filter_nonascii(wordlist: Iterable[Word]) -> Iterable[Word]:
    return (w for w in wordlist if w.word.isascii() and w.word.isalpha())


def process_raw_dictionary(
    rawdict: str, allowed_length: int, *, asciionly: bool
) -> Iterable[Word]:
    wordlist = parse_dictionary(rawdict=rawdict)
    filtered_wordlist = filter_length(wordlist=wordlist, allowed_length=allowed_length)
    if asciionly:
        return filter_nonascii(wordlist=filtered_wordlist)
    return filtered_wordlist


def processed_dictionary(
    lang: str, allowed_length: int, *, asciionly: bool
) -> list[Word]:
    """Return cached processed words matching the given filter criteria."""
    key = (lang, allowed_length, asciionly)
    hit, cached = _cache_get("calc", key)
    if hit:
        return cached
    words = list(
        process_raw_dictionary(
            get_raw_dictionary(lang=lang),
            allowed_length=allowed_length,
            asciionly=asciionly,
        )
    )
    _cache_set("calc", key, words)
    return words


async def processed_dictionary_async(
    lang: str, allowed_length: int, *, asciionly: bool
) -> list[Word]:
    """Asynchronously return cached processed words matching filter criteria."""
    key = (lang, allowed_length, asciionly)
    hit, cached = _cache_get("calc", key)
    if hit:
        return cached
    raw = await get_raw_dictionary_async(lang=lang)
    words = list(
        process_raw_dictionary(
            raw,
            allowed_length=allowed_length,
            asciionly=asciionly,
        )
    )
    _cache_set("calc", key, words)
    return words


@dataclass(frozen=True, slots=True)
class Suggestion:
    """Ranked word suggestion with its letter-space coverage."""

    rank: int
    coverage: float
    word: str


def calculate_frequencies(wordlist: Sequence[Word] | Sequence[str]) -> Counter[str]:
    """Count letter occurrences across all words in ``wordlist``."""
    counter: Counter[str] = Counter()
    for entry in wordlist:
        counter.update(entry if isinstance(entry, str) else entry.word)
    return counter


def letter_occurance_probability(c: Counter[str]) -> dict[str, float]:
    total = c.total()
    return {letter[0]: float(letter[1] / total) for letter in c.most_common()}


def letter_space_coverage(letter_probabilitiy: dict[str, float], word: str) -> float:
    return sum([letter_probabilitiy[c] for c in set(word)], 0.0)


def rank_suggestions(
    wordlist: Sequence[Word],
    matchers: Sequence[WordleMatcher] = (),
    *,
    limit: int | None = None,
) -> tuple[int, list[Suggestion]]:
    """Filter ``wordlist`` by ``matchers`` and rank by letter-space coverage.

    Returns ``(total_matching_count, ranked_suggestions)``.
    """
    matching = [w for w in wordlist if all(matcher(w.word) for matcher in matchers)]
    if not matching:
        return 0, []

    counter = calculate_frequencies(wordlist=matching)
    letter_probability = letter_occurance_probability(counter)
    weighted = sorted(
        (
            (letter_space_coverage(letter_probability, word.word), word.word)
            for word in matching
        ),
        key=lambda item: (-item[0], item[1]),
    )
    sliced = weighted if limit is None else weighted[: max(0, limit)]
    suggestions = [
        Suggestion(rank=rank, coverage=cov, word=word)
        for rank, (cov, word) in enumerate(sliced, start=1)
    ]
    return len(matching), suggestions
