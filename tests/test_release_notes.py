from typing import Any

import pytest

from wordle_guru import release_notes as rn

SAMPLE_PAYLOAD: dict[str, Any] = {
    "meta": {
        "title": "structured release notes",
        "generated_by": "reno_structured_output version 0.7.0rc2",
    },
    "relnotes": {
        "v0.8.0-1": {
            "meta": {"released": False},
            "notes": {
                "fixes": ["Fix ``broken`` layout\non narrow screens.\n"],
                "features": ["Show ``reno`` release notes\nin GUI, TUI, and CLI.\n"],
                "custom_section": ["Custom note item."],
            },
        },
        "v0.8.0": {
            "meta": {"released": True},
            "notes": {
                "upgrade": ["Upgrade step.\n\nSecond paragraph.\n"],
                "features": ["Responsive layouts."],
            },
        },
        "v0.7.0": {
            "meta": {"released": True},
            "notes": {
                "prelude": "Initial GUI and TUI release.",
            },
        },
    },
}


def test_app_version_prefers_bundled_version_module(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rn, "_bundled_version", lambda: "0.8.0.post1.dev1+g1234567")
    monkeypatch.setattr(rn, "_metadata_version", lambda: "0.8.0")
    assert rn.app_version() == "0.8.0.post1.dev1+g1234567"


def test_app_version_falls_back_to_package_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rn, "_bundled_version", lambda: None)
    monkeypatch.setattr(rn, "_metadata_version", lambda: "0.8.0")
    assert rn.app_version() == "0.8.0"


def test_app_version_falls_back_to_dev(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rn, "_bundled_version", lambda: None)
    monkeypatch.setattr(rn, "_metadata_version", lambda: None)
    assert rn.app_version() == "dev"


def test_parse_release_notes_classifies_unreleased_and_released() -> None:
    notes = rn.load_release_notes(SAMPLE_PAYLOAD)

    expected_unreleased_count = 3
    assert notes.available is True
    assert notes.has_unreleased is True
    assert notes.unreleased_item_count == expected_unreleased_count
    assert [entry.version for entry in notes.unreleased] == ["v0.8.0-1"]
    assert [entry.version for entry in notes.released] == ["v0.8.0", "v0.7.0"]

    unreleased_cats = notes.unreleased[0].categories
    assert [cat.key for cat in unreleased_cats] == [
        "features",
        "fixes",
        "custom_section",
    ]
    assert [cat.label for cat in unreleased_cats] == [
        "New Features",
        "Bug Fixes",
        "Custom Section",
    ]
    assert unreleased_cats[0].items == (
        "Show `reno` release notes in GUI, TUI, and CLI.",
    )
    assert unreleased_cats[1].items == ("Fix `broken` layout on narrow screens.",)

    v080_cats = notes.released[0].categories
    assert [cat.key for cat in v080_cats] == ["features", "upgrade"]
    assert v080_cats[1].items == ("Upgrade step.\n\nSecond paragraph.",)

    v070_cats = notes.released[1].categories
    assert v070_cats[0].key == "prelude"
    assert v070_cats[0].label == "Prelude"
    assert v070_cats[0].items == ("Initial GUI and TUI release.",)

    assert rn.to_json_payload(notes) == SAMPLE_PAYLOAD


def test_tagged_release_has_no_unreleased_entries() -> None:
    payload = {
        "meta": {"title": "structured release notes"},
        "relnotes": {
            "v0.8.0": {
                "meta": {"released": True},
                "notes": {"features": ["Released feature."]},
            }
        },
    }
    notes = rn.load_release_notes(payload)

    assert notes.available is True
    assert notes.has_unreleased is False
    assert notes.unreleased == ()
    assert notes.unreleased_item_count == 0
    assert len(notes.released) == 1
    assert notes.released[0].version == "v0.8.0"


def test_missing_resource_returns_unavailable_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _missing() -> str:
        raise FileNotFoundError

    monkeypatch.setattr(rn, "_read_bundled_json_text", _missing)
    notes = rn.load_release_notes()

    assert notes.available is False
    assert notes.has_unreleased is False
    assert notes.unreleased == ()
    assert notes.released == ()
    assert rn.to_json_payload(notes) == {"meta": {}, "relnotes": {}}


def test_normalize_note_text_handles_rst_and_paragraphs() -> None:
    raw = (
        "Updated ``rich_render.render_guess_hint()`` and\n"
        "``wordle-guru`` output.\n\n"
        "Second\nparagraph.\n"
    )
    assert rn.normalize_note_text(raw) == (
        "Updated `rich_render.render_guess_hint()` and `wordle-guru` output.\n\n"
        "Second paragraph."
    )
