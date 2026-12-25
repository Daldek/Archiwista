"""``archiwista serve`` and ``archiwista token create``: the server and its tokens.

``serve`` first refuses SQLite files on an SMB mount where SQLite cannot write
(``local_state.share_problems``, A-ADR-067), then checks where it may listen
(``team_refusal``): in local mode only on ``127.0.0.1``; in team mode (the
table ``[team]``, ADR-046) on an IP address of this computer with TLS in the
server, or behind trusted reverse proxies on a specific address. Team mode
also needs an administrator who can sign in (``admin_refusal``). It then
binds the port and, in local mode, issues the one-time startup token and
optionally opens
``http://127.0.0.1:<port>/#token=…`` in the browser; in team mode it issues no
token and opens no browser. On a terminal it prints that address, or the
team's ``origin``; anywhere else (a service manager, whose journal keeps
standard output) it prints nothing. It serves until Ctrl+C or SIGTERM (a
service manager's stop). The browser gets the address through a private file
(``LaunchFile``), never on its command line, which other accounts of the
computer can read. It serves at most ``LIMIT_CONCURRENCY`` connections at
once.

The server keeps Nogat's logs (DEV-12.4 to DEV-12.9, A-ADR-057) in
``AppPaths.logs_dir`` (``<state_dir>/archiwista/logs``) with
``archiwista.logs.server_logging``: ``AccessLog``, outside every middleware of
the application, writes one access record per request (no client address,
the values of credentials and personal parameters dropped from the query,
the interface's files and map tiles answered below 400 left out:
``ACCESS_QUIET``); warnings and errors of every logger become app records; the
lifecycle records ``start``, with the origin alone (never the token nor the
address that carries it), and ``stop`` frame serving; standard error gets
only the lifecycle records and the errors reduced to their type. Uvicorn runs
with ``log_config=None`` and ``access_log=False``. While it serves, background
jobs run under its ``JobSupervisor`` (the jobs people start go to the action
log), the ``ScanScheduler`` scans the stores, prunes the action log and
writes the daily copy of the state database (``StateBackups``, A-ADR-067), the
``DownloadScheduler`` starts the schedule's downloads and ``ScheduleAlerts``
runs the alert's command when one goes wrong (A-ADR-065), and the
``RenderPool`` renders previews into the preview cache (reconciled at the
start); the job and render processes write their warnings and errors to the
same logs.
Stopping ends the open job event streams first (they would hold it until their
jobs end), waits at most ``REQUEST_STOP_TIMEOUT_S`` for the other requests,
then interrupts running jobs and ends the render processes. ``token`` prints
the one-time address of an agent's session, or ends every agent session
(``--revoke-all``).

With the table ``[demo]`` (A-ADR-073) ``serve`` shows one closed set to anyone
instead (``_serve_demo``): it copies the set out of the index as the last scan left
it and runs neither scheduler nor jobs, issues no token and asks for no administrator;
where it may listen is as above.
"""

import asyncio
import contextlib
import html
import ipaddress
import json
import os
import secrets
import signal
import socket
import sqlite3
import ssl
import threading
import webbrowser
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import FrameType
from typing import TextIO

import uvicorn
from starlette.types import ASGIApp

from archiwista.api.models_schedule import alert_summary
from archiwista.api.session import OneTimeToken
from archiwista.app import create_app
from archiwista.auth import ALL_PROJECTS, LOCAL_OWNER
from archiwista.auth.authorize import Authorizer, principal_for
from archiwista.auth.passwords import sign_in_administrators
from archiwista.config import (
    MOUNTINFO_PATH,
    AppPaths,
    AppSettings,
    ConfigStore,
    SettingsService,
    SettingsValidationError,
)
from archiwista.default_store import open_settings
from archiwista.demo import DemoSite
from archiwista.demo.notice import DemoNoticeError, read_notice
from archiwista.error_document import (
    describe,
    exception_problem,
    fail,
    refuse,
)
from archiwista.errors import NotFoundError, StateError
from archiwista.index import IndexQueries
from archiwista.index.demo import DemoSetError, build_demo_index
from archiwista.index.projects import learn_projects
from archiwista.index.schema import IndexUnsupportedError, initialize
from archiwista.jobs import JobSupervisor, ScanScheduler
from archiwista.jobs.alerts import ScheduleAlerts
from archiwista.jobs.downloads import DownloadScheduler
from archiwista.jobs.protocol import STOP_TIMEOUT_S
from archiwista.local_state import share_problems
from archiwista.logs import server_log, server_logging
from archiwista.messages import message, with_detail
from archiwista.nogat_logging import AccessLog
from archiwista.paths import private_directory
from archiwista.previews.cache import PreviewCache
from archiwista.previews.pool import RenderBudget, RenderPool, default_render_workers
from archiwista.security import (
    AGENT_SESSION_MAX_AGE,
    LOOPBACK_HOST,
    TOKEN_TTL,
    TokenKind,
    Transport,
    fragment_url,
    issue_one_time_token,
    revoke_agent_sessions,
    tls_context,
    tls_problem,
)
from archiwista.sources.registry import PluginRegistry
from archiwista.state import StateStore, UserRecord
from archiwista.state.backup import StateBackups

