"""What uptime monitors ask, ``GET /health`` (Nogat AGI-6.11).

It answers without a session in local and in team mode and reads none of the
server's data, while the interface's state at ``/api/v1/health`` keeps its
session and the other rules of a request (``Host``) still refuse.
"""

from importlib.metadata import version
from pathlib import Path

import pytest

from tests.fixtures.api_session import assert_problem, running_api
from tests.fixtures.local_server import local_paths
from tests.fixtures.team_server import save_team

UPTIME = "/health"
ALIVE = {"status": "ok", "app": "archiwista", "version": version("archiwista")}


def test_app_uptime_answers_get_and_head_without_a_session_in_local_mode(
    tmp_path: Path,
) -> None:
    """No cookie: ``ok`` and the version, never kept; ``HEAD`` the headers alone."""
    # Arrange
    with running_api(local_paths(tmp_path)) as api:
        # Act
        whole = api.client.get(UPTIME)
        head = api.client.head(UPTIME)
        state = api.client.get("/api/v1/health")

    # Assert
    assert whole.status_code == 200, whole.text
    assert whole.json() == ALIVE
    assert head.status_code == 200, head.text
    assert head.content == b""
    for response in (whole, head):
        assert response.headers["content-type"] == "application/json"
        assert response.headers["cache-control"] == "no-store"
    assert head.headers["content-length"] == str(len(whole.content))
    assert_problem(state, 401, "unauthorized", "session_required")


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_app_uptime_answers_without_a_session_in_team_mode(
    tmp_path: Path, method: str
) -> None:
    """Team mode: no sign-in needed, yet a foreign ``Host`` is still refused."""
    # Arrange
    paths = local_paths(tmp_path)
    save_team(paths)
    with running_api(paths) as api:
        # Act
        response = api.client.request(method, UPTIME)
        foreign = api.client.get(UPTIME, headers={"host": "evil.example"})

    # Assert
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    if method == "GET":
        assert response.json() == ALIVE
    assert_problem(foreign, 403, "forbidden", "invalid_host")


def test_app_uptime_answers_with_its_data_folder_unreadable(tmp_path: Path) -> None:
    """The index, the state database and the area copies out of reach: still ``ok``."""
    # Arrange
    paths = local_paths(tmp_path)
    with running_api(paths) as api:
        paths.data_dir.chmod(0)
        try:
            # Act
            response = api.client.get(UPTIME)
        finally:
            paths.data_dir.chmod(0o700)

    # Assert
    assert response.status_code == 200, response.text
    assert response.json() == ALIVE
