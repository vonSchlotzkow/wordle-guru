"""Individual, independent units of calculation."""

import re

from wordle_guru import model
from wordle_guru.model import LetterState


def calculate_hint(word: str, solution: str) -> str:
    """Create 'hints' by comparing solution and guess."""
    solution_letters = list(solution)
    hint = []
    for w, s in zip(word, solution, strict=False):
        if w == s:
            hint.append(model.LetterState.CORRECT)
            solution_letters.remove(w)
        else:
            hint.append(model.LetterState.ABSENT)

    for i, (w, s) in enumerate(zip(word, solution, strict=False)):
        if w != s and w in solution_letters:
            hint[i] = model.LetterState.PRESENT
            solution_letters.remove(w)

    return "".join(hint)


class WordleMatcher:
    """Match a word against information from guess and hint."""

    def __init__(self, guess: str, hint: str) -> None:
        """Initialize matcher from a guess and its hint."""
        if len(guess) != len(hint):
            msg = f"Length of {guess} not the same as of {hint}."
            raise ValueError(msg)
        self.guess = guess
        self.hint = hint
        self.correct_characters_set = {
            c
            for c, h in zip(self.guess, self.hint, strict=False)
            if h == LetterState.CORRECT
        }
        self.correct_or_present_characters_set = {
            c
            for c, h in zip(self.guess, self.hint, strict=False)
            if h in [LetterState.CORRECT, LetterState.PRESENT]
        }
        self.absent_characters_set = {
            c
            for c, h in zip(self.guess, self.hint, strict=False)
            if (h == "." and c not in self.correct_or_present_characters_set)
        }

        self.regexes = [
            self._create_regex_for_correct_characters(),
            self._create_regex_for_absent_characters(),
            self._create_regex_for_present_characters(),
        ]

    def __call__(self, word: str) -> bool:
        """Match 'word' against criteria derived from guess and hint."""
        return all(r.fullmatch(word) for r in self.regexes)

    def _create_regex_for_correct_characters(self) -> re.Pattern:
        inner_regex = "".join(
            [
                (c if h == "x" else ".")
                for c, h in zip(self.guess, self.hint, strict=False)
            ]
        )
        return re.compile(f"^{inner_regex}$")

    def _create_regex_for_present_characters(self) -> re.Pattern:
        # TODO: this is just a dummy
        return re.compile(".*")

    def _create_regex_for_absent_characters(self) -> re.Pattern:
        if self.absent_characters_set:
            absent_characters = "".join(self.absent_characters_set)
            inner_regex = f"[^{absent_characters}]"
        else:
            inner_regex = "."
        return re.compile(f"^{inner_regex}*$")
