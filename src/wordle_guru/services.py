"""Services orchestrate functionalities in presentation-independent form."""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from io import StringIO
from logging import getLogger

from diskcache import Cache
from httpx import Client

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


http_cache = Cache(".local-cache/http")
calc_cache = Cache(".local-cache/calc")


@http_cache.memoize()
def get_raw_dictionary(lang: str) -> str:
    return Client().get(DICTIONARY[lang]).raise_for_status().text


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


@calc_cache.memoize(typed=True)
def processed_dictionary(
    lang: str, allowed_length: int, *, asciionly: bool
) -> list[Word]:
    return list(
        process_raw_dictionary(
            get_raw_dictionary(lang=lang),
            allowed_length=allowed_length,
            asciionly=asciionly,
        )
    )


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