# Connections and tasks served at once; more are answered ``503``.
LIMIT_CONCURRENCY = 100
REQUEST_STOP_TIMEOUT_S = int(STOP_TIMEOUT_S) + 5
"""How long a stop waits for the requests under way before it ends them.

A download may take hours: it is cut, and ``Range`` resumes it. Longer than a job may
take to stop, so a request that waits for one gets its answer. The running jobs are
stopped after that, and both fit in the 90 s systemd gives a unit to stop.
"""
ACCESS_QUIET = r"^/static/|/tiles/\d+/\d+/\d+\.png$"
"""The requests the access log leaves out when answered below 400 (DEV-12.5).

The interface's files (``/static/…``) and the map tiles of the previews and
the layers (``…/tiles/{z}/{x}/{y}.png``): the same for every client and
fetched by the hundred; ``/``, ``/guide`` (and its old path ``/instrukcja``)
and every API request are logged.
"""

DEMO_RENDER_WORKERS = 1
DEMO_RENDERS = 600
DEMO_RENDER_WINDOW_S = 600.0
"""What a demo may render, all its visitors together: one process at a time, and at most
so many images within the window that the preview cache does not hold yet."""


@dataclass(frozen=True, slots=True)
class Refusal:
    """Why ``archiwista serve`` does not start on an address (exit 2).

    Parameters
    ----------
    reason : str
        ``details.reason`` of the ``validation_error``.
    text : str
        What is wrong, a catalog message.
    hint : str
        How to fix it, a catalog message.
    """

    reason: str
    text: str
    hint: str


def team_refusal(settings: AppSettings, host: str) -> Refusal | None:
    """Return why the server may not listen on ``host``, or ``None`` (ADR-046).

    Local mode listens on ``127.0.0.1`` only (``host_refused``). Team mode
    listens on an IP address of this computer (``host_refused`` for a name),
    with TLS in the server, whose files must load as a pair
    (``tls_unusable``), or else behind trusted proxies (``tls_required``
    without them): then on a specific address (``proxy_bind_wildcard``),
    and on a loopback one when every trusted proxy is one
    (``proxy_bind_not_loopback``). Nothing is bound.

    Parameters
    ----------
    settings : AppSettings
        Settings with the table ``[team]``.
    host : str
        The address of ``--host``.
    """
    team = settings.team
    if not team.enabled:
        if host == LOOPBACK_HOST:
            return None
        text = message("serve.host_refused", host=host, loopback=LOOPBACK_HOST)
        return Refusal("host_refused", text, message("serve.hint_host_refused"))
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        text = message("serve.host_not_address", host=host)
        return Refusal("host_refused", text, message("serve.hint_host_address"))
    if team.tls_cert is not None and team.tls_key is not None:
        problem = tls_problem(team.tls_cert, team.tls_key)
        if problem is None:
            return None
        files = message("serve.tls_unusable", cert=team.tls_cert, key=team.tls_key)
        unusable = with_detail(files, problem)
        return Refusal("tls_unusable", unusable, message("serve.hint_tls_unusable"))
    networks = team.trusted_networks()
    if not networks:
        text = message("serve.tls_required")
        return Refusal("tls_required", text, message("serve.hint_tls_required"))
    if address.is_unspecified:
        text = message("serve.proxy_bind_wildcard", host=host)
        hint = message("serve.hint_proxy_bind_wildcard")
        return Refusal("proxy_bind_wildcard", text, hint)
    if all(network.is_loopback for network in networks) and not address.is_loopback:
        text = message("serve.proxy_bind_not_loopback", host=host)
        hint = message("serve.hint_proxy_bind_not_loopback")
        return Refusal("proxy_bind_not_loopback", text, hint)
    return None


