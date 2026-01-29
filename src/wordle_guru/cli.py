"""Command Line Interface UI (cli)."""

import logging
import sys
from typing import Annotated

from . import config, services
from .calculation import WordleMatcher

logger = logging.getLogger(__name__)

try:
    import cyclopts
except ImportError:
    logger.exception(
        "To use the commandline application of %s, "
        "install with the optional dependency group 'cli', "
        "e.g. 'pip install %s[cli]'.",
        __package__,
        __package__,
    )
    sys.exit(1)


app = cyclopts.App()
tbd = cyclopts.Group("not implemented yet")


@app.command()
def word_list(
    lang: str = config.lang,
    wordlength: int = config.wordlength,
    *,
    asciionly: bool = config.asciionly,
) -> list[tuple[str, int]]:
    """List words and their frequency in the corpus."""
    return services.processed_dictionary(
        lang=lang, allowed_length=wordlength, asciionly=asciionly
    )


@app.command()
def suggest(
    guess_hint: list[
        Annotated[WordleMatcher, cyclopts.Parameter(n_tokens=2, accepts_keys=False)]
    ],
    lang: str = config.lang,
    top_x: int | None = None,
    *,
    asciionly: bool = config.asciionly,
) -> list[tuple[str, int]]:
    """Suggest most likely words which fit guess and hint."""
    wordlength = len(guess_hint[0].guess)
    app.console.log(config, [(matcher.guess, matcher.hint) for matcher in guess_hint])

    processed_dict = services.processed_dictionary(
        lang=lang, allowed_length=wordlength, asciionly=asciionly
    )

    wordlist = [
        w.word for w in processed_dict if all(matcher(w.word) for matcher in guess_hint)
    ]

    return sorted(wordlist[:top_x])


@app.command()
def is_in_wordlist(
    word: str,
    lang: str = config.lang,
    wordlength: int = config.wordlength,
    *,
    asciionly: bool = config.asciionly,
) -> bool:
    if len(word) != wordlength:
        logger.warning(
            "Wrong wordlength: length of '%s' is %i, not %i.",
            word,
            len(word),
            wordlength,
        )
    wordlist = [
        w.word
        for w in services.processed_dictionary(
            lang=lang, allowed_length=wordlength, asciionly=asciionly
        )
    ]
    if word in wordlist:
        app.console.print(f"'{word}' is contained in the wordlist.")
        return True
    app.console.print(f"'{word}' is NOT contained in the wordlist.")
    return False


@app.command()
def letter_frequency(
    lang: str = config.lang,
    wordlength: int = config.wordlength,
    *,
    asciionly: bool = config.asciionly,
) -> dict[str, float]:
    """List relative frequency of characters in the selected language.

    freqeuency relative to:
    - entire assumed corpus
    - occurence of n-letter words in corpus
    - in n-letter words, independent of frequency of words
    - in n-letter words, excluding given characters
    """
    wordlist = services.processed_dictionary(
        lang=lang, allowed_length=wordlength, asciionly=asciionly
    )

    counter = services.calculate_frequencies(wordlist=wordlist)

    return services.letter_occurance_probability(counter)


def cli() -> int:
    """Entrypoint for commandline application."""
    logging.getLogger("markdown_it").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.basicConfig(level=config.loglevel)
    return app()
