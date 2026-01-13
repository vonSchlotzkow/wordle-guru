from importlib.metadata import version as metadata_version


def test_versioning() -> None:
    assert metadata_version("wordle-guru") != "0.1.0"
