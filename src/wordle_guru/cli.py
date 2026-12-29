"""Command Line Interface UI (cli)."""

import json
import logging
import sys
from typing import Annotated

from . import config, services
from .calculation import WordleMatcher
from .release_notes import app_version, load_release_notes, to_json_payload

logger = logging.getLogger(__name__)

try:
    import cyclopts

    from . import rich_render
except ImportError:
    logger.exception(
        "To use the commandline application of %s, "
        "install with the optional dependency group 'cli', "
        "e.g. 'pip install %s[cli]'.",
        __package__,
        __package__,
    )
    sys.exit(1)


app = cyclopts.App(version=app_version)
tbd = cyclopts.Group("not implemented yet")


@app.command()
def word_list(
    lang: str = config.lang,
    wordlength: int = config.wordlength,
    *,
    asciionly: bool = config.asciionly,
) -> list[services.Word]:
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
    for idx, gh in enumerate(guess_hint):
        if idx > 0:
            app.console.print()
        app.console.print(rich_render.render_guess_hint(gh.guess, gh.hint))

    processed_dict = services.processed_dictionary(
        lang=lang, allowed_length=wordlength, asciionly=asciionly
    )

    matching_count, suggestions = services.rank_suggestions(
        processed_dict,
        guess_hint,
        limit=top_x,
    )
    app.console.log(f"{matching_count=}")

    app.console.print(rich_render.build_suggestions_table(suggestions))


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


@app.command()
def release_notes(
    *,
    in_work: Annotated[
        bool,
        cyclopts.Parameter(
            alias="--unreleased",
            negative="",
            help="Show only unreleased (in-work) release-note entries.",
        ),
    ] = False,
    as_json: Annotated[
        bool,
        cyclopts.Parameter(
            name="--json",
            negative="",
            help="Emit raw bundled structured release notes as JSON.",
        ),
    ] = False,
) -> None:
    """Display the current app version, in-work changes, and release notes."""
    notes = load_release_notes()
    if as_json:
        payload = to_json_payload(notes)
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
        return
    app.console.print(
        rich_render.render_release_notes(
            app_version(),
            notes,
            in_work_only=in_work,
        )
    )


def cli() -> int:
    """Entrypoint for commandline application."""
    logging.getLogger("markdown_it").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.basicConfig(level=config.loglevel)
    return app()
