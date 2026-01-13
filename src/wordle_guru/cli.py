"""Command Line Interface UI (cli)."""

import logging
import sys

from . import services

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
def letter_frequency(lang: str, wordlength: int = 5, *, asciionly: bool = False) -> int:
    """List relative frequency of characters in the selected language.

    freqeuency relative to:
    - entire assumed corpus
    - occurence of n-letter words in corpus
    - in n-letter words, independent of frequency of words
    - in n-letter words, excluding given characters
    """
    app.console.print(
        services.processed_dictionary(
            lang=lang, allowed_length=wordlength, asciionly=asciionly
        )
    )
    return 0


def cli() -> int:
    """Entrypoint for commandline application."""
    logging.getLogger("markdown_it").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.basicConfig(level=logging.DEBUG)
    return app()
