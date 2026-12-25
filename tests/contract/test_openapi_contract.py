"""The OpenAPI document is valid as a whole (Nogat AGI-6.6).

The document is ``interface/openapi.json``, the one ``archiwista serve`` answers at
``/api/v1/openapi.json`` with every route (``test_interface_snapshot.py`` keeps it
fresh). ``openapi-spec-validator`` checks its structure against the schema of
OpenAPI 3.1, the schemas, each path's parameters and the uniqueness of the operation
ids. It does not follow the references of request bodies, so every reference is
resolved here.
"""

import json
from collections.abc import Iterator
from pathlib import Path

from openapi_spec_validator import OpenAPIV31SpecValidator

DOCUMENT = Path(__file__).resolve().parents[2] / "interface" / "openapi.json"


def _references(node: object) -> Iterator[str]:
    """Return every ``$ref`` of a document."""
    if isinstance(node, dict):
        if isinstance(node.get("$ref"), str):
            yield node["$ref"]
        for value in node.values():
            yield from _references(value)
    elif isinstance(node, list):
        for value in node:
            yield from _references(value)


def _resolves(document: object, reference: str) -> bool:
    """Return whether ``reference`` is a JSON pointer to a member of ``document``."""
    root, *parts = reference.split("/")
    node = document
    for part in parts:
        name = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or name not in node:
            return False
        node = node[name]
    return root == "#"


def test_openapi_document_names_the_security_the_server_checks() -> None:
    """The cookie and the CSRF header together, nothing for the open operations."""
    document = json.loads(DOCUMENT.read_text(encoding="utf-8"))
    operations = {
        f"{method.upper()} {path}": operation["security"]
        for path, methods in document["paths"].items()
        for method, operation in methods.items()
    }

    unsigned = {name for name, security in operations.items() if security == []}
    signed = [operations[name] for name in operations.keys() - unsigned]

    assert unsigned == {
        "GET /server",
        "GET /session/methods",
        "POST /session",
        "POST /session/login",
        "POST /session/proxy",
    }
    assert signed
    assert all(security == [{"session": [], "csrf": []}] for security in signed)


def test_openapi_document_is_valid_openapi_3_1() -> None:
    """The whole document validates and no reference dangles."""
    document = json.loads(DOCUMENT.read_text(encoding="utf-8"))

    dangling = {ref for ref in _references(document) if not _resolves(document, ref)}
    errors = [
        f"{error.json_path}: {error.message}"
        for error in OpenAPIV31SpecValidator(document).iter_errors()
    ]

    assert document["paths"]
    assert dangling == set()
    assert errors == []
