"""The kit's API page at ``/api/v1/docs/`` (Nogat AGI-6.12, standard 1.11).

Its three files are Nogat's kit 1.6.0 byte for byte, answered without a session
in local and team mode under a CSP naming no other origin; ``/api/v1/docs`` and
the former Swagger UI page ``/api/docs`` redirect to it. The page reads the
OpenAPI document with the session's cookie alone, which every other request of
a session still needs the CSRF token beside.
"""

import hashlib
from importlib import resources
from pathlib import Path

import httpx
import pytest

from archiwista.auth import LOCAL_OWNER, Principal
from archiwista.config import AppPaths
from archiwista.state import StateStore
from tests.fixtures.api_session import Api, Caller, assert_problem, running_api
from tests.fixtures.local_server import local_paths
from tests.fixtures.team_server import save_team

# SHA-256 of the files of Nogat's design/kit/nogat-kit.json, kit 1.6.0.
KIT_SHA256 = {
    "nogat-api-docs.html": (
        "fe84984972658377323e05506081d3f30555bf9e57d3e20cc94930ae85e15c21"
    ),
    "nogat-api-docs.js": (
        "2997cc3b81eb13c6d32a8fa8900e25b3bc5a505f6c9b1ad172b378fb1dfbe236"
    ),
    "nogat-api-docs.css": (
        "7591bfb94d0e336a727fbfc3c4227f49846323290891aa5497d3e8fee2dc5500"
    ),
}
# Path -> the kit's file it answers, its Content-Type.
PAGE_FILES = {
    "/api/v1/docs/": ("nogat-api-docs.html", "text/html; charset=utf-8"),
    "/api/v1/docs/nogat-api-docs.js": (
        "nogat-api-docs.js",
        "text/javascript; charset=utf-8",
    ),
    "/api/v1/docs/nogat-api-docs.css": (
        "nogat-api-docs.css",
        "text/css; charset=utf-8",
    ),
}
REDIRECTS = {"/api/v1/docs": "docs/", "/api/docs": "v1/docs/"}
OPENAPI = "/api/v1/openapi.json"
ANNA = Principal(id="anna", kind="user", roles=frozenset(), groups=frozenset())


def packaged(name: str) -> bytes:
    """Return a file of the API page as the installed package holds it."""
    return resources.files("archiwista.api").joinpath("nogat", name).read_bytes()


def assert_page_headers(response: httpx.Response, content_type: str) -> None:
    """Check the headers every answer of the page's files carries."""
    assert response.headers["content-type"] == content_type
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-content-type-options"] == "nosniff"
    policy = response.headers["content-security-policy"]
    assert "default-src 'self'" in policy
    assert "http" not in policy and "*" not in policy and "data:" not in policy


def app_paths(tmp_path: Path, team: bool) -> AppPaths:
    """Place the data in ``tmp_path``; in team mode a team and its account ``anna``."""
    paths = local_paths(tmp_path)
    if team:
        save_team(paths)
        StateStore(paths.state_file).add_user(
            "anna", roles=["admin"], actor=LOCAL_OWNER
        )
    return paths


def signed_in(api: Api, team: bool) -> Caller:
    """Open a session: the computer's owner, or ``anna`` in team mode."""
    return api.session(ANNA if team else LOCAL_OWNER)


def test_api_docs_packaged_files_are_the_kit_byte_for_byte() -> None:
    """The package holds the three files of kit 1.6.0, unedited."""
    # Act
    sums = {name: hashlib.sha256(packaged(name)).hexdigest() for name in KIT_SHA256}

    # Assert
    assert sums == KIT_SHA256


