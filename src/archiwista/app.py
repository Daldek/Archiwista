"""FastAPI application: the security of both modes, API routers and interface files.

``create_app`` wraps every request in ``LanguageMiddleware`` (the language of
its texts from ``Accept-Language``), outermost, and ``SecurityMiddleware``
(in team mode TLS and trusted proxies; ``Host``, ``Origin``/``Sec-Fetch-Site``,
session cookie and CSRF token rules, body limits, CSP and other headers),
answers errors with RFC 9457 problems, mounts the routers under ``/api/v1``, the
page's own under ``/api`` (Nogat DEV-15.22)
(with the OpenAPI document, and the kit's API page ``/api/v1/docs/`` in both
modes, Nogat AGI-6.12, the former ``/api/docs`` answering ``308`` to it) and serves
the build-free interface from ``archiwista/web`` (``/``, its Open Graph tags
that name an address filled from Archiwista's entry of ``[nogat] gui``,
Nogat DEV-15.18: ``preview_tags``; the user guide at ``/guide`` and
``/static/…``, revalidated on every use: ``InterfaceFiles``), which needs no
session; the guide's old path ``/instrukcja`` answers ``308`` to it. ``GET``
and ``HEAD /health`` answer uptime monitors without a session (Nogat
AGI-6.11): ``ok`` and the version, never kept, read from nothing of the
server's data; the interface's state stays ``/api/v1/health``.
Routers reach the shared objects through ``request.app.state``: ``settings``
(``SettingsService``), ``transport`` (``Transport``: local or team mode, built
once from the settings the server started with), ``sessions``
(``SessionStore``), ``login_throttle`` (``LoginThrottle``: the wait after
failed sign-ins), ``paths`` (the server's ``AppPaths``) with ``index_path``
(its index), ``authorizer`` (``Authorizer`` over the
state database), ``queries`` (``IndexQueries``), ``registry`` (the producer
plugins), the last three and ``paths`` also as dependencies of
``archiwista.api.dependencies``, ``jobs`` (``JobSupervisor``, ``None``
without background jobs, which leaves out their routes), ``job_streams``
(open job event streams, which the server ends as it stops), ``previews``
(``RenderPool`` with its preview cache, ``None`` without one),
``area_files`` (``AreaFiles``: copies of area files and their reader),
``area_refreshes`` (``AreaRefreshes``: the areas' slots rescanned in the
last minute), ``layer_memo`` (``LayerMemo``: the local layers of the last
answers, for their images), ``file_streams`` (``FileStreams``: the file
downloads each person streams), ``denials`` (``DenialLog``: refusals in the
action log), ``on_redeem`` (told when a one-time token starts a session) and
``gui`` (the GUIs of the deployment, which ``GET /session`` gives the page's
menu „Aplikacje”, A-ADR-054, and whose Archiwista entry ``GET /server``
names). With ``demo`` (the demo mode, A-ADR-073) the application has only the
routes ``archiwista.demo.shown`` lists, over the index of the demo's one set, and
``DemoGate`` stands in the place of ``SecurityMiddleware``.
"""

import asyncio
import functools
import hashlib
import html
import json
import os
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from importlib.metadata import version
from pathlib import Path
from typing import Final

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.types import Scope

from archiwista.api import (
    API_PREFIX,
    OPENAPI_PATH,
    PAGE_PREFIX,
    admin,
    directory,
    health,
    projects,
    session,
    slots,
    stores,
)
from archiwista.api import actions as action_routes
from archiwista.api import areas as area_routes
from archiwista.api import availability as availability_routes
from archiwista.api import commands as command_routes
from archiwista.api import compare as compare_routes
from archiwista.api import feedback as feedback_routes
from archiwista.api import files as file_routes
from archiwista.api import jobs as job_routes
from archiwista.api import layers as layer_routes
from archiwista.api import log as log_routes
from archiwista.api import map as map_routes
from archiwista.api import owndata as owndata_routes
from archiwista.api import preferences as preference_routes
from archiwista.api import previews as preview_routes
from archiwista.api import schedule as schedule_routes
from archiwista.api import server as server_routes
from archiwista.api import sessions as session_list_routes
from archiwista.api import settings as settings_routes
from archiwista.api import stations as station_routes
from archiwista.api.docs import install_docs, install_openapi, operation_id
from archiwista.api.errors import ApiError, DenialLog, install_error_handlers
from archiwista.api.language import LanguageMiddleware
from archiwista.areas import AreaFiles, prune_area_copies
from archiwista.auth import passwords
from archiwista.auth.authorize import Authorizer
from archiwista.auth.throttle import LoginThrottle
from archiwista.config import AppPaths, SettingsService
from archiwista.demo import DemoSite
from archiwista.demo import app as demo_app
from archiwista.index import IndexQueries
from archiwista.jobs import JobSupervisor
from archiwista.jobs.downloads import DownloadScheduler
from archiwista.messages import message
from archiwista.previews.pool import RenderPool
from archiwista.security import (
    ProxyHeaderLog,
    SecurityMiddleware,
    SessionStore,
    TokenKind,
    Transport,
    session_principals,
)
from archiwista.services.files import FileStreams
from archiwista.services.layers import LayerMemo
from archiwista.shared_settings import TOOL
from archiwista.sources.registry import APP_DISTRIBUTION, PluginRegistry
from archiwista.state import StateStore

