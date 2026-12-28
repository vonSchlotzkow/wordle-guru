import ast
from io import StringIO
from pathlib import Path

import pytest
from rich.console import Console
from rich.text import Text

from wordle_guru import rich_render
from wordle_guru.model import LetterState
from wordle_guru.services import Suggestion


def test_hint_styles_cover_all_letter_states() -> None:
    for state in LetterState:
        assert state in rich_render.HINT_STYLES


def test_render_guess_hint_text_and_tiles() -> None:
    text = rich_render.render_guess_hint_text("abc", ".ox")
    assert isinstance(text, Text)
    assert text.plain == "abc"
    assert [span.style for span in text.spans] == [
        rich_render.HINT_STYLES[LetterState.ABSENT],
        rich_render.HINT_STYLES[LetterState.PRESENT],
        rich_render.HINT_STYLES[LetterState.CORRECT],
    ]

    tiles = rich_render.render_guess_hint("abc", ".ox")
    assert isinstance(tiles, Text)
    lines = tiles.plain.splitlines()
    assert lines == [
        " " * 17,
        "  A     B     C  ",
        " " * 17,
    ]
    buf = StringIO()
    Console(file=buf, width=80).print(tiles)
    rendered = buf.getvalue()
    assert "  A  " in rendered
    assert "  B  " in rendered
    assert "  C  " in rendered
    styled_spans = [span.style for span in tiles.spans if span.style]
    assert rich_render.HINT_STYLES[LetterState.ABSENT] in styled_spans
    assert rich_render.HINT_STYLES[LetterState.PRESENT] in styled_spans
    assert rich_render.HINT_STYLES[LetterState.CORRECT] in styled_spans


def test_render_guess_hint_rejects_mismatched_length_and_unknown_state() -> None:
    with pytest.raises(ValueError, match="does not match"):
        rich_render.render_guess_hint("abcd", ".ox")
    with pytest.raises(ValueError, match="Unknown hint state"):
        rich_render.render_guess_hint_text("abc", ".?x")


def test_build_suggestions_table_with_limit() -> None:
    suggestions = [
        Suggestion(rank=1, coverage=0.81234, word="emmer"),
        Suggestion(rank=2, coverage=0.71234, word="ulkig"),
        Suggestion(rank=3, coverage=0.61234, word="stern"),
    ]
    limit = 2
    table = rich_render.build_suggestions_table(suggestions, limit=limit)
    assert [col.header for col in table.columns] == ["#", "Coverage", "Suggestion"]
    assert table.row_count == limit
    buf = StringIO()
    Console(file=buf, width=80).print(table)
    rendered = buf.getvalue()
    assert "0.812" in rendered
    assert "emmer" in rendered
    assert "0.712" in rendered
    assert "ulkig" in rendered
    assert "stern" not in rendered


def test_build_suggestions_table_empty() -> None:
    table = rich_render.build_suggestions_table([])
    assert [col.header for col in table.columns] == ["#", "Coverage", "Suggestion"]
    assert table.row_count == 0


def test_rich_render_does_not_import_ui_frameworks() -> None:
    source = Path(rich_render.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert {"cyclopts", "textual", "flet"}.isdisjoint(imported)
