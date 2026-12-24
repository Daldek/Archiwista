"""The API's own documentation: the OpenAPI document and the kit's API page.

``/api/v1/openapi.json`` documents every route under ``/api/v1`` with the
models' examples; its paths are relative to that base, which ``servers`` names
relative to the document (Nogat AGI-6.2). Error responses are RFC 9457 problems
(``application/problem+json``, schema ``ProblemDetails``): each route lists
the statuses it answers, every route of a session also ``401`` and ``403``
(CSRF). An operation of a session requires the cookie and the CSRF header
together, one that is open without a session has an empty ``security``. The
document needs a session, its cookie alone being enough (a read
of no data of a person; the CSRF token keeps guarding the operations).

``/api/v1/docs/`` is the API page of Nogat's GUI kit (Nogat AGI-6.12): the
kit's ``nogat-api-docs.html``, ``.js`` and ``.css``, copied byte for byte into
``archiwista/api/nogat/`` and answered as they are, in local and team mode,
without a session and outside the document. The page reads
``../openapi.json`` with its origin's cookies.
"""

import hashlib
from collections.abc import Awaitable, Callable
from importlib import resources
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.openapi.utils import get_openapi
from fastapi.responses import RedirectResponse
from fastapi.routing import APIRoute

from archiwista.api import API_PREFIX, DOCS_PATH, FORMER_DOCS_PATH
from archiwista.api.errors import PROBLEM_MEDIA_TYPE, problem_responses
from archiwista.api.models import ProblemDetails

SESSION_EXCHANGE = ("/session", "post")
# The API page's files: the path under DOCS_PATH -> the kit's file, its type.
DOCS_FILES = {
    "/": ("nogat-api-docs.html", "text/html"),
    "/nogat-api-docs.js": ("nogat-api-docs.js", "text/javascript"),
    "/nogat-api-docs.css": ("nogat-api-docs.css", "text/css"),
}
_KIT_DIR = "nogat"
# The base of the document's paths, ``API_PREFIX``, relative to the address the
# document is read at, so that they hold behind a proxy's prefix too (Nogat AGI-6.2).
SERVER_URL = "../v1"
_DESCRIPTION = """\
HTTP API of Archiwista, a local browser of Kartograf data stores (read only
in v0.1). The browser interface uses the same API.

**Paths.** Every path of this document is relative to the base `/api/v1` that
`servers` names, `../v1` from this document's address: `/slots` is served at
`/api/v1/slots`.

**Session.** Exchange a one-time token (`archiwista serve` prints it in the
address fragment; `archiwista token create` issues one for an agent) with
`POST /api/v1/session`; keep the `archiwista_session` cookie and the
answer's `csrf_token`, which only this answer holds. Every other request,
reads included, sends the header `X-Archiwista-CSRF` equal to `csrf_token`.
Without a session every route answers `401 session_required`, without the
header (or with another token) `403 csrf_rejected`. `DELETE /api/v1/session`
ends the session. `GET /api/v1/server` (Nogat's `nogat-server/1`: the version,
the API's base, the interface's address and what this server serves) and
`GET /api/v1/session/methods` answer without a session. This document,
`GET /api/v1/openapi.json`, needs the session's cookie only; the page
`/api/v1/docs/` shows it to a person.

**Identifiers.** Stores are named by their configured id, slots and versions
by their path in the store, projects by their id; only the file card's
`paths` (copy path) and the settings hold absolute paths.

**Lists.** `GET /slots` pages with `limit` (at most 200) and the opaque
`next_cursor`; filters keep the names of the interface's filters, and
unknown parameters are refused. Answers from the index carry `stale` and
`stale_stores`: an unavailable store (a disconnected share) is answered as of
its last complete pass, never as an empty result.

**Background jobs.** `POST /stores/{store}/scan`, `…/footprints` and
`…/link-check` answer `202` with the job and `Location: /api/v1/jobs/{job_id}`;
while another job writes the store's index they answer `409 conflict` naming
it in `job`. `GET /jobs/{job_id}/events` streams the job's `progress`, `notice`
and `state` events as Server-Sent Events (`id` = event number), resumes after
`Last-Event-ID` and ends after the final state. The stream needs the CSRF
header too, so read it with an HTTP client or `fetch`, not `EventSource`.

**Areas.** `POST /areas` keeps an area: GeoJSON in WGS84 as
`application/json`, or a GeoJSON, GeoPackage or zipped Shapefile as the raw
body (at most 50 MB, an archive at most 200 MB unpacked, 100 000 vertices,
read in a process killed after 30 s); its `id` is used by `GET /slots`,
`GET /local-coverage`, which rescans the area's slots first and measures the
share in the planar CRS of each country, and `/availability`: `POST` asks the
source what it has for the area and a product (a report younger than seven
days answers at once with `200`, else the job with `202`; offline `409`), and
`GET` returns the last report without the network.

**Errors** are RFC 9457 problems (`application/problem+json`) with a stable
`code` and a `detail`; see the `ProblemDetails` schema. The texts for a person
(`title`, `detail`, `hint`, the messages of invalid values) are English, and
Polish when the request says `Accept-Language: pl`; `Content-Language` names
the language of the answer. The texts a job or a scan stores while it runs
(notices, a store's status) are Polish.
"""
_TAGS = [
    {
        "name": "health",
        "description": "Versions, producer plugins, index state, what is served.",
    },
    {"name": "stores", "description": "Configured stores and their state."},
    {"name": "catalog", "description": "Products, search, file cards, versions."},
    {"name": "map", "description": "Footprints in a map view and sheet grids."},
    {"name": "areas", "description": "Areas of interest and local coverage."},
    {"name": "availability", "description": "What the source has for an area."},
    {"name": "commands", "description": "Producers' commands: catalog, check, line."},
    {"name": "jobs", "description": "Background jobs and their events (SSE)."},
    {
        "name": "projects",
        "description": "Projects, their pins and status; new projects, tasks, jobs.",
    },
    {"name": "settings", "description": "Settings (changes: administrators)."},
    {"name": "session", "description": "One-time tokens and the session."},
    {"name": "permissions", "description": "Accounts, groups, project access."},
    {"name": "log", "description": "The action log and its export (administrators)."},
]


