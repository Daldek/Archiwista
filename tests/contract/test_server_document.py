"""``GET /api/v1/server`` against Nogat's ``server-1`` schema (AGI-6.7; S3).

Beside it the address the OpenAPI document gives its paths (AGI-6.2).
The schema is the copy in ``schemas/nogat/`` (its ``README.md`` says of what).
"""

from pathlib import Path
from urllib.parse import urljoin

from archiwista.auth import LOCAL_OWNER
from tests.contract import _nogat
from tests.fixtures.api_session import assert_problem, running_api
from tests.fixtures.local_server import local_paths


def test_server_document_get_server_answers_a_valid_nogat_server_document(
    tmp_path: Path,
) -> None:
    """The answer, with and without Archiwista's GUI, is ``nogat-server/1``."""
    # Arrange
    gui = {"archiwista": "https://nogat.example/archiwista/"}
    check = _nogat.validator("server-1")

    # Act
    with running_api(local_paths(tmp_path / "plain")) as api:
        plain = api.client.get("/api/v1/server").json()
    with running_api(local_paths(tmp_path / "gui"), gui=gui) as api:
        named = api.client.get("/api/v1/server").json()

    # Assert
    check.validate(plain)
    check.validate(named)


def test_openapi_document_names_its_server_relative_to_itself(tmp_path: Path) -> None:
    """Every path resolves to the served address, behind a proxy's prefix too."""
    # Arrange
    address = "/api/v1/openapi.json"

    # Act
    with running_api(local_paths(tmp_path)) as api:
        caller = api.session(LOCAL_OWNER)
        signed_out = api.client.get(address)
        document = caller.request("GET", "/openapi.json", csrf=False).json()

    # Assert
    assert_problem(signed_out, 401, "unauthorized", "session_required")
    (server,) = document["servers"]
    assert server["url"] == "../v1"
    for prefix in ("", "/behind/a/proxy"):
        base = urljoin(f"https://nogat.example{prefix}{address}", server["url"])
        resolved = {base.rstrip("/") + path for path in document["paths"]}
        assert f"https://nogat.example{prefix}/api/v1/slots" in resolved
        assert all(
            one.startswith(f"https://nogat.example{prefix}/api/v1/")
            and one.count("/api/v1/") == 1
            for one in resolved
        )
