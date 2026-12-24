"""The application of the demo mode, built from the list of ``archiwista.demo.shown``.

``include_shown`` gives the application only the listed routes of a router, each
refusing a query parameter that is not listed and answering its listed fields.
``DemoGate`` stands where the normal mode has its session check: it holds the rules of
a request that need no session (how it came, ``Host``, ``Origin``, the security
headers), refuses whatever the list does not name before a route sees it, gives every
visitor the same principal, which may only look, and replaces every error with a
problem whose texts are the demo's own: an error of the normal mode may name a path.
Nothing here writes the state database or the action log.
"""

import json
from collections.abc import Callable, MutableMapping
from datetime import UTC, datetime
from typing import Any, Final

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.routing import APIRoute
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from archiwista._errors import BY_CODE
from archiwista.api.errors import ApiError, problem_response
from archiwista.auth import (
    ALL_PROJECTS,
    Principal,
    ProjectVisibility,
    WritableProjects,
)
from archiwista.auth.authorize import Action, Authorizer
from archiwista.config import AppSettings
from archiwista.demo import DemoSite
from archiwista.demo.notice import read_notice
from archiwista.demo.shown import SHOWN, answers, shown_part
from archiwista.error_document import Problem
from archiwista.messages import message
from archiwista.security import (
    Session,
    Transport,
    request_rejection,
    security_headers,
    transport_rejection,
)

# No account can have this id: an account's holds no space.
VISITOR: Final = Principal(
    id="demo visitor", kind="user", roles=frozenset(), groups=frozenset()
)
_START: Final = datetime.fromtimestamp(0, UTC)
# What the routes ask for; no cookie or token leads to it.
_VISIT: Final = Session(
    principal_id=VISITOR.id,
    kind=VISITOR.kind,
    label="demo",
    csrf_token="",
    created_at=_START,
    expires_at=datetime.max.replace(tzinfo=UTC),
    issued_at=_START,
    method="startup",
)
_HEADERS: Final = frozenset(
    {
        b"accept-ranges",
        b"cache-control",
        b"content-language",
        b"content-length",
        b"content-range",
        b"content-type",
        b"etag",
        b"last-modified",
        b"location",
        b"retry-after",
        b"vary",
    }
)
"""The headers of an answer the demo passes on; its own security headers follow."""

router = APIRouter(prefix="/session", include_in_schema=False)


@router.get("/methods")
def sign_in_methods() -> dict[str, object]:
    """Tell the page that there is nothing to sign in to."""
    return {"mode": "demo", "password": False, "proxy": False}


@router.get("")
def visit(request: Request) -> dict[str, object]:
    """Return the session every visitor has: the page's own shape, no rights.

    With the notice as its file holds it now: the page opens every visit with it.
    """
    site: DemoSite = request.app.state.demo
    return {
        "actor": "demo",
        "demo": {
            "project": site.project,
            "set": site.set_name,
            "notice": read_notice(site.notice),
        },
        "expires_at": None,
        "groups": [],
        "gui": request.app.state.gui,
        "kind": "user",
        "label": "demo",
        "method": None,
        "name": "demo",
        "password_change_required": False,
        "roles": [],
        "store_write": False,
        "team": False,
    }


class DemoAuthorizer(Authorizer):
    """A visitor sees the one project of the demo's index and changes nothing."""

    def can(
        self, principal: Principal, action: Action, resource: str | None = None
    ) -> bool:
        """Allow a look at the project only."""
        return action == "project.view"

    def visible_projects(self, principal: Principal) -> ProjectVisibility:
        """Return every project: the demo's index holds one."""
        return ALL_PROJECTS

    def writable_projects(self, principal: Principal) -> WritableProjects:
        """Return that no project may be changed."""
        return lambda key: False


class _Route(APIRoute):
    """A route that takes its listed parameters and answers its listed fields."""

    def get_route_handler(self) -> Callable[[Request], Any]:
        answer = super().get_route_handler()
        shown = SHOWN[self.path]

        async def handler(request: Request) -> Response:
            unknown = sorted(set(request.query_params) - shown.query)
            if unknown:
                raise ApiError(
                    "validation_error", message("demo.query"), reason="not_in_demo"
                )
            response: Response = await answer(request)
            if shown.fields is None or response.status_code != 200:
                return response
            return JSONResponse(
                shown_part(json.loads(bytes(response.body)), shown.fields)
            )

        return handler