WEB_DIR = Path(__file__).resolve().parent / "web"
# The user guide for people (Polish, like the interface): a page of its own
# beside the interface, its stylesheet and pictures under /static/guide/.
GUIDE_PATH = "/guide"
GUIDE_PAGE = Path("guide") / "index.html"
# The guide's path before 0.5.1: a permanent alias, never removed (A-ADR-048).
# It answers 308 with the relative ``Location`` "guide", so
# a mount prefix and the query stay and the browser keeps the fragment.
OLD_GUIDE_PATH = "/instrukcja"
# What uptime monitors ask (Nogat AGI-6.11): alive, and which version.
UPTIME_PATH: Final = "/health"

# The start page's social preview (Nogat DEV-15.18, ECO-102): the line of
# index.html the route / replaces with ``preview_tags``, the image's path below
# the GUI's address (Nogat's design/social/archiwista/og-image.png) and its
# English tagline, which the page's description repeats.
PREVIEW_MARKER: Final = "<!-- og:address -->"
PREVIEW_IMAGE: Final = "static/nogat/og-image.png"
PREVIEW_TAGLINE: Final = "Browse and manage Kartograf and Obserwator data stores"


def preview_tags(address: str | None, query: str) -> str:
    """Return the start page's Open Graph tags that name its address (DEV-15.18).

    Parameters
    ----------
    address : str or None
        Archiwista's own entry of ``[nogat] gui``.
    query : str
        The request's query, without ``?``.

    Returns
    -------
    str
        ``og:url`` (the address with the query), ``og:image`` (the address
        joined with ``PREVIEW_IMAGE``), its type, size and alt, each value
        HTML-escaped; ``""`` without an absolute ``http`` or ``https`` address
        (none, or a path on this host), so the page never names an address the
        deployment did not give: the request's ``Host`` is never used.
    """
    if not address or not address.startswith(("http://", "https://")):
        return ""
    base = address if address.endswith("/") else f"{address}/"
    tags = (
        ("og:url", f"{base}?{query}" if query else base),
        ("og:image", f"{base}{PREVIEW_IMAGE}"),
        ("og:image:type", "image/png"),
        ("og:image:width", "1200"),
        ("og:image:height", "630"),
        ("og:image:alt", f"Archiwista, Nogat ecosystem: {PREVIEW_TAGLINE}"),
    )
    return "\n".join(
        f'<meta property="{name}" content="{html.escape(value)}">'
        for name, value in tags
    )


class InterfaceFiles(StaticFiles):
    """Interface files the browser revalidates on every use.

    Every answer, ``304`` included, carries ``Cache-Control: no-cache``: a
    browser asks again with the ``ETag`` before reusing a file (``304`` when
    unchanged), so after an upgrade it never keeps the ES modules or page of
    the previous version by heuristic freshness.
    """

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        """Answer a file (or ``304``) that must be revalidated before reuse."""
        response = super().file_response(full_path, stat_result, scope, status_code)
        response.headers["cache-control"] = "no-cache"
        return response


