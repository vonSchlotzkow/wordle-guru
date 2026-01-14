"""Datamodel of the application."""

from dataclasses import dataclass


@dataclass()
class Word:
    """Entry of wordlist."""

    word: str
    count: int
