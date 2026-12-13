"""``GET /api/v1/server`` against Nogat's ``server-1`` schema (AGI-6.7; S3).

The schema is the copy in ``schemas/nogat/``, byte for byte Nogat's of the tag
``std-1.9`` (``schemas/nogat/README.md``).
"""

from pathlib import Path

from tests.contract import _nogat
from tests.fixtures.api_session import running_api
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
