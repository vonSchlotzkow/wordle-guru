import pytest

from wordle_guru import calculation


@pytest.mark.parametrize(
    ("solution", "guess", "expected_hint"),
    [
        ("alley", "apple", "x..oo"),
        ("alley", "aplle", "x.xoo"),
        ("aaa", "bbb", "..."),
        ("aaa", "abb", "x.."),
        ("aaa", "aab", "xx."),
        ("abc", "aab", "x.o"),
        ("abc", "baa", "oo."),
        ("abc", "aba", "xx."),
        ("abc", "cbc", ".xx"),
        ("abc", "bcc", "o.x"),
        ("ernte", "engel", "xo.o."),
        ("ernte", "feger", ".o.oo"),
        ("ernte", "namen", "o..o."),
    ],
)
def test_calculation_of_hint(solution: str, guess: str, expected_hint: str) -> None:
    hint = calculation.calculate_hint(word=guess, solution=solution)
    assert len(hint) == len(guess)
    assert (solution, guess, hint) == (solution, guess, expected_hint)

    assert calculation.calculate_hint(word=solution, solution=solution) == "x" * len(
        solution
    )
    assert calculation.calculate_hint(word=guess, solution=guess) == "x" * len(guess)