def admin_refusal(settings: AppSettings, users: Iterable[UserRecord]) -> Refusal | None:
    """Return ``team_no_admin`` when team mode has no administrator to sign in.

    Team mode needs an enabled account with the role ``admin`` that can sign
    in: with a password that has not expired, or through the reverse proxy
    when ``proxy_user_header`` is set (``sign_in_administrators``). Otherwise
    nobody could manage the team, and nobody could create the first
    administrator from the network (ADR-046 decisions 2 and 4).

    Parameters
    ----------
    settings : AppSettings
        Settings with the table ``[team]``; local mode refuses nothing here.
    users : Iterable[UserRecord]
        Every account of the state database.
    """
    team = settings.team
    proxy = team.proxy_user_header is not None
    if not team.enabled or sign_in_administrators(users, proxy=proxy):
        return None
    text = message("serve.team_no_admin")
    return Refusal("team_no_admin", text, message("serve.hint_team_no_admin"))


def _refused(refusal: Refusal, err: TextIO) -> int:
    """Print a refusal to start as a ``validation_error``; return its exit code."""
    return fail(
        err, "validation_error", refusal.text, reason=refusal.reason, hint=refusal.hint
    )


def bind_address(host: str, port: int) -> socket.socket:
    """Listen on ``host:<port>``, an IPv4 or IPv6 address; ``0`` picks a port.

    Raises
    ------
    OSError
        If the port is taken or not allowed, or the address is not one of
        this computer.
    """
    version = ipaddress.ip_address(host).version
    family = socket.AF_INET6 if version == 6 else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        if os.name == "posix":
            # Restart at once even with connections of a stopped server in
            # TIME_WAIT (on Windows this option would allow port sharing).
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        sock.listen()
    except BaseException:
        sock.close()
        raise
    return sock


def _listening(host: str, port: int) -> str:
    """Return ``host:port`` as an address is written (IPv6 in brackets)."""
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


class _Uvicorn(uvicorn.Server):
    """Uvicorn calling ``on_stop`` before it waits for open connections.

    Its connections send at once: each turns Nagle's algorithm off
    (``_sending_at_once``).
    """

    def __init__(self, config: uvicorn.Config, on_stop: Callable[[], None]) -> None:
        super().__init__(config)
        self._on_stop = on_stop

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        """Start as Uvicorn does, on connections that send at once."""
        protocol = self.config.http_protocol_class
        self.config.http_protocol_class = _sending_at_once(protocol)
        await super().startup(sockets=sockets)

    async def shutdown(self, sockets: list[socket.socket] | None = None) -> None:
        """Call ``on_stop``, then shut down as Uvicorn does.

        A connection whose request Uvicorn ended at ``REQUEST_STOP_TIMEOUT_S`` is
        closed here: its client learns at once that the answer is cut, not when the
        process ends after the jobs have stopped.
        """
        self._on_stop()
        await super().shutdown(sockets=sockets)
        for connection in list(self.server_state.connections):
            if connection.transport is not None:
                connection.transport.abort()
        await asyncio.sleep(0)  # ``abort`` closes the socket in the next turn


def _sending_at_once(protocol: type[asyncio.Protocol]) -> type[asyncio.Protocol]:
    """Return Uvicorn's HTTP ``protocol`` turning Nagle's algorithm off.

    With Nagle's algorithm on, a response written in parts on a kept-alive
    connection waits for the client's delayed acknowledgement: about 40 ms
    added to each request. ``TCP_NODELAY`` is not inherited from the listening
    socket, and asyncio sets it only on an accepted socket that reports
    ``IPPROTO_TCP``, which one accepted on macOS does not (it reports ``0``);
    so each connection sets it itself, over TLS on the socket beneath.
    """

    class SendingAtOnce(protocol):  # type: ignore[misc,valid-type]
        def connection_made(self, transport: asyncio.BaseTransport) -> None:
            raw = transport.get_extra_info("socket")
            if raw is not None and raw.family in (socket.AF_INET, socket.AF_INET6):
                # A connection the client already reset fails here; it ends anyway.
                with contextlib.suppress(OSError):
                    raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            super().connection_made(transport)

    return SendingAtOnce


