"""Shared pure-Rich renderables for CLI and Textual TUI."""

from collections.abc import Sequence

from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from wordle_guru.model import LetterState
from wordle_guru.services import Suggestion

HINT_STYLES: dict[str, str] = {
    LetterState.CORRECT: "bold green reverse",
    LetterState.PRESENT: "yellow reverse",
    LetterState.ABSENT: "gray bold",
}


def render_guess_hint_text(guess: str, hint: str) -> Text:
    """Render a guess and hint pair as styled Rich ``Text``."""
    if len(guess) != len(hint):
        msg = (
            f"Length of '{guess}' ({len(guess)}) does not match '{hint}' ({len(hint)})."
        )
        raise ValueError(msg)

    parts: list[tuple[str, str]] = []
    for char, state in zip(guess, hint, strict=True):
        if state not in HINT_STYLES:
            msg = f"Unknown hint state '{state}'."
            raise ValueError(msg)
        parts.append((char, HINT_STYLES[state]))
    return Text.assemble(*parts)


def render_guess_hint(guess: str, hint: str) -> Panel:
    """Render a guess and hint pair inside a Rich ``Panel``."""
    return Panel(render_guess_hint_text(guess, hint))


def build_suggestions_table(
    suggestions: Sequence[Suggestion],
    *,
    title: str = "",
    limit: int | None = None,
) -> Table:
    """Build a Rich ``Table`` displaying ranked word suggestions."""
    table = Table(title=title)
    table.add_column("#", justify="right", no_wrap=True)
    table.add_column("Coverage", justify="left", no_wrap=True)
    table.add_column("Suggestion", style="magenta")

    rows = suggestions if limit is None else suggestions[: max(0, limit)]
    for suggestion in rows:
        table.add_row(
            str(suggestion.rank),
            f"{suggestion.coverage:0.3}",
            suggestion.word,
        )
    return table
