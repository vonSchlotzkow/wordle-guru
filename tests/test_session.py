import pytest

from wordle_guru import services
from wordle_guru.calculation import WordleMatcher
from wordle_guru.model import LetterState, Word
from wordle_guru.session import DEFAULT_SUGGESTION_LIMIT, AssistSession

SAMPLE_WORDS = [
    Word("pixel", 10),
    Word("eitel", 9),
    Word("regen", 8),
    Word("stern", 7),
    Word("crane", 6),
]


def test_rank_suggestions_unfiltered_and_limit() -> None:
    limit = 2
    count, suggestions = services.rank_suggestions(SAMPLE_WORDS, limit=limit)
    assert count == len(SAMPLE_WORDS)
    assert len(suggestions) == limit
    assert [s.rank for s in suggestions] == [1, 2]
    assert suggestions[0].coverage >= suggestions[1].coverage


def test_rank_suggestions_filtered() -> None:
    count, suggestions = services.rank_suggestions(
        SAMPLE_WORDS,
        [WordleMatcher("regen", "...x.")],
    )
    assert count == 1
    assert [s.word for s in suggestions] == ["pixel"]
    assert suggestions[0].rank == 1


def test_rank_suggestions_empty_match() -> None:
    count, suggestions = services.rank_suggestions(
        SAMPLE_WORDS,
        [WordleMatcher("regen", "xxxxx"), WordleMatcher("pixel", "xxxxx")],
    )
    assert count == 0
    assert suggestions == []


def test_calculate_frequencies_empty_and_strings() -> None:
    expected_b_count = 2
    assert services.calculate_frequencies([]) == {}
    assert services.calculate_frequencies(["ab", "bc"])["b"] == expected_b_count


def test_session_defaults_and_wordlist() -> None:
    default_length = 5
    session = AssistSession()
    assert session.lang == "de"
    assert session.wordlength == default_length
    assert session.asciionly is True
    assert session.limit == DEFAULT_SUGGESTION_LIMIT

    session.set_wordlist(SAMPLE_WORDS)
    assert session.remaining_count == len(SAMPLE_WORDS)
    assert len(session.suggestions) == len(SAMPLE_WORDS)


def test_session_add_guess_normalizes_and_validates() -> None:
    session = AssistSession()
    session.set_wordlist(SAMPLE_WORDS)

    entry = session.add_guess("  ReGeN ")
    assert entry.guess == "regen"
    assert entry.hint_str == "....."

    with pytest.raises(ValueError, match="expected 5"):
        session.add_guess("abc")
    with pytest.raises(ValueError, match="expected 5"):
        session.add_guess("")
    assert len(session.entries) == 1


def test_session_cycle_tile_updates_without_reloading() -> None:
    session = AssistSession()
    session.set_wordlist(SAMPLE_WORDS)
    session.add_guess("regen")

    # Initially all absent: 'r','e','g','n' excluded -> only 'pixel' matches
    assert session.remaining_count == 0 or all(
        s.word != "eitel" for s in session.suggestions
    )

    state1 = session.cycle_tile(0, 3)  # e: . -> o
    assert state1 is LetterState.PRESENT
    state2 = session.cycle_tile(0, 3)  # e: o -> x
    assert state2 is LetterState.CORRECT
    assert session.entries[0].hint_str == "...x."
    assert [s.word for s in session.suggestions] == ["pixel"]

    # Cycle back to absent: x -> .
    assert session.cycle_tile(0, 3) is LetterState.ABSENT
    assert session.entries[0].hint_str == "....."


def test_session_settings_change_behavior() -> None:
    session = AssistSession()
    session.set_wordlist(SAMPLE_WORDS)
    session.add_guess("regen")

    assert session.set_settings(lang="de", wordlength=5, asciionly=True) is False
    assert len(session.entries) == 1

    assert session.set_settings(lang="en") is True
    assert len(session.entries) == 1
    assert session.wordlist == []

    session.set_wordlist(SAMPLE_WORDS)
    assert session.set_settings(asciionly=False) is True
    assert len(session.entries) == 1

    assert session.set_settings(wordlength=6) is True
    assert session.entries == []
    assert session.remaining_count == 0

    with pytest.raises(ValueError, match="at least 1"):
        session.set_settings(wordlength=0)


def test_session_remove_undo_and_reset() -> None:
    session = AssistSession()
    session.set_wordlist(SAMPLE_WORDS)

    expected_entries = 2
    expected_length = 5
    assert session.undo() is None
    session.add_guess("regen")
    session.add_guess("stern")
    assert len(session.entries) == expected_entries

    removed = session.undo()
    assert removed is not None
    assert removed.guess == "stern"
    assert len(session.entries) == 1

    session.add_guess("crane")
    removed_first = session.remove_guess(0)
    assert removed_first.guess == "regen"
    assert [e.guess for e in session.entries] == ["crane"]

    session.set_settings(lang="en")
    session.set_wordlist(SAMPLE_WORDS)
    session.reset()
    assert session.entries == []
    assert session.lang == "en"
    assert session.wordlength == expected_length
    assert session.remaining_count == len(SAMPLE_WORDS)