def create_app(
    *,
    port: int,
    settings: SettingsService,
    paths: AppPaths,
    state: StateStore,
    registry: PluginRegistry,
    sessions: SessionStore | None = None,
    login_throttle: LoginThrottle | None = None,
    web_dir: Path = WEB_DIR,
    jobs: JobSupervisor | None = None,
    previews: RenderPool | None = None,
    on_redeem: Callable[[TokenKind], None] | None = None,
    gui: Mapping[str, str] | None = None,
    downloads: DownloadScheduler | None = None,
    demo: DemoSite | None = None,
) -> FastAPI:
    """Build the Archiwista application for one server.

    Parameters
    ----------
    port : int
        Port the server listens on; in local mode ``Host`` must name it.
    settings : SettingsService
        Settings in effect; each response's CSP follows their current value.
        Their table ``[team]`` gives the transport (``app.state.transport``):
        local mode, or team mode with its origin, TLS and trusted proxies.
    paths : AppPaths
        The server's directories: the index (catalog, projects, hashes of
        one-time session tokens) in the local state, the copies of uploaded
        area files (``AppPaths.areas_dir``; those older than 7 days are
        deleted at start-up, ``app.state.area_files``), and the directories
        no project's data folder may overlap (``AppPaths.own_dirs``).
    state : StateStore
        State database: accounts, groups and project access (A-ADR-029).
    registry : PluginRegistry
        Producer plugins: their states, and adapters for requests needing a
        producer (project status, sheet grids, areas in another CRS).
    sessions : SessionStore or None, optional
        Live sessions; a new, empty store with the limits of the mode when
        omitted.
    login_throttle : LoginThrottle or None, optional
        The wait after failed sign-ins; a new one when omitted.
    web_dir : Path, optional
        Interface files: ``index.html`` at ``/``, ``guide/index.html`` at
        ``/guide`` and every file under ``/static/``.
    jobs : JobSupervisor or None, optional
        The started supervisor of background jobs (``app.state.jobs``);
        without it the routes of jobs are left out.
    previews : RenderPool or None, optional
        The started render pool with its preview cache
        (``app.state.previews``); the server closes both.
    on_redeem : Callable[[TokenKind], None] or None, optional
        Called with the token's kind after a one-time token starts a session,
        e.g. ``archiwista serve`` deleting the browser's launch file.
    gui : Mapping of str to str or None, optional
        The GUIs of the deployment by registry name (``[nogat.gui]`` of
        ``nogat.toml``), read once like ``[team]``: ``GET /session`` gives
        them to the interface's menu „Aplikacje”, and Archiwista's own entry
        fills the start page's ``og:url`` and ``og:image``
        (``preview_tags``); none when omitted.
    downloads : DownloadScheduler or None, optional
        The started scheduler of the schedule's downloads
        (``app.state.download_scheduler``): ``GET /schedule`` shows which
        entries wait and which runs it could not start; none when omitted.
    demo : DemoSite or None, optional
        The set a server in demo mode shows (``app.state.demo``); the normal
        mode when omitted.

    Returns
    -------
    FastAPI
        The application, ready for Uvicorn or a test client.
    """
    index_path = paths.index_file if demo is None else demo.index_file
    queries = IndexQueries(index_path)
    # The table [team] is read once: changing it needs a restart (ADR-046).
    transport = Transport.of(settings.get(), port)
    if sessions is None:
        sessions = SessionStore(team=transport.team)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if demo is None:
            prune_area_copies(paths.areas_dir)
        if transport.team and demo is None:
            # An unknown account's first sign-in costs no hash besides its
            # verification (ADR-046 decision 5).
            await asyncio.to_thread(passwords.prepare_stand_in)
        yield
        queries.close()

    app = FastAPI(
        title="Archiwista",
        version=version(APP_DISTRIBUTION),
        openapi_url=OPENAPI_PATH if demo is None else None,
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
        generate_unique_id_function=operation_id,
    )
    app.state.settings = settings
    app.state.transport = transport
    app.state.sessions = sessions
    app.state.login_throttle = login_throttle or LoginThrottle()
    app.state.paths = paths
    app.state.index_path = index_path
    authorizer = Authorizer if demo is None else demo_app.DemoAuthorizer
    app.state.authorizer = authorizer(state, settings.get)
    app.state.demo = demo
    # Who sessions act as now: the middleware's check and the session routes.
    app.state.principals = session_principals(state, index_path)
    app.state.queries = queries
    app.state.jobs = jobs
    app.state.download_scheduler = downloads
    app.state.previews = previews
    app.state.job_streams = job_routes.JobStreams()
    app.state.registry = registry
    app.state.area_files = AreaFiles(paths.areas_dir)
    app.state.on_redeem = on_redeem
    app.state.gui = dict(gui or {})
    app.state.area_refreshes = area_routes.AreaRefreshes(rescans=demo is None)
    app.state.layer_memo = LayerMemo()
    app.state.file_streams = FileStreams()
    app.state.denials = DenialLog(state)
    install_error_handlers(app)
    # In demo mode a router gives only the routes the demo's list names.
    include = (
        app.include_router
        if demo is None
        else functools.partial(demo_app.include_shown, app)
    )
    include(server_routes.router, prefix=API_PREFIX)
    include(session.router, prefix=API_PREFIX)
    include(session_list_routes.router, prefix=API_PREFIX)
    include(admin.router, prefix=API_PREFIX)
    include(directory.router, prefix=API_PREFIX)
    include(health.router, prefix=API_PREFIX)
    include(stores.router, prefix=API_PREFIX)
    include(preview_routes.router, prefix=API_PREFIX)
    include(file_routes.router, prefix=API_PREFIX)
    include(slots.router, prefix=API_PREFIX)
    include(map_routes.router, prefix=API_PREFIX)
    include(station_routes.router, prefix=API_PREFIX)
    include(projects.router, prefix=API_PREFIX)
    include(settings_routes.router, prefix=API_PREFIX)
    include(preference_routes.router, prefix=API_PREFIX)
    include(log_routes.router, prefix=API_PREFIX)
    include(area_routes.router, prefix=API_PREFIX)
    include(availability_routes.router, prefix=API_PREFIX)
    include(compare_routes.router, prefix=API_PREFIX)
    include(command_routes.router, prefix=API_PREFIX)
    include(layer_routes.router, prefix=API_PREFIX)
    include(owndata_routes.router, prefix=API_PREFIX)
    include(feedback_routes.router, prefix=PAGE_PREFIX)
    include(preview_routes.tile_router, prefix=PAGE_PREFIX)
    include(layer_routes.tile_router, prefix=PAGE_PREFIX)
    include(owndata_routes.tile_router, prefix=PAGE_PREFIX)
    if jobs is not None:
        include(job_routes.router, prefix=API_PREFIX)
        include(owndata_routes.job_router, prefix=API_PREFIX)
        include(availability_routes.job_router, prefix=API_PREFIX)
        include(projects.job_router, prefix=API_PREFIX)
        include(action_routes.router, prefix=API_PREFIX)
        include(schedule_routes.router, prefix=API_PREFIX)
        include(preview_routes.job_router, prefix=API_PREFIX)
    if demo is None:
        install_openapi(app)
        install_docs(app)
    else:
        include(demo_app.router, prefix=API_PREFIX)

    uptime_body = json.dumps(
        {"status": "ok", "app": TOOL, "version": app.version}
    ).encode()
    index_page = web_dir / "index.html"
    guide_page = web_dir / GUIDE_PAGE
    interface_files = InterfaceFiles(directory=web_dir)

    def page(file: Path, request: Request) -> Response:
        if not file.is_file():
            raise ApiError("not_found", message("api.interface_missing"))
        return interface_files.file_response(file, file.stat(), request.scope)

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    def interface(request: Request) -> Response:
        # The page with its address tags, revalidated like every interface file:
        # the ETag is the filled page's, so a changed query or file gives another.
        if not index_page.is_file():
            raise ApiError("not_found", message("api.interface_missing"))
        tags = preview_tags(app.state.gui.get(TOOL), request.url.query)
        body = index_page.read_bytes().replace(
            PREVIEW_MARKER.encode(), tags.encode("utf-8"), 1
        )
        digest = hashlib.sha256(body).hexdigest()[:32]
        headers = {"cache-control": "no-cache", "etag": f'"{digest}"'}
        if interface_files.is_not_modified(Headers(headers), request.headers):
            return Response(status_code=304, headers=headers)
        return HTMLResponse(body, headers=headers)

    @app.api_route(GUIDE_PATH, methods=["GET", "HEAD"], include_in_schema=False)
    def guide(request: Request) -> Response:
        return page(guide_page, request)

    @app.api_route(OLD_GUIDE_PATH, methods=["GET", "HEAD"], include_in_schema=False)
    def old_guide(request: Request) -> Response:
        query = request.url.query
        target = GUIDE_PATH.removeprefix("/")
        if query:
            target = f"{target}?{query}"
        return RedirectResponse(target, status_code=308)

    @app.api_route(UPTIME_PATH, methods=["GET", "HEAD"], include_in_schema=False)
    async def uptime() -> Response:
        # Monitors check this alone: no session, no index, store or producer.
        return Response(
            uptime_body,
            media_type="application/json",
            headers={"cache-control": "no-store"},
        )

    app.mount("/static", interface_files, name="static")
    if demo is not None:
        app.add_middleware(
            demo_app.DemoGate, transport=transport, settings=settings.get
        )
        app.add_middleware(LanguageMiddleware)
        return app
    app.add_middleware(
        SecurityMiddleware,
        transport=transport,
        sessions=sessions,
        settings=settings.get,
        principals=app.state.principals,
        proxy_log=ProxyHeaderLog(state),
        denials=app.state.denials,
    )
    app.add_middleware(LanguageMiddleware)
    return app