def include_shown(app: FastAPI, source: APIRouter, *, prefix: str = "") -> None:
    """Give the demo the listed routes of a router, and no others.

    Parameters
    ----------
    app : FastAPI
        The application of the demo.
    source : APIRouter
        A router of the normal mode, or the demo's own ``router``.
    prefix : str, optional
        Where the normal mode includes it.
    """
    for route in source.routes:
        if not isinstance(route, APIRoute) or "GET" not in (route.methods or ()):
            continue
        path = f"{prefix}{route.path}"
        shown = SHOWN.get(path)
        if shown is None or shown.page or shown.own != (source is router):
            continue
        app.router.add_api_route(
            path,
            route.endpoint,
            methods=["GET"],
            response_model=route.response_model,
            response_class=route.response_class,
            dependencies=route.dependencies,
            include_in_schema=False,
            name=route.name,
            route_class_override=_Route,
        )


class DemoGate:
    """Let the listed reads through, as the visitor; answer the rest and errors itself.

    Parameters
    ----------
    app : ASGIApp
        The wrapped application.
    transport : Transport
        The address the demo answers at, and the trusted proxies.
    settings : Callable[[], AppSettings]
        Current settings (for the CSP of each response).
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        transport: Transport,
        settings: Callable[[], AppSettings],
    ) -> None:
        self.app = app
        self._transport = transport
        self._settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Check a request; the lifespan passes unchanged, a WebSocket is refused."""
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        if scope["type"] != "http":
            await send({"type": "websocket.close", "code": 1008})
            return
        own = [
            (name.encode(), value.encode())
            for name, value in security_headers(
                scope["path"], self._settings(), self._transport
            )
        ]
        failed: bytearray | None = None
        status = 0
        retry: str | None = None

        async def shown(message: Message) -> None:
            nonlocal failed, status, retry
            if message["type"] == "http.response.start":
                headers = [
                    (name, value)
                    for name, value in message["headers"]
                    if name.lower() in _HEADERS
                ]
                if message["status"] >= 400:
                    status = message["status"]
                    failed = bytearray()
                    retry = next(
                        (v.decode() for n, v in headers if n == b"retry-after"), None
                    )
                    return
                message = {**message, "headers": [*headers, *own]}
            elif failed is not None and message["type"] == "http.response.body":
                failed += message.get("body", b"")
                if not message.get("more_body", False):
                    problem = _problem(status, bytes(failed))
                    failed = None
                    await self._refuse(problem, scope, receive, answer, retry=retry)
                return
            await send(message)

        async def answer(message: Message) -> None:
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message["headers"], *own]}
            await send(message)

        problem = self._refusal(scope)
        if problem is not None:
            await self._refuse(problem, scope, receive, answer)
            return
        state: MutableMapping[str, Any] = scope.setdefault("state", {})
        state["client"] = None
        state["session"] = _VISIT
        state["principal"] = VISITOR
        await self.app(scope, receive, shown)

    def _refusal(self, scope: Scope) -> Problem | None:
        """Return why the demo does not take a request, or ``None``."""
        method, path = scope["method"], scope["path"]
        rejection = transport_rejection(scope, self._transport) or request_rejection(
            HTTPConnection(scope), method, path, self._transport
        )
        if rejection is not None:
            return rejection.problem()
        if answers(method, path):
            return None
        if method in ("GET", "HEAD"):
            return Problem(
                "not_found",
                message("demo.not_shown"),
                details={"reason": "not_in_demo"},
            )
        return Problem(
            "forbidden",
            message("demo.read_only"),
            details={"reason": "demo_read_only"},
        )

    async def _refuse(
        self,
        problem: Problem,
        scope: Scope,
        receive: Receive,
        send: Send,
        *,
        retry: str | None = None,
    ) -> None:
        headers = None if retry is None else {"Retry-After": retry}
        response = problem_response(problem, Request(scope), headers=headers)
        await response(scope, receive, send)


def _problem(status: int, body: bytes) -> Problem:
    """Return the demo's own problem for an error: its code, none of its texts."""
    try:
        code = json.loads(body)["code"]
    except (ValueError, KeyError, TypeError):
        code = "internal_error"
    if code not in BY_CODE:
        code = "internal_error"
    if status == 404:
        text = message("demo.not_shown")
    elif status in (400, 422):
        text = message("demo.query")
    elif status == 429:
        text = message("demo.busy")
    else:
        text = message("demo.unavailable")
    return Problem(code, text)
