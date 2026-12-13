"""What the server serves, ``GET /api/v1/server`` (plan of 0.9.0, S1 and S2).

Latarnik and Goniec read ``nogat-server/1`` before a sign-in, so it answers
without a session in local and in team mode, while the other rules of a
request (``Host``, team mode's transport) still refuse.
"""

from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest

from archiwista.config import ConfigStore, SettingsService
from archiwista.jobs import JobSupervisor
from archiwista.sources import SourceState
from tests.fixtures.api_session import assert_problem, running_api
from tests.fixtures.local_server import NoSources, local_paths
from tests.fixtures.team_server import save_team

SERVER = "/api/v1/server"
SERVED = ["stores", "map", "projects"]


class WithObserwator(NoSources):
    """A registry whose Obserwator plugin is available, and nothing else."""

    def state(self, producer: str) -> SourceState:
        """Report Obserwator available, every other producer not installed."""
        if producer == "obserwator":
            return SourceState(producer=producer, status="available")
        return super().state(producer)


def _service(body: dict[str, Any]) -> dict[str, Any]:
    assert body["schema"] == "nogat-server/1"
    [service] = body["services"]
    assert isinstance(service, dict)
    return service


def test_server_get_server_answers_without_a_session_in_local_mode(
    tmp_path: Path,
) -> None:
    """No cookie: the version of ``/health``, the API's base, the GUI ``/``."""
    # Arrange
    with running_api(local_paths(tmp_path)) as api:
        # Act
        response = api.client.get(SERVER)

    # Assert
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/json"
    assert _service(response.json()) == {
        "tool": "archiwista",
        "version": version("archiwista"),
        "api": {"1": "/api/v1"},
        "capabilities": SERVED,
        "gui": "/",
    }


def test_server_get_server_answers_head_with_the_headers_alone(
    tmp_path: Path,
) -> None:
    """``HEAD`` without a session: 200, the length of the ``GET``, no body."""
    # Arrange
    with running_api(local_paths(tmp_path)) as api:
        # Act
        whole = api.client.get(SERVER)
        head = api.client.head(SERVER)

    # Assert
    assert head.status_code == 200, head.text
    assert head.content == b""
    assert head.headers["content-type"] == "application/json"
    assert head.headers["content-length"] == str(len(whole.content))


def test_server_get_server_answers_without_a_session_in_team_mode(
    tmp_path: Path,
) -> None:
    """Team mode: no cookie needed, yet a foreign ``Host`` is still refused."""
    # Arrange
    paths = local_paths(tmp_path)
    save_team(paths)
    with running_api(paths) as api:
        # Act
        response = api.client.get(SERVER)
        head = api.client.head(SERVER)
        foreign = api.client.get(SERVER, headers={"host": "evil.example"})

    # Assert
    assert response.status_code == 200, response.text
    assert _service(response.json())["capabilities"] == SERVED
    assert head.status_code == 200
    assert_problem(foreign, 403, "forbidden", "invalid_host")


def test_server_get_server_names_the_gui_of_nogat_toml(tmp_path: Path) -> None:
    """Archiwista's entry of ``[nogat.gui]`` is the GUI; the others are not."""
    # Arrange
    gui = {
        "archiwista": "https://nogat.example/archiwista/",
        "hydrolog": "https://nogat.example/hydrolog/",
    }
    with running_api(local_paths(tmp_path), gui=gui) as api:
        # Act
        response = api.client.get(SERVER)

    # Assert
    assert _service(response.json())["gui"] == "https://nogat.example/archiwista/"


def test_server_get_server_falls_back_to_the_root_without_its_own_gui(
    tmp_path: Path,
) -> None:
    """A table ``[nogat.gui]`` without Archiwista's entry gives ``/``."""
    # Arrange
    gui = {"hydrolog": "https://nogat.example/hydrolog/"}
    with running_api(local_paths(tmp_path), gui=gui) as api:
        # Act
        response = api.client.get(SERVER)

    # Assert
    assert _service(response.json())["gui"] == "/"


@pytest.fixture
def jobs_and_stations(tmp_path: Path) -> Iterator[list[str]]:
    """Yield the capabilities of a server with jobs and the Obserwator plugin."""
    paths = local_paths(tmp_path)
    registry = WithObserwator()
    settings = SettingsService(ConfigStore(paths.config_file), registry)
    with (
        JobSupervisor(paths, settings, max_jobs=0) as jobs,
        running_api(paths, registry, jobs=jobs) as api,
    ):
        yield _service(api.client.get(SERVER).json())["capabilities"]


def test_server_get_server_lists_stations_only_with_the_obserwator_plugin(
    tmp_path: Path, jobs_and_stations: list[str]
) -> None:
    """Jobs bring ``jobs``, ``schedule`` and ``commands``; Obserwator ``stations``."""
    # Arrange
    with running_api(local_paths(tmp_path / "without"), NoSources()) as api:
        # Act
        without = _service(api.client.get(SERVER).json())["capabilities"]

    # Assert
    assert "stations" not in without
    assert jobs_and_stations == [
        "stores",
        "map",
        "projects",
        "jobs",
        "schedule",
        "commands",
        "stations",
    ]
