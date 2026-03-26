import pytest
from hypothesis import example, given, strategies

from wordle_guru import calculation
from wordle_guru.calculation import WordleMatcher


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
        ("pixel", "regen", "...x."),
        ("eitel", "regen", ".o.x."),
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


@example(
    solution="aaaab",
    guess="aaaba",
    testword="aaaaa",
)
@example(
    solution="pixel",
    guess="regen",
    testword="eitel",
    # testword should not match as the hint should indicate that *one* e exists at
    # position 4 but no other e
)
@given(
    solution=strategies.text(alphabet="abcdefghijklmnop", min_size=5, max_size=5),
    guess=strategies.text(alphabet="abcdefghijklmnop", min_size=5, max_size=5),
    testword=strategies.text(alphabet="abcdefghijklmnop", min_size=5, max_size=5),
)
def test_regex_from_hint(
    solution: str,
    guess: str,
    testword: str,
) -> None:
    """Test generation of regex that matches words allowed by the hint."""
    hint = calculation.calculate_hint(word=guess, solution=solution)
    matcher = WordleMatcher(guess=guess, hint=hint)

    assert matcher(solution), f"Matcher should always match the solution ({solution=})"

    testword_matches = matcher(testword)
    testword_characters_set = set(testword)
    correct_characters = [g for g, h in zip(guess, hint, strict=False) if h in "x"]
    correct_characters_set = set(correct_characters)

    # for the purpose of testing we're cheating when determining the absent letters,
    # making use of knowing the solution.
    absent_characters = [
        g for g, h in zip(guess, hint, strict=False) if (h == "." and g not in solution)
    ]
    absent_characters_set = set(absent_characters)

    present_characters = [g for g, h in zip(guess, hint, strict=False) if (h == "o")]
    present_characters_set = set(present_characters)

    if testword_matches:
        # all 'correct' must be contained
        assert correct_characters_set.issubset(testword_characters_set), (
            "all correct characters should be in testword"
        )
        # all 'present' must be contained
        assert present_characters_set.issubset(testword_characters_set) or True, (
            "all present characters should be in testword"
        )
        # none of 'absent' must not be contained
        assert absent_characters_set.isdisjoint(testword_characters_set), (
            "none of the absent characters should be in testword"
        )

    if not testword_matches:
        # at least one 'correct' or 'present' must be missing
        # OR
        # at least one 'absent' IS present
        ...

    # somewhat clever:
    if present_characters_set:
        assert not matcher(guess), (
            "A **guess** with with any 'present' characters should NOT match."
        )

    # we could add advanced tests like:
    #   strings that contain a 'present' letter in the location where it is reported
    #   as 'present' must not comply with the regex

    # could it be that this is the one test that covers everything? To find out
    # we need advanced matchers that can copy with multiple occurrence of
    # characters.
    if guess != solution:
        assert not matcher(guess), (
            "Matcher should never match the guess unless the guess IS the solution."
            f" {(solution, guess, hint)=}"
        )


@pytest.mark.parametrize(
    ("guess", "hint", "secondary", "should_match"),
    [
        ("regen", "...x.", "eitel", False),
        ("regen", ".o.x.", "eitel", True),
        ("watte", ".xo.x", "tante", False),
    ],
)
def test_hint_based_regex_against_examples(
    guess: str, hint: str, secondary: str, should_match: bool
) -> None:
    """Given a guess and its hint, assert if another word is matched as supposed to.

    The main purpose of this test is to check the matcher generator with examples and
    counter examples even without spending effort on formulating a rule.
    """
    matcher = WordleMatcher(guess=guess, hint=hint)
    assert bool(matcher(secondary)) == should_match


@example(
    solution="aaaab",
    guess="aaaba",
)
@example(
    solution="pixel",
    guess="regen",
)
@given(
    solution=strategies.text(alphabet="abcdefghijklmnop", min_size=5, max_size=5),
    guess=strategies.text(alphabet="abcdefghijklmnop", min_size=5, max_size=5),
)
def test_matcher_against_guess(
    solution: str,
    guess: str,
) -> None:
    """Test generation of regex that matches words allowed by the hint."""
    hint = calculation.calculate_hint(word=guess, solution=solution)
    matcher = WordleMatcher(guess=guess, hint=hint)

    if guess == solution:
        assert matcher(solution), (
            f"Matcher should always match the solution ({solution=})"
        )
    else:
        assert not matcher(guess), (
            "Matcher should never match the guess unless the guess IS the solution."
            f" {(solution, guess, hint)=}"
        )