@pytest.mark.parametrize("team", [False, True], ids=["local", "team"])
@pytest.mark.parametrize("path", list(PAGE_FILES))
def test_api_docs_files_answered_as_packaged_without_a_session(
    tmp_path: Path, path: str, team: bool
) -> None:
    """``GET`` the file, ``HEAD`` its headers, ``304`` for its ``ETag``; no cookie."""
    # Arrange
    name, content_type = PAGE_FILES[path]
    paths = app_paths(tmp_path, team)
    with running_api(paths) as api:
        # Act
        whole = api.client.get(path)
        head = api.client.head(path)
        kept = api.client.get(path, headers={"if-none-match": whole.headers["etag"]})
        weak = api.client.get(
            path, headers={"if-none-match": f'"other", W/{whole.headers["etag"]}'}
        )
        other = api.client.get(path, headers={"if-none-match": '"other"'})

    # Assert
    assert whole.status_code == 200, whole.text
    assert whole.content == packaged(name)
    assert hashlib.sha256(whole.content).hexdigest() == KIT_SHA256[name]
    assert_page_headers(whole, content_type)
    assert head.status_code == 200 and head.content == b""
    assert_page_headers(head, content_type)
    assert head.headers["content-length"] == str(len(whole.content))
    assert head.headers["etag"] == whole.headers["etag"]
    for revalidated in (kept, weak):
        assert revalidated.status_code == 304 and revalidated.content == b""
        assert revalidated.headers["etag"] == whole.headers["etag"]
        assert revalidated.headers["cache-control"] == "no-cache"
    assert other.status_code == 200 and other.content == whole.content
    if team:
        assert "strict-transport-security" in whole.headers


@pytest.mark.parametrize("team", [False, True], ids=["local", "team"])
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_api_docs_page_paths_redirect_relatively(
    tmp_path: Path, method: str, team: bool
) -> None:
    """``/api/v1/docs`` and the former ``/api/docs`` answer ``308`` to the page."""
    # Arrange
    paths = app_paths(tmp_path, team)
    with running_api(paths) as api:
        # Act
        answers = {
            path: api.client.request(method, path, follow_redirects=False)
            for path in REDIRECTS
        }

    # Assert
    for path, response in answers.items():
        assert response.status_code == 308, path
        assert response.headers["location"] == REDIRECTS[path]
        assert httpx.URL(f"https://host{path}").join(REDIRECTS[path]).path == (
            "/api/v1/docs/"
        )


def test_api_docs_other_path_is_a_problem_not_found(tmp_path: Path) -> None:
    """A name beside the page's files is ``404`` in Archiwista's problem format."""
    # Arrange
    with running_api(local_paths(tmp_path)) as api:
        # Act
        response = api.client.get("/api/v1/docs/other")

    # Assert
    assert_problem(response, 404, "not_found")


def test_api_docs_page_is_no_operation_of_the_document(tmp_path: Path) -> None:
    """The OpenAPI document names neither the page nor its redirects."""
    # Arrange
    with running_api(local_paths(tmp_path)) as api:
        caller = api.session(LOCAL_OWNER)
        # Act
        document = caller.request("GET", "/openapi.json").json()

    # Assert
    assert not [
        path
        for path in document["paths"]
        if path.startswith(("/api/v1/docs", "/api/docs"))
    ]


@pytest.mark.parametrize("team", [False, True], ids=["local", "team"])
def test_api_docs_openapi_read_with_the_session_cookie_alone(
    tmp_path: Path, team: bool
) -> None:
    """The page's ``fetch`` (cookie, no CSRF header) reads the document only."""
    # Arrange
    paths = app_paths(tmp_path, team)
    with running_api(paths) as api:
        caller = signed_in(api, team)
        page_fetch = {
            "sec-fetch-site": "same-origin",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty",
        }
        cookie = {"cookie": f"{caller.cookie}={caller.session_id}"}
        # Act
        document = api.client.get(OPENAPI, headers={**cookie, **page_fetch})
        anonymous = api.client.get(OPENAPI, headers=page_fetch)
        other_site = api.client.get(
            OPENAPI, headers={**cookie, **page_fetch, "sec-fetch-site": "same-site"}
        )
        read = caller.request("GET", "/session", csrf=False)
        write = caller.request("DELETE", "/session", csrf=False)

    # Assert
    assert document.status_code == 200, document.text
    assert document.json()["openapi"].startswith("3.")
    assert_problem(anonymous, 401, "unauthorized", "session_required")
    assert_problem(other_site, 403, "forbidden", "csrf_rejected")
    assert_problem(read, 403, "forbidden", "csrf_rejected")
    assert_problem(write, 403, "forbidden", "csrf_rejected")
