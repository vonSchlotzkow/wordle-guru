"""Datamodel of the application."""

from dataclasses import dataclass
from enum import StrEnum


class LetterState(StrEnum):
    """State of a letter in a guess."""

    ABSENT = "."
    PRESENT = "o"
    CORRECT = "x"


@dataclass()
class Word:
    """Entry of wordlist."""

    word: str
    count: int
