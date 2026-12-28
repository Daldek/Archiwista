"""The limit of a set, 60,000 pins, in the file's reader, its schema and its size."""

import json
from importlib.resources import files
from itertools import islice
from typing import Any

import pytest

from archiwista.errors import ProjectFileError
from archiwista.projects.document import (
    MAX_GROUP_PINS,
    MAX_PROJECT_FILE_BYTES,
    parse_document,
)
from tests.fixtures.large_set import sheets

SEGMENT = "nmt/pl_1992_5m_evrf2007/versions"


def _project(count: int) -> dict[str, Any]:
    """Return a project file with one set of ``count`` sheets of NMT."""
    pins = []
    for number, sheet in enumerate(islice(sheets(), count)):
        folder = "/".join(sheet.split("-", 2)[:2]) + "/" + sheet.replace("-", "/")
        label = f"2024-05-12_{10_000 + number}"
        pins.append(
            {
                "producer": "kartograf",
                "version": f"{SEGMENT}/{folder}/{label}_{number:08x}/{sheet}.asc",
                "sha256": f"{number:064x}",
                "size_bytes": 3_500_000,
                "unit": sheet,
                "label": label,
                "pinned_at": "2026-12-27T10:00:00Z",
                "pinned_by": "local",
            }
        )
    origin = {"kind": "local", "selections": []}
    return {
        "schema": "archiwista-project/1",
        "name": "Odra",
        "description": "",
        "created_at": "2026-12-27T10:00:00Z",
        "created_by": "local",
        "area": None,
        "stores": [{"producer": "kartograf"}],
        "groups": [{"name": "NMT", "state": "open", "origin": origin, "pins": pins}],
    }


def test_a_set_at_the_limit_is_read_and_fits_the_file() -> None:
    """60,000 sheets fit in the file's limit of bytes; one more is refused."""
    # Arrange
    data = _project(60_001)
    pins = data["groups"][0]["pins"]
    last = pins.pop()

    # Act
    document = parse_document(data)
    written = json.dumps(data, ensure_ascii=False, indent=2).encode()
    pins.append(last)
    with pytest.raises(ProjectFileError) as refused:
        parse_document(data)

    # Assert
    assert len(document.groups[0].pins) == MAX_GROUP_PINS == 60_000
    assert len(written) < MAX_PROJECT_FILE_BYTES
    assert refused.value.details["pointer"] == "/groups/0/pins"


def test_the_schema_has_the_limit_of_the_reader() -> None:
    """``archiwista-project-1.schema.json`` allows as many pins as the reader."""
    text = (
        files("archiwista")
        .joinpath("schemas", "archiwista-project-1.schema.json")
        .read_text("utf-8")
    )
    assert f'"maxItems": {MAX_GROUP_PINS}, "items": {{"$ref": "#/$defs/pin"}}' in text


@pytest.mark.parametrize(
    "path", ["C:/x/a.asc", "C:x", "//nas/x", "/x", "a//b", "a/../b", "a\\b", "a/\x9fb"]
)
def test_a_pin_outside_the_store_is_refused(path: str) -> None:
    """A drive, a leading ``/``, ``..``, a backslash or a control character."""
    data = _project(1)
    data["groups"][0]["pins"][0]["version"] = path
    with pytest.raises(ProjectFileError) as refused:
        parse_document(data)
    assert refused.value.details["pointer"] == "/groups/0/pins/0/version"
