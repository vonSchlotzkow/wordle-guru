"""Individual, independent units of calculation."""

import re
from collections.abc import Callable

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
        self.wordlength = len(guess)
        self.correct_characters_set = {
            c
            for c, h in zip(self.guess, self.hint, strict=False)
            if h == LetterState.CORRECT
        }
        self.present_characters_set = {
            c
            for c, h in zip(self.guess, self.hint, strict=False)
            if h == LetterState.PRESENT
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

        self.submatchers = [
            self._create_callable_for_correct_characters(),
            self._create_callable_for_absent_characters(),
            self._create_callable_for_present_characters(),
        ]

    def __call__(self, word: str) -> bool:
        """Match 'word' against criteria derived from guess and hint."""
        return all(matcher(word) for matcher in self.submatchers)

    def _create_callable_for_correct_characters(self) -> Callable:
        inner_regex = "".join(
            [
                (c if h == "x" else ".")
                for c, h in zip(self.guess, self.hint, strict=False)
            ]
        )
        rex = re.compile(f"^{inner_regex}$")
        return lambda word: rex.fullmatch(word)

    def _create_callable_for_present_characters(self) -> Callable:
        # overly simple: just make sure the present characters are all present,
        # don't care about position
        def present_characters_are_present(word: str) -> bool:
            return self.present_characters_set.issubset(word)

        # for each location of a 'present' character, the character must not
        # show up at that location. Note: only applies for 'present' characters,
        # not for 'correct'
        present_not_in_loc = "".join(
            [
                (
                    f"[^{g}]"
                    if (g in self.present_characters_set and h == LetterState.PRESENT)
                    else "."
                )
                for g, h in zip(self.guess, self.hint, strict=False)
            ]
        )
        present_not_in_loc_rex = re.compile(present_not_in_loc)

        def but_not_in_locations_of_guess(word: str) -> bool:
            return bool(present_not_in_loc_rex.fullmatch(word))

        return lambda word: bool(
            present_characters_are_present(word) and but_not_in_locations_of_guess(word)
        )

    def _create_callable_for_absent_characters(self) -> Callable:
        if self.absent_characters_set:
            absent_characters = "".join(self.absent_characters_set)
            inner_regex = f"[^{absent_characters}]"
        else:
            inner_regex = "."
        rex = re.compile(f"^{inner_regex}*$")
        return lambda word: rex.fullmatch(word)
