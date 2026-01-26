"""Individual, independent units of calculation."""

from wordle_guru import model


def calculate_hint(word: str, solution: str) -> str:
    """Create 'hints' by comparing solution and guess."""
    solution_letters = list(solution)
    hint = []
    for w, s in zip(word, solution, strict=False):
        if w == s:
            hint.append(model.LetterState.CORRECT)
            solution_letters.remove(w)
        else:
            hint.append(model.LetterState.ABSENT)

    for i, (w, s) in enumerate(zip(word, solution, strict=False)):
        if w != s and w in solution_letters:
            hint[i] = model.LetterState.PRESENT
            solution_letters.remove(w)

    return "".join(hint)