class LaunchFile:
    """The startup address in a private file that the browser opens.

    A browser started with the address keeps it on its command line, which
    other accounts of the computer can read (``/proc/<pid>/cmdline``), and
    whoever uses the one-time token first gets the owner's session. The
    browser therefore opens ``<directory>/open-<random>.html`` instead,
    readable by the owner only, which redirects to the address (as Jupyter
    does). Thread-safe.

    Parameters
    ----------
    directory : Path
        The private data directory (``AppPaths.data_dir``).
    """

    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self._path: Path | None = None
        self._lock = threading.Lock()

    @property
    def path(self) -> Path | None:
        """The file while it exists."""
        return self._path

    def write(self, url: str) -> Path:
        """Write the file redirecting to ``url`` (mode ``0600``) and return it."""
        address = html.escape(url, quote=True)
        page = (
            '<!doctype html>\n<html lang="pl">\n<head>\n<meta charset="utf-8">\n'
            f'<meta http-equiv="refresh" content="0;url={address}">\n'
            "<title>Archiwista</title>\n</head>\n"
            f'<body><p><a href="{address}">{message("serve.launch_link")}</a></p>'
            "</body>\n</html>\n"
        )
        with self._lock:
            self._remove()
            private_directory(self._directory)
            path = self._directory / f"open-{secrets.token_hex(8)}.html"
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                file.write(page)
            self._path = path
        return path

    def remove(self) -> None:
        """Delete the file (its token is used or expired, or the server stops)."""
        with self._lock:
            self._remove()

    def _remove(self) -> None:
        if self._path is not None:
            self._path.unlink(missing_ok=True)
            self._path = None


class AppServer:
    """The application on a listening socket, ready to serve.

    Parameters
    ----------
    sock : socket.socket
        Socket from ``bind_address``; the server closes it when it stops.
    app : ASGIApp
        The application, in ``serve_main`` wrapped in the access log
        (``AccessLog``).
    url : str
        One-time address of the first session in local mode; the team's
        ``origin`` in team mode.
    launch : LaunchFile or None
        Where ``open_in_browser`` puts the address for the browser; ``None``
        in team mode, which opens no browser.
    on_stop : Callable[[], None]
        Called as the server starts to stop, before it waits for open
        connections; ends the application's long-lived responses (event
        streams).
    tls : tuple[Path, Path] or None, optional
        The certificate chain and the private key of TLS in the server (team
        mode), served with ``security.tls_context``: TLS 1.2 or newer, and
        in TLS 1.2 ECDHE with AEAD ciphers only. ``None`` serves plain HTTP:
        local mode, or behind a proxy.

    Notes
    -----
    Uvicorn configures no logging and keeps no access log of its own
    (``log_config=None``, ``access_log=False``): the server's logs are
    Nogat's (``archiwista.logs.server_logging``, DEV-12.8).
    """

    def __init__(
        self,
        sock: socket.socket,
        app: ASGIApp,
        *,
        url: str,
        launch: LaunchFile | None,
        on_stop: Callable[[], None],
        tls: tuple[Path, Path] | None = None,
    ) -> None:
        self.url = url
        self.launch = launch
        address = sock.getsockname()
        self.port: int = address[1]
        self._socket = sock
        config = uvicorn.Config(
            app,
            host=address[0],
            port=self.port,
            log_config=None,
            access_log=False,
            # Archiwista reads forwarded headers itself, from trusted proxies.
            proxy_headers=False,
            server_header=False,
            limit_concurrency=LIMIT_CONCURRENCY,
            timeout_graceful_shutdown=REQUEST_STOP_TIMEOUT_S,
            ssl_context_factory=None if tls is None else _tls_factory(*tls),
        )
        self._server = _Uvicorn(config, on_stop)

    def run(self) -> None:
        """Serve until ``stop`` or, in the main thread, Ctrl+C or SIGTERM.

        Uvicorn stops gracefully at either signal, then raises it again under
        the handler it found. Ctrl+C becomes ``KeyboardInterrupt``, which ends
        here; SIGTERM, a service manager's stop, finds ``_terminate`` instead
        of its default, which would end the process before ``serve_main``
        stops the scheduler, the jobs and the render pool and writes the
        lifecycle record ``stop``.
        """
        main = threading.current_thread() is threading.main_thread()
        previous = signal.signal(signal.SIGTERM, self._terminate) if main else None
        try:
            with contextlib.suppress(KeyboardInterrupt):
                self._server.run(sockets=[self._socket])
        finally:
            if main:
                signal.signal(
                    signal.SIGTERM, signal.SIG_DFL if previous is None else previous
                )

    def _terminate(self, signum: int, frame: FrameType | None) -> None:
        """Stop at SIGTERM as ``stop`` does, also before Uvicorn serves."""
        self.stop()

    def stop(self) -> None:
        """Ask the server to finish; ``run`` returns shortly. Thread-safe."""
        self._server.should_exit = True


