"""Command Line Interface UI (cli)."""

import json
import logging
import sys
from typing import Annotated

from . import config, services
from .calculation import WordleMatcher
from .release_notes import app_version, load_release_notes, to_json_payload
from .telemetry import TelemetryClient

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


def _create_telemetry_client() -> TelemetryClient:
    return TelemetryClient(frontend="cli", mode="sync")


def _telemetry_status_label() -> str:
    try:
        return _create_telemetry_client().status_label()
    except Exception:  # noqa: BLE001 - telemetry must never disrupt CLI UX
        return "Telemetry: not configured"


def _track_cli_command(command: str, **properties: object) -> None:
    try:
        _create_telemetry_client().track(
            "cli_command_executed",
            {"command": command, **properties},
        )
    except Exception:  # noqa: BLE001 - telemetry must never disrupt CLI UX
        logger.debug("CLI telemetry failed for %s", command, exc_info=True)


@app.command()
def word_list(
    lang: str = config.lang,
    wordlength: int = config.wordlength,
    *,
    asciionly: bool = config.asciionly,
) -> list[services.Word]:
    """List words and their frequency in the corpus."""
    success = False
    matching_count: int | None = None
    try:
        words = services.processed_dictionary(
            lang=lang, allowed_length=wordlength, asciionly=asciionly
        )
        matching_count = len(words)
        success = True
    finally:
        _track_cli_command(
            "word_list",
            lang=lang,
            wordlength=wordlength,
            asciionly=asciionly,
            matching_count=matching_count,
            success=success,
        )
    return words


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

    success = False
    matching_count: int | None = None
    try:
        app.console.log(
            config,
            [(matcher.guess, matcher.hint) for matcher in guess_hint],
            _telemetry_status_label(),
        )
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
        success = True
    finally:
        _track_cli_command(
            "suggest",
            lang=lang,
            wordlength=wordlength,
            asciionly=asciionly,
            guess_count=len(guess_hint),
            matching_count=matching_count,
            top_x_set=top_x is not None,
            success=success,
        )


@app.command()
def is_in_wordlist(
    word: str,
    lang: str = config.lang,
    wordlength: int = config.wordlength,
    *,
    asciionly: bool = config.asciionly,
) -> bool:
    success = False
    try:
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
            result = True
        else:
            app.console.print(f"'{word}' is NOT contained in the wordlist.")
            result = False
        success = True
    finally:
        _track_cli_command(
            "is_in_wordlist",
            lang=lang,
            wordlength=wordlength,
            asciionly=asciionly,
            success=success,
        )
    return result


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
    success = False
    try:
        wordlist = services.processed_dictionary(
            lang=lang, allowed_length=wordlength, asciionly=asciionly
        )

        counter = services.calculate_frequencies(wordlist=wordlist)
        result = services.letter_occurance_probability(counter)
        success = True
    finally:
        _track_cli_command(
            "letter_frequency",
            lang=lang,
            wordlength=wordlength,
            asciionly=asciionly,
            success=success,
        )
    return result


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
    success = False
    try:
        notes = load_release_notes()
        if as_json:
            payload = to_json_payload(notes)
            sys.stdout.write(json.dumps(payload, indent=2) + "\n")
        else:
            app.console.print(
                rich_render.render_release_notes(
                    app_version(),
                    notes,
                    in_work_only=in_work,
                )
            )
        success = True
    finally:
        _track_cli_command(
            "release_notes",
            in_work=in_work,
            as_json=as_json,
            success=success,
        )


def cli() -> int:
    """Entrypoint for commandline application."""
    logging.getLogger("markdown_it").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.basicConfig(level=config.loglevel)
    return app()
