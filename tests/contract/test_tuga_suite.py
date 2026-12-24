"""Archiwista's server against Tuga's conformance suite (Nogat AGI §6, AGI-6.13).

The suite was written for a server whose clients hold a front key. Archiwista has
none: a session signs a client in (A-ADR-046), so here the suite's key stands for
an administrator's session, and the cases about front keys and their limits are left
out by name, each with its reason.
"""

from collections.abc import Awaitable, Callable, MutableMapping
from pathlib import Path
from typing import Any

from tuga.testing import Server, assert_conforms

from archiwista.auth import LOCAL_OWNER
from archiwista.security import CSRF_HEADER
from tests.fixtures.api_session import PORT, Caller, running_api
from tests.fixtures.local_server import local_paths

type Scope = MutableMapping[str, Any]
type Channel = Callable[..., Awaitable[Any]]

NO_KEY = "no front key: a session signs a client in (A-ADR-046)"
NO_LIMIT = "no request limit: every route but the sign-in needs a session"
LEFT_OUT = {
    "openapi": "the document's server is the root and its paths repeat /api/v1",
    "server_names_no_gui": "Archiwista serves its own page, which its entry names",
    "key_missing": NO_KEY,
    "key_wrong": NO_KEY,
    "key_rotation": NO_KEY,
    "cross_site_write": "a write from another site has the reason `csrf_rejected`",
    "content_type": "a write needs the CSRF header, which no other page can send",
    "request_limit": NO_LIMIT,
    "forwarded_for": NO_LIMIT,
}


def _signed_in(app: Any, caller: Caller) -> Callable[[Scope, Channel, Channel], Any]:
    """Return ``app`` for the suite: its key is ``caller``'s session.

    The suite asks at a host without a port; the name of this computer and a request
    with the key get the address the server knows, any other name stays.
    """
    own = f"localhost:{PORT}".encode()

    async def asgi(scope: Scope, receive: Channel, send: Channel) -> None:
        if scope["type"] != "http":
            return  # The fixture runs the application's lifespan.
        headers = dict(scope["headers"])
        if headers.pop(b"authorization", None) is not None:
            headers[b"host"] = own
            headers[b"cookie"] = f"{caller.cookie}={caller.session_id}".encode()
            headers[CSRF_HEADER.lower().encode()] = caller.csrf.encode()
        elif headers.get(b"host") == b"localhost":
            headers[b"host"] = own
        await app({**scope, "headers": list(headers.items())}, receive, send)

    return asgi


def test_the_server_conforms_to_the_suite(tmp_path: Path) -> None:
    """Every case that holds for a server with sessions passes."""
    with running_api(local_paths(tmp_path)) as api:
        app = _signed_in(api.client.app, api.session(LOCAL_OWNER))
        report = assert_conforms(
            Server(app=app, local=app, keys=("a" * 64, "b" * 64), skip=LEFT_OUT)
        )

    passed = {r.case for r in report.results if r.outcome == "passed"}
    assert passed == {
        "server_document",
        "page_routes",
        "unknown_path",
        "health",
        "foreign_host",
        "health_unlimited",
        "no_key_in_logs",
    }