def _tls_factory(
    cert: Path, key: Path
) -> Callable[[uvicorn.Config, Callable[[], ssl.SSLContext]], ssl.SSLContext]:
    """Return Uvicorn's factory of the server's TLS: ``tls_context``, not its own."""

    def factory(
        config: uvicorn.Config, default: Callable[[], ssl.SSLContext]
    ) -> ssl.SSLContext:
        return tls_context(cert, key)

    return factory


def open_in_browser(server: AppServer) -> None:
    """Open the server's one-time address in the default browser, not waiting.

    The browser gets the ``file:`` address of ``server.launch``, never the
    token itself. A server of team mode has no launch file and opens nothing:
    people open its ``origin`` and sign in.
    """
    if server.launch is None:
        return
    uri = server.launch.write(server.url).as_uri()
    threading.Thread(target=webbrowser.open, args=(uri,), daemon=True).start()


def serve_main(
    paths: AppPaths,
    registry: PluginRegistry,
    out: TextIO,
    err: TextIO,
    *,
    host: str = LOOPBACK_HOST,
    port: int | None = None,
    on_ready: Callable[[AppServer], object] | None = None,
    gui: Mapping[str, str] | None = None,
    mountinfo: Path = MOUNTINFO_PATH,
) -> int:
    """Run ``archiwista serve`` and return the process exit status.

    Parameters
    ----------
    paths : AppPaths
        Configuration file, the data, the local state, the caches and the
        folder of the daily copies of the state database.
    registry : PluginRegistry
        Producer plugins: settings validation, the scan scheduler and the
        API's requests needing a producer.
    out : TextIO
        Standard output: the one-time address (in team mode the origin) for
        a person, written only when it is a terminal (``isatty``).
    err : TextIO
        Standard error: the error document of a refusal and, while the
        server serves, the lifecycle records of its logs and its errors
        reduced to their type (``archiwista.logs.server_logging``).
    host : str, optional
        Listening address: ``127.0.0.1`` in local mode; in team mode an IP
        address that ``team_refusal`` accepts. A refused one ends the command
        before anything is created or bound.
    port : int or None, optional
        Port; the configured one when omitted, a free one for ``0``.
    on_ready : Callable[[AppServer], object] or None, optional
        Called with the server once its logs started and the address is
        printed (on a terminal), before it serves, e.g. ``open_in_browser``.
        The launch file goes once the startup token is used, when it expires,
        and when the server stops.
    gui : Mapping of str to str or None, optional
        The GUIs of the deployment by registry name (``[nogat.gui]`` of
        ``nogat.toml``, A-ADR-054), which ``GET /api/v1/session`` gives the
        interface's menu „Aplikacje”; none when omitted.
    mountinfo : Path, optional
        Linux mount table, replaceable in tests: the server refuses to start
        when its SQLite files would lie on an SMB mount where SQLite cannot
        write (``local_state.share_problems``, ``io_error`` with the reason
        ``sqlite_on_share``, A-ADR-067), before anything is created.

    Returns
    -------
    int
        ``0`` after a normal stop; else the registry's exit code of what
        went wrong: ``9`` for SQLite files on such a share, ``2`` for a
        refused address and for team mode without an administrator who can
        sign in (``admin_refusal``, checked once the state database is open,
        before the port is bound), ``4`` for a port that is taken, and for
        the settings, the index, the state database, the jobs directory or
        the preview cache that cannot be used the code of the error (``2``
        invalid settings, ``8``, ``9``).
    """
    shares = share_problems(paths, mountinfo=mountinfo)
    if shares:
        return refuse(describe(shares[0].error()), err)
    try:
        settings = open_settings(paths, registry)
    except SettingsValidationError as error:
        return refuse(
            exception_problem(error, with_detail(message("serve.failed"), str(error))),
            err,
        )
    refusal = team_refusal(settings.get(), host)
    if refusal is not None:
        return _refused(refusal, err)
    if settings.get().demo.enabled:
        return _serve_demo(
            paths,
            registry,
            settings,
            out,
            err,
            host=host,
            port=port,
            on_ready=on_ready,
            gui=gui,
        )
    try:
        initialize(paths.index_file)
        state = StateStore(paths.state_file)
        with IndexQueries(paths.index_file) as queries:
            learn_projects(
                state,
                [
                    (project.access_key, project.directory)
                    for project in queries.projects(visible=ALL_PROJECTS)
                ],
            )
    except (IndexUnsupportedError, StateError) as error:
        return refuse(
            exception_problem(error, with_detail(message("serve.failed"), str(error))),
            err,
        )
    refusal = admin_refusal(settings.get(), state.users())
    if refusal is not None:
        return _refused(refusal, err)
    if port is None:
        port = settings.get().port
    try:
        sock = bind_address(host, port)
    except OSError as error:
        text = message("serve.port_unavailable", host=host, port=port)
        detail = with_detail(text, error.strerror or str(error))
        return fail(err, "conflict", detail, reason="port_unavailable")
    with sock:
        bound_port: int = sock.getsockname()[1]
        jobs = JobSupervisor(paths, settings, record=state.record)
        try:
            jobs.start()
        except OSError as error:
            return refuse(
                exception_problem(
                    error, with_detail(message("serve.failed"), str(error))
                ),
                err,
            )
        try:
            previews = _start_previews(paths, settings.get().preview_cache_limit_bytes)
        except (OSError, sqlite3.Error) as error:
            jobs.close()
            return refuse(
                exception_problem(
                    error, with_detail(message("serve.failed"), str(error))
                ),
                err,
            )
        unsubscribe = settings.subscribe(
            lambda previous, current: previews.cache.set_limit(
                current.preview_cache_limit_bytes
            )
        )
        scheduler = ScanScheduler(
            jobs,
            settings,
            registry,
            index_path=paths.index_file,
            state=state,
            backups=StateBackups(paths.state_file, paths.backup_dir),
        )
        alerts = ScheduleAlerts(jobs, settings, summarize=alert_summary)
        downloads = DownloadScheduler(
            jobs,
            settings,
            registry,
            paths=paths,
            authorizer=Authorizer(state, settings.get),
            on_refused=alerts.refused,
            state=state,
        )
        # Team mode issues no startup token: people sign in at its origin.
        team = settings.get().team
        origin = team.origin if team.enabled else None
        transport = Transport.of(settings.get(), bound_port)
        listening = _listening(host, bound_port)
        tls = None
        if team.enabled and team.tls_cert is not None and team.tls_key is not None:
            tls = (team.tls_cert, team.tls_key)
        launch = LaunchFile(paths.data_dir) if origin is None else None
        expiry: threading.Timer | None = None
        if launch is not None:
            expiry = threading.Timer(
                TOKEN_TTL["startup"].total_seconds(), launch.remove
            )
            expiry.daemon = True

        def redeemed(kind: TokenKind) -> None:
            if kind == "startup" and launch is not None:
                launch.remove()

        log = server_log(paths.logs_dir, stream=err)
        # The record ``start`` names the origin alone, never the token.
        summary = {"origin": transport.origin}
        with server_logging(log, summary):
            try:
                app = create_app(
                    port=bound_port,
                    settings=settings,
                    paths=paths,
                    state=state,
                    registry=registry,
                    jobs=jobs,
                    previews=previews,
                    on_redeem=redeemed,
                    gui=gui,
                    downloads=downloads,
                )
                if origin is None:
                    issued = issue_one_time_token(
                        paths.index_file, "startup", minted_by=LOCAL_OWNER
                    )
                    url = fragment_url(transport.origin, issued.token)
                    minutes = _minutes("startup")
                    started = message("serve.started", url=url, minutes=minutes)
                else:
                    url = origin
                    started = message(
                        "serve.started_team", origin=origin, address=listening
                    )
                server = AppServer(
                    sock,
                    # Outermost: the answers of every middleware are logged too.
                    AccessLog(app, log=log, quiet=ACCESS_QUIET),
                    url=url,
                    launch=launch,
                    on_stop=app.state.job_streams.close,
                    tls=tls,
                )
                if out.isatty():
                    # A service manager keeps standard output in its journal,
                    # where the one-time address would outlive its use.
                    out.write(started + "\n")
                    out.flush()
                if expiry is not None:
                    expiry.start()
                if on_ready is not None:
                    on_ready(server)
                scheduler.start()
                downloads.start()
                alerts.start()
                server.run()
            finally:
                if expiry is not None:
                    expiry.cancel()
                if launch is not None:
                    launch.remove()
                scheduler.stop()
                downloads.stop()
                alerts.stop()
                jobs.close()
                unsubscribe()
                previews.close()
                previews.cache.close()
    return 0


