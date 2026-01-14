import pytest

from wordle_guru import services


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("allowed_length", [0, 5])
@pytest.mark.parametrize("asciionly", [True, False])
def test_most_frequent_character(
    lang: str, allowed_length: int, asciionly: bool
) -> None:
    wl = services.processed_dictionary(
        lang, allowed_length=allowed_length, asciionly=asciionly
    )
    counter = services.calculate_frequencies(wl)
    probs = services.letter_occurance_probability(counter)
    assert next(iter(probs.keys())) == "e"
