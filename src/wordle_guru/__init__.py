"""wordle-guru."""

import logging
from dataclasses import dataclass


@dataclass
class Config:
    """Class to hold app-wide configuration options.

    E.g. to serve as default values for commanline options.
    """

    lang: str = "de"
    wordlength: int = 5
    asciionly: bool = True
    loglevel: int = logging.INFO


config = Config()
