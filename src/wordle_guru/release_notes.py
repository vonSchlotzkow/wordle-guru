"""Runtime app version and bundled Reno structured release-notes loader."""

from __future__ import annotations

import importlib
import importlib.metadata
import importlib.resources
import json
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping

RESOURCE_FILENAME = "release_notes.json"
UNAVAILABLE_NOTES_MESSAGE = (
    "Bundled release notes are not available. "
    "Install a built distribution or run a package build to generate them."
)

CATEGORY_LABELS: dict[str, str] = {
    "prelude": "Prelude",
    "features": "New Features",
    "fixes": "Bug Fixes",
    "upgrade": "Upgrade Notes",
    "deprecations": "Deprecation Notes",
    "security": "Security Issues",
    "issues": "Known Issues",
    "critical": "Critical Issues",
    "other": "Other Notes",
}

_CATEGORY_ORDER: dict[str, int] = {
    key: index for index, key in enumerate(CATEGORY_LABELS)
}
_RST_LITERAL_RE = re.compile(r"``([^`]+)``")
_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")
_LINE_WRAP_RE = re.compile(r"\s*\n\s*")


@dataclass(frozen=True)
class NoteCategory:
    """Grouped release-note items under a single Reno category."""

    key: str
    label: str
    items: tuple[str, ...]


@dataclass(frozen=True)
class ReleaseEntry:
    """Release notes for one released tag or unreleased branch segment."""

    version: str
    released: bool
    categories: tuple[NoteCategory, ...]


@dataclass(frozen=True)
class ReleaseNotes:
    """Structured release notes separated into unreleased and released entries."""

    available: bool
    unreleased: tuple[ReleaseEntry, ...] = ()
    released: tuple[ReleaseEntry, ...] = ()
    meta: dict[str, str] = field(default_factory=dict)
    raw: dict[str, Any] | None = None

    @property
    def has_unreleased(self) -> bool:
        """Return whether any unreleased (in-work) entries exist."""
        return bool(self.unreleased)

    @property
    def unreleased_item_count(self) -> int:
        """Return the total number of unreleased note items across all categories."""
        return sum(
            len(category.items)
            for entry in self.unreleased
            for category in entry.categories
        )


def _bundled_version() -> str | None:
    try:
        version_mod = importlib.import_module("wordle_guru._version")
    except ImportError:
        return None
    version_value = getattr(version_mod, "__version__", None)
    if isinstance(version_value, str) and version_value.strip():
        return version_value.strip()
    return None


def _metadata_version() -> str | None:
    try:
        return importlib.metadata.version("wordle-guru")
    except importlib.metadata.PackageNotFoundError:
        return None


def app_version() -> str:
    """Resolve the current ``wordle-guru`` application version."""
    return _bundled_version() or _metadata_version() or "dev"


def category_label(key: str) -> str:
    """Return a display heading for a Reno note category key."""
    if key in CATEGORY_LABELS:
        return CATEGORY_LABELS[key]
    return key.replace("_", " ").replace("-", " ").strip().title() or "Notes"


def normalize_note_text(text: str) -> str:
    """Normalize rST-formatted Reno note text for clean terminal and GUI display."""
    stripped = text.strip()
    if not stripped:
        return ""
    paragraphs: list[str] = []
    for paragraph in _PARAGRAPH_SPLIT_RE.split(stripped):
        collapsed = _LINE_WRAP_RE.sub(" ", paragraph.strip())
        normalized = _RST_LITERAL_RE.sub(r"`\1`", collapsed)
        if normalized:
            paragraphs.append(normalized)
    return "\n\n".join(paragraphs)


def _extract_items(raw_items: object) -> tuple[str, ...]:
    if isinstance(raw_items, str):
        candidates = [raw_items]
    elif isinstance(raw_items, list):
        candidates = [item for item in raw_items if isinstance(item, str)]
    else:
        return ()
    normalized = [normalize_note_text(item) for item in candidates]
    return tuple(item for item in normalized if item)


def _order_categories(notes_map: Mapping[str, Any]) -> tuple[NoteCategory, ...]:
    indexed_keys = list(enumerate(notes_map.keys()))
    indexed_keys.sort(
        key=lambda pair: (
            _CATEGORY_ORDER.get(pair[1], len(_CATEGORY_ORDER)),
            pair[0],
        )
    )
    categories: list[NoteCategory] = []
    for _idx, key in indexed_keys:
        if not isinstance(key, str):
            continue
        items = _extract_items(notes_map[key])
        if items:
            categories.append(
                NoteCategory(key=key, label=category_label(key), items=items)
            )
    return tuple(categories)


def parse_release_notes(data: Mapping[str, Any]) -> ReleaseNotes:
    """Parse a ``reno-structured-output`` JSON dictionary into ``ReleaseNotes``."""
    raw_meta = data.get("meta")
    meta = (
        {str(k): str(v) for k, v in raw_meta.items()}
        if isinstance(raw_meta, dict)
        else {}
    )
    raw_relnotes = data.get("relnotes")
    unreleased: list[ReleaseEntry] = []
    released: list[ReleaseEntry] = []

    if isinstance(raw_relnotes, dict):
        for version, details in raw_relnotes.items():
            if not isinstance(version, str) or not isinstance(details, dict):
                continue
            entry_meta = details.get("meta")
            is_released = (
                bool(entry_meta.get("released", False))
                if isinstance(entry_meta, dict)
                else False
            )
            notes_map = details.get("notes")
            categories = (
                _order_categories(notes_map) if isinstance(notes_map, dict) else ()
            )
            if not categories:
                continue
            entry = ReleaseEntry(
                version=version,
                released=is_released,
                categories=categories,
            )
            if is_released:
                released.append(entry)
            else:
                unreleased.append(entry)

    return ReleaseNotes(
        available=True,
        unreleased=tuple(unreleased),
        released=tuple(released),
        meta=meta,
        raw=dict(data),
    )


def _read_bundled_json_text() -> str:
    resource = (
        importlib.resources.files("wordle_guru")
        .joinpath("resources")
        .joinpath(RESOURCE_FILENAME)
    )
    return resource.read_text(encoding="utf-8")


def load_release_notes(
    raw_data: Mapping[str, Any] | None = None,
) -> ReleaseNotes:
    """Load bundled structured release notes, returning unavailable state if missing."""
    if raw_data is not None:
        return parse_release_notes(raw_data)
    try:
        raw_text = _read_bundled_json_text()
        parsed = json.loads(raw_text)
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return ReleaseNotes(available=False)
    if not isinstance(parsed, dict):
        return ReleaseNotes(available=False)
    return parse_release_notes(parsed)


def to_json_payload(release_notes: ReleaseNotes) -> dict[str, Any]:
    """Return raw structured JSON payload or an empty structured fallback."""
    if release_notes.raw is not None:
        return release_notes.raw
    return {"meta": {}, "relnotes": {}}
