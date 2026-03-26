"""Command Line Interface UI (cli)."""

import logging
import sys
from typing import Annotated

from rich.panel import Panel
from rich.table import Table
from rich.text import Text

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
    guess_hint: Annotated[
        list[
            Annotated[WordleMatcher, cyclopts.Parameter(n_tokens=2, accepts_keys=False)]
        ],
        cyclopts.Parameter(alias="gh"),
    ]
    | None = None,
    lang: str = config.lang,
    wordlength: int = config.wordlength,
    top_x: int | None = None,
    *,
    asciionly: bool = config.asciionly,
) -> None:
    """Suggest most likely words which fit guess and hint."""
    if guess_hint is None:
        guess_hint = []
    if guess_hint:
        wordlength = len(guess_hint[0].guess)
    app.console.log(config, [(matcher.guess, matcher.hint) for matcher in guess_hint])
    s = {
        "x": "bold green reverse",
        "o": "yellow reverse",
        ".": "gray bold",
    }
    for gh in guess_hint:
        app.console.print(
            Panel(
                Text.assemble(
                    *[(g, s[h]) for g, h in zip(gh.guess, gh.hint, strict=False)]
                )
            )
        )

    processed_dict = services.processed_dictionary(
        lang=lang, allowed_length=wordlength, asciionly=asciionly
    )

    wordlist = [
        w for w in processed_dict if all(matcher(w.word) for matcher in guess_hint)
    ]

    app.console.log(f"{len(wordlist)=}")

    counter = services.calculate_frequencies(wordlist=wordlist)
    letter_probability = services.letter_occurance_probability(counter)

    weighted_wordlist = sorted(
        [
            (services.letter_space_coverage(letter_probability, word.word), word.word)
            for word in wordlist
        ],
        reverse=True,
    )

    table = Table(title="")

    table.add_column("#", justify="right", no_wrap=True)
    table.add_column("Coverage", justify="left", no_wrap=True)
    table.add_column("Suggestion", style="magenta")

    for i, (cov, word) in enumerate(weighted_wordlist[:top_x]):
        table.add_row(str(i), f"{cov:0.3}", word)

    app.console.print(table)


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