def _serve_demo(
    paths: AppPaths,
    registry: PluginRegistry,
    settings: SettingsService,
    out: TextIO,
    err: TextIO,
    *,
    host: str,
    port: int | None,
    on_ready: Callable[[AppServer], object] | None,
    gui: Mapping[str, str] | None,
) -> int:
    """Run ``archiwista serve`` in demo mode (A-ADR-073); return its exit status.

    The index is read as the last scan left it, once, at the start: a changed copy is
    shown after ``archiwista index build`` and a restart. A project or set the demo
    cannot show refuses to start (``DemoSetError``, exit 2), and so does a notice that
    cannot be read (``DemoNoticeError``, exit 9).
    """
    current = settings.get()
    demo = current.demo
    # Their presence is the settings' own rule (``DemoSettings``).
    assert demo.project is not None
    assert demo.set is not None
    assert demo.notice is not None
    try:
        read_notice(demo.notice)
    except DemoNoticeError as error:
        return refuse(describe(error), err)
    if port is None:
        port = current.port
    try:
        sock = bind_address(host, port)
    except OSError as error:
        text = message("serve.port_unavailable", host=host, port=port)
        detail = with_detail(text, error.strerror or str(error))
        return fail(err, "conflict", detail, reason="port_unavailable")
    with sock:
        bound_port: int = sock.getsockname()[1]
        site = DemoSite(
            demo.project, demo.set, paths.local_state / "demo.sqlite", demo.notice
        )
        try:
            initialize(paths.index_file)
            state = StateStore(paths.state_file)
            build_demo_index(
                paths.index_file,
                site.index_file,
                project=site.project,
                name=site.set_name,
            )
            previews = _start_previews(
                paths,
                current.preview_cache_limit_bytes,
                workers=DEMO_RENDER_WORKERS,
                budget=RenderBudget(DEMO_RENDERS, DEMO_RENDER_WINDOW_S),
            )
        except DemoSetError as error:
            return refuse(describe(error), err)
        except (IndexUnsupportedError, StateError, OSError, sqlite3.Error) as error:
            return refuse(
                exception_problem(
                    error, with_detail(message("serve.failed"), str(error))
                ),
                err,
            )
        transport = Transport.of(current, bound_port)
        team = current.team
        tls = None
        if team.enabled and team.tls_cert is not None and team.tls_key is not None:
            tls = (team.tls_cert, team.tls_key)
        log = server_log(paths.logs_dir, stream=err)
        with server_logging(log, {"origin": transport.origin}):
            try:
                app = create_app(
                    port=bound_port,
                    settings=settings,
                    paths=paths,
                    state=state,
                    registry=registry,
                    previews=previews,
                    gui=gui,
                    demo=site,
                )
                server = AppServer(
                    sock,
                    AccessLog(app, log=log, quiet=ACCESS_QUIET),
                    url=transport.origin,
                    launch=None,
                    on_stop=app.state.job_streams.close,
                    tls=tls,
                )
                if out.isatty():
                    started = message(
                        "demo.started",
                        origin=transport.origin,
                        address=_listening(host, bound_port),
                        project=site.project,
                        set=site.set_name,
                    )
                    out.write(started + "\n")
                    out.flush()
                if on_ready is not None:
                    on_ready(server)
                server.run()
            finally:
                previews.close()
                previews.cache.close()
    return 0


