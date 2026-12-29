"""Shared pure-Rich renderables for CLI and Textual TUI."""

from collections.abc import Sequence

from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text

from wordle_guru.model import LetterState
from wordle_guru.release_notes import (
    UNAVAILABLE_NOTES_MESSAGE,
    ReleaseEntry,
    ReleaseNotes,
)
from wordle_guru.services import Suggestion

TILE_COLORS: dict[LetterState, tuple[str, str]] = {
    LetterState.ABSENT: ("#ffffff", "#555555"),
    LetterState.PRESENT: ("#111111", "#b59f3b"),
    LetterState.CORRECT: ("#ffffff", "#538d4e"),
}

HINT_STYLES: dict[str, str] = {
    state: f"bold {fg} on {bg}" for state, (fg, bg) in TILE_COLORS.items()
}


def _validate_guess_hint(guess: str, hint: str) -> None:
    if len(guess) != len(hint):
        msg = (
            f"Length of '{guess}' ({len(guess)}) does not match '{hint}' ({len(hint)})."
        )
        raise ValueError(msg)
    for state in hint:
        if state not in HINT_STYLES:
            msg = f"Unknown hint state '{state}'."
            raise ValueError(msg)


def render_guess_hint_text(guess: str, hint: str) -> Text:
    """Render a guess and hint pair as styled Rich ``Text``."""
    _validate_guess_hint(guess, hint)
    parts = [
        (char, HINT_STYLES[state]) for char, state in zip(guess, hint, strict=True)
    ]
    return Text.assemble(*parts)


def render_guess_hint(guess: str, hint: str) -> Text:
    """Render a guess and hint pair as colored uppercase letter tiles."""
    _validate_guess_hint(guess, hint)
    blank_row: list[tuple[str, str]] = []
    letter_row: list[tuple[str, str]] = []
    for idx, (char, state) in enumerate(zip(guess, hint, strict=True)):
        if idx > 0:
            blank_row.append((" ", ""))
            letter_row.append((" ", ""))
        style = HINT_STYLES[state]
        blank_row.append(("     ", style))
        letter_row.append((f"  {char.upper()}  ", style))

    lines: list[tuple[str, str]] = [
        *blank_row,
        ("\n", ""),
        *letter_row,
        ("\n", ""),
        *blank_row,
    ]
    return Text.assemble(*lines)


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


def _append_entry_renderables(
    parts: list[RenderableType],
    entry: ReleaseEntry,
    *,
    heading: str,
    heading_style: str,
) -> None:
    parts.append(Text(""))
    parts.append(Text(heading, style=heading_style))
    for category in entry.categories:
        parts.append(Text(f"  {category.label}", style="bold"))
        parts.extend(Text(f"    - {item}") for item in category.items)


def render_release_notes(
    version: str,
    release_notes: ReleaseNotes,
    *,
    in_work_only: bool = False,
) -> Group:
    """Build a Rich renderable for app version, in-work entries, and release notes."""
    header = Text.assemble(("wordle-guru ", "bold"), (version, "bold cyan"))
    if release_notes.has_unreleased:
        header.append("  ")
        header.append("in-work", style="bold yellow")
    parts: list[RenderableType] = [header]

    if not release_notes.available:
        parts.append(Text(""))
        parts.append(Text(UNAVAILABLE_NOTES_MESSAGE, style="dim"))
        return Group(*parts)

    if in_work_only:
        if not release_notes.has_unreleased:
            parts.append(Text(""))
            parts.append(Text("No unreleased in-work entries.", style="dim"))
            return Group(*parts)
        for entry in release_notes.unreleased:
            _append_entry_renderables(
                parts,
                entry,
                heading="In Work (Unreleased)",
                heading_style="bold yellow",
            )
        return Group(*parts)

    for entry in release_notes.unreleased:
        _append_entry_renderables(
            parts,
            entry,
            heading="In Work (Unreleased)",
            heading_style="bold yellow",
        )

    for entry in release_notes.released:
        _append_entry_renderables(
            parts,
            entry,
            heading=entry.version,
            heading_style="bold green",
        )

    if not release_notes.unreleased and not release_notes.released:
        parts.append(Text(""))
        parts.append(Text("No release notes available.", style="dim"))

    return Group(*parts)