def operation_id(route: APIRoute) -> str:
    """Name an operation after its route function, e.g. ``list_slots``."""
    return route.name


def install_openapi(app: FastAPI) -> None:
    """Document problems in the application's OpenAPI document (both modes)."""

    def document() -> dict[str, Any]:
        if app.openapi_schema is None:
            app.openapi_schema = openapi_document(app)
        return app.openapi_schema

    app.openapi = document  # type: ignore[method-assign]


def install_docs(app: FastAPI) -> None:
    """Serve the kit's API page and the redirects to it (Nogat AGI-6.12).

    ``/api/v1/docs/``, ``…/nogat-api-docs.js`` and ``…/nogat-api-docs.css``
    answer ``GET`` and ``HEAD`` with the packaged file, read once, under
    ``Cache-Control: no-cache`` and an ``ETag`` (``304`` when it matches).
    ``/api/v1/docs`` answers ``308 docs/`` and the former Swagger UI page
    ``/api/docs`` ``308 v1/docs/``: relative, so they hold under any prefix.
    """
    kit = resources.files("archiwista.api").joinpath(_KIT_DIR)
    for path, (name, media_type) in DOCS_FILES.items():
        app.add_api_route(
            f"{DOCS_PATH}{path}",
            _kit_file(kit.joinpath(name).read_bytes(), media_type),
            methods=["GET", "HEAD"],
            include_in_schema=False,
        )
    for path, target in ((DOCS_PATH, "docs/"), (FORMER_DOCS_PATH, "v1/docs/")):
        app.add_api_route(
            path, _redirect(target), methods=["GET", "HEAD"], include_in_schema=False
        )


def _kit_file(body: bytes, media_type: str) -> Callable[[Request], Awaitable[Response]]:
    etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
    headers = {"cache-control": "no-cache", "etag": etag}

    async def kit_file(request: Request) -> Response:
        if _not_modified(etag, request.headers.get("if-none-match")):
            return Response(status_code=304, headers=headers)
        return Response(body, media_type=media_type, headers=headers)

    return kit_file


def _not_modified(etag: str, if_none_match: str | None) -> bool:
    if if_none_match is None:
        return False
    tags = {tag.strip().removeprefix("W/") for tag in if_none_match.split(",")}
    return "*" in tags or etag in tags


def _redirect(target: str) -> Callable[[], Awaitable[Response]]:
    async def redirect() -> Response:
        return RedirectResponse(target, status_code=308)

    return redirect


def openapi_document(app: FastAPI) -> dict[str, Any]:
    """Return the application's OpenAPI document with problems as errors.

    Responses of ``4xx`` and ``5xx`` are ``application/problem+json``
    (``ProblemDetails``) instead of FastAPI's validation schema; each route
    of a session documents ``401`` and ``403``. ``servers`` holds one relative
    address, ``SERVER_URL``, and the paths go on from it. FastAPI writes the
    session's cookie and its CSRF header as two alternatives; the server asks
    for both, so they are one requirement here.
    """
    document = get_openapi(
        title=app.title,
        version=app.version,
        description=_DESCRIPTION,
        routes=app.routes,
        tags=_TAGS,
    )
    schemas: dict[str, Any] = document.setdefault("components", {}).setdefault(
        "schemas", {}
    )
    schemas.pop("HTTPValidationError", None)
    schemas.pop("ValidationError", None)
    schemas["ProblemDetails"] = ProblemDetails.model_json_schema(
        ref_template="#/components/schemas/{model}"
    )
    document["servers"] = [{"url": SERVER_URL}]
    document["paths"] = {
        path.removeprefix(API_PREFIX): operations
        for path, operations in document["paths"].items()
    }
    for path, operations in document["paths"].items():
        for method, operation in operations.items():
            schemes = [name for one in operation.get("security", []) for name in one]
            operation["security"] = [dict.fromkeys(schemes, [])] if schemes else []
            responses: dict[str, Any] = operation.setdefault("responses", {})
            # FastAPI documents invalid request data as 422; the API answers 400
            # (``validation_error``, ERR §2), documented below. A 422 a route
            # documents itself is a problem of its own (``unsupported``) and stays.
            validation = responses.get("422")
            if validation is not None and PROBLEM_MEDIA_TYPE not in validation.get(
                "content", {}
            ):
                del responses["422"]
                responses.setdefault("400", {})
            wanted = [
                int(status)
                for status, response in responses.items()
                if status.isdigit()
                and int(status) >= 400
                and PROBLEM_MEDIA_TYPE not in response.get("content", {})
            ]
            if (path, method) != SESSION_EXCHANGE:
                wanted.extend((401, 403))
            documented = problem_responses(*wanted)
            for status, response in documented.items():
                key = str(status)
                if PROBLEM_MEDIA_TYPE not in responses.get(key, {}).get("content", {}):
                    responses[key] = response
    return document