def token_main(
    paths: AppPaths,
    out: TextIO,
    err: TextIO,
    *,
    port: int | None = None,
    as_json: bool = False,
    revoke_all: bool = False,
    user: str | None = None,
) -> int:
    """Run ``archiwista token create``: a one-time address of an agent's session.

    The agent acts for the owner of the computer, or with ``user`` for that
    account, with its roles read again for each request. Team mode has no
    local owner to act for, so it needs ``user``; the address is then one of
    the team's origin. Each token and each revocation lands in the action
    log, by the owner at the terminal (``token.issue``, ``token.revoke_all``).

    Parameters
    ----------
    paths : AppPaths
        Configuration file, local index and state database.
    out, err : TextIO
        The address (or JSON) goes to ``out``, explanations to ``err``.
    port : int or None, optional
        Port in the address of local mode; the configured one when omitted.
    as_json : bool, optional
        Print the ``POST /api/v1/session/tokens`` response model instead.
    revoke_all : bool, optional
        Issue nothing: end every agent session, also of a running server,
        and refuse the agent tokens not used yet.
    user : str or None, optional
        The enabled account the agent acts for; required in team mode.

    Returns
    -------
    int
        ``0``; ``2`` (``validation_error``) without ``user`` in team mode,
        for a disabled account or ``user`` with ``revoke_all``; the
        registry's exit code for an unknown account and for settings, an
        index or a state database that cannot be used.
    """
    try:
        settings = ConfigStore(paths.config_file).load()
        initialize(paths.index_file)
        state = StateStore(paths.state_file)
    except (SettingsValidationError, IndexUnsupportedError, StateError) as error:
        return refuse(
            exception_problem(error, with_detail(message("token.failed"), str(error))),
            err,
        )
    if revoke_all:
        if user is not None:
            text = message("token.user_with_revoke_all")
            return fail(err, "validation_error", text, reason="user_with_revoke_all")
        refused = revoke_agent_sessions(paths.index_file)
        state.record(LOCAL_OWNER, "token.revoke_all", "*", details={"count": refused})
        text = message("token.revoked", count=refused)
        out.write((json.dumps({"revoked": refused}) if as_json else text) + "\n")
        return 0
    minter = LOCAL_OWNER
    if user is not None:
        account = state.user(user)
        if account is None:
            missing = NotFoundError(message("state.user_not_found", id=user))
            return refuse(describe(missing), err)
        found = principal_for(state, user)
        if found is None:
            text = message("token.user_disabled", id=user)
            return fail(err, "validation_error", text, reason="user_disabled")
        minter = found
    elif settings.team.enabled:
        text = message("token.user_required")
        return fail(err, "validation_error", text, reason="user_required")
    issued = issue_one_time_token(paths.index_file, "agent", minted_by=minter)
    state.record(LOCAL_OWNER, "token.issue", minter.id, details={"label": issued.label})
    transport = Transport.of(settings, settings.port if port is None else port)
    token = OneTimeToken(
        token=issued.token,
        url=fragment_url(transport.origin, issued.token),
        label=issued.label,
        expires_at=issued.expires_at,
    )
    if as_json:
        out.write(token.model_dump_json() + "\n")
        return 0
    out.write(token.url + "\n")
    expires = issued.expires_at.astimezone().strftime("%H:%M")
    text = message(
        "token.issued",
        label=issued.label,
        minutes=_minutes("agent"),
        time=expires,
        hours=int(AGENT_SESSION_MAX_AGE.total_seconds()) // 3600,
    )
    err.write(text + "\n")
    return 0


def _minutes(kind: TokenKind) -> int:
    return int(TOKEN_TTL[kind].total_seconds()) // 60


def _start_previews(
    paths: AppPaths,
    limit_bytes: int,
    *,
    workers: int | None = None,
    budget: RenderBudget | None = None,
) -> RenderPool:
    """Open and reconcile the preview cache, then start the render pool."""
    cache = PreviewCache(paths.previews_dir, limit_bytes=limit_bytes)
    try:
        cache.reconcile()
        pool = RenderPool(
            workers=workers or default_render_workers(),
            cache=cache,
            work_dir=paths.work_dir,
            budget=budget,
        )
        pool.start()
    except BaseException:
        cache.close()
        raise
    return pool
