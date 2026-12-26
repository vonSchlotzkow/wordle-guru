"""Presentation-independent Assist-mode session state."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from wordle_guru import config, services
from wordle_guru.calculation import WordleMatcher
from wordle_guru.model import LetterState, Word

DEFAULT_SUGGESTION_LIMIT = 50

HINT_CYCLE: dict[LetterState, LetterState] = {
    LetterState.ABSENT: LetterState.PRESENT,
    LetterState.PRESENT: LetterState.CORRECT,
    LetterState.CORRECT: LetterState.ABSENT,
}


@dataclass(slots=True)
class GuessEntry:
    """A submitted guess paired with per-letter hint states."""

    guess: str
    hints: list[LetterState]

    @property
    def hint_str(self) -> str:
        """Return the compact hint string using ``.``, ``o``, and ``x``."""
        return "".join(self.hints)

    def to_matcher(self) -> WordleMatcher:
        """Create a ``WordleMatcher`` from this guess and its current hints."""
        return WordleMatcher(guess=self.guess, hint=self.hint_str)


@dataclass(slots=True)
class AssistSession:
    """UI-agnostic state container for Assist-mode Wordle solving."""

    lang: str = config.lang
    wordlength: int = config.wordlength
    asciionly: bool = config.asciionly
    limit: int | None = DEFAULT_SUGGESTION_LIMIT
    entries: list[GuessEntry] = field(default_factory=list)
    wordlist: list[Word] = field(default_factory=list)
    remaining_count: int = 0
    suggestions: list[services.Suggestion] = field(default_factory=list)

    def set_wordlist(self, wordlist: Sequence[Word]) -> None:
        """Replace the loaded dictionary and recompute suggestions."""
        self.wordlist = list(wordlist)
        self.recompute()

    def set_settings(
        self,
        *,
        lang: str | None = None,
        wordlength: int | None = None,
        asciionly: bool | None = None,
    ) -> bool:
        """Update session settings and return whether the dictionary must reload.

        Changing ``wordlength`` clears existing guesses so active constraints
        always match the new length.
        """
        changed = False
        if lang is not None and lang != self.lang:
            self.lang = lang
            changed = True
        if wordlength is not None and wordlength != self.wordlength:
            if wordlength < 1:
                msg = f"Word length must be at least 1, got {wordlength}."
                raise ValueError(msg)
            self.wordlength = wordlength
            self.entries.clear()
            changed = True
        if asciionly is not None and asciionly != self.asciionly:
            self.asciionly = asciionly
            changed = True

        if changed:
            self.wordlist = []
            self.remaining_count = 0
            self.suggestions = []
        return changed

    def add_guess(self, raw_guess: str) -> GuessEntry:
        """Validate, normalize, and append a guess with all-absent hints."""
        guess = raw_guess.strip().lower()
        if len(guess) != self.wordlength:
            msg = (
                f"Guess '{guess}' has length {len(guess)}; expected {self.wordlength}."
            )
            raise ValueError(msg)

        entry = GuessEntry(
            guess=guess,
            hints=[LetterState.ABSENT] * self.wordlength,
        )
        self.entries.append(entry)
        self.recompute()
        return entry

    def cycle_tile(self, row_index: int, col_index: int) -> LetterState:
        """Cycle a tile's state ``.`` -> ``o`` -> ``x`` -> ``.`` and recompute."""
        entry = self.entries[row_index]
        new_state = HINT_CYCLE[entry.hints[col_index]]
        entry.hints[col_index] = new_state
        self.recompute()
        return new_state

    def remove_guess(self, row_index: int) -> GuessEntry:
        """Remove the guess at ``row_index`` and recompute suggestions."""
        removed = self.entries.pop(row_index)
        self.recompute()
        return removed

    def undo(self) -> GuessEntry | None:
        """Remove the most recent guess, if any, and recompute suggestions."""
        if not self.entries:
            return None
        removed = self.entries.pop()
        self.recompute()
        return removed

    def reset(self) -> None:
        """Clear all guesses while keeping active settings and dictionary."""
        self.entries.clear()
        self.recompute()

    def recompute(self) -> tuple[int, list[services.Suggestion]]:
        """Recompute remaining candidate count and ranked suggestions."""
        matchers = [entry.to_matcher() for entry in self.entries]
        count, suggestions = services.rank_suggestions(
            self.wordlist,
            matchers,
            limit=self.limit,
        )
        self.remaining_count = count
        self.suggestions = suggestions
        return count, suggestions
