"""Server state: ``GET /health`` and ``GET /sources`` (SPEC 9.2, 5.8).

``/health`` gives the versions of Archiwista and of the producer libraries,
the local index and every configured store's state: availability, the last
complete pass, the last scan with its actor, a running job with its progress
and whether answers about the store are stale, the preview cache with the
render processes and the last scan of every project's own data. ``archiwista
status --json`` prints the same model (``read_health``; without previews and
own data: the command runs no render pool and no jobs).
``/sources`` lists the producer plugins with a description of their state and
of its fix, the directory a producer uses for a store when a call names none
(``default_root``: the first-run wizard offers it) and for its data root
(``default_data_root``, A-ADR-056) and the products whose availability at the
source it checks (``availability``). It is asked for on demand only, so
``/health``, which is polled, leaves it out.
"""

from importlib.metadata import version
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from archiwista.api.dependencies import index_queries, plugin_registry, settings_service
from archiwista.api.errors import problem_responses
from archiwista.api.models import (
    DefaultRootInfo,
    Health,
    OwnDataState,
    PreviewsState,
    SourceInfo,
    SourceList,
    SourceListItem,
)
from archiwista.auth import Principal
from archiwista.config import AppSettings, SettingsService
from archiwista.doctor import default_root_check, source_check
from archiwista.index import IndexQueries
from archiwista.jobs import JobSupervisor
from archiwista.previews.pool import RenderPool
from archiwista.security import current_principal
from archiwista.sources import DefaultRoot
from archiwista.sources.registry import (
    APP_DISTRIBUTION,
    PluginRegistry,
    read_availability_products,
    read_default_root,
    read_product_name,
)

router = APIRouter(tags=["health"])

_Principal = Annotated[Principal, Depends(current_principal)]
_Queries = Annotated[IndexQueries, Depends(index_queries)]
_Registry = Annotated[PluginRegistry, Depends(plugin_registry)]
_Settings = Annotated[SettingsService, Depends(settings_service)]


def source_infos(registry: PluginRegistry) -> list[SourceInfo]:
    """Return every producer plugin's state with its description and fix."""
    infos = []
    for state in registry.states():
        check = source_check(state, required=False)
        infos.append(SourceInfo.of(state, check.message, check.fix))
    return infos


def source_list(registry: PluginRegistry) -> SourceList:
    """Return every producer plugin with its state, fix, default roots and products.

    The roots and the products are asked of each available plugin that has
    them: unlike ``source_infos``, which the polled ``/health`` uses, this
    asks the producer for its reports (``store_root()`` of Kartograf and
    Obserwator's two roots: two ``stat`` calls each; the products of its
    catalog).
    """
    items = []
    for info in source_infos(registry):
        producer = info.producer
        root = read_default_root(registry, producer)
        data_root = read_default_root(registry, producer, data=True)
        items.append(
            SourceListItem.listed(
                info,
                None if root is None else _root_info(producer, root, data=False),
                None
                if data_root is None
                else _root_info(producer, data_root, data=True),
                {
                    product: read_product_name(registry, producer, product) or product
                    for product in read_availability_products(registry, producer)
                },
            )
        )
    return SourceList(items=items)


def _root_info(producer: str, root: DefaultRoot, *, data: bool) -> DefaultRootInfo:
    """Return the model of a producer's default root with the doctor's line."""
    return DefaultRootInfo.of(
        root, default_root_check(producer, root, data=data).message
    )


def read_health(
    settings: AppSettings,
    registry: PluginRegistry,
    queries: IndexQueries,
    previews: RenderPool | None = None,
    jobs: JobSupervisor | None = None,
) -> Health:
    """Return the state of the server, its sources, index, stores and previews.

    Parameters
    ----------
    settings : AppSettings
        Settings in effect (the configured stores, in their order).
    registry : PluginRegistry
        Producer plugins.
    queries : IndexQueries
        Reader of the local index.
    previews : RenderPool or None, optional
        The server's render pool with its preview cache; ``previews`` is
        null without one.
    jobs : JobSupervisor or None, optional
        The server's supervisor of background jobs; ``own_data`` (its last
        ``own_scan`` of every project) is null without one.
    """
    return Health.of(
        version(APP_DISTRIBUTION),
        source_infos(registry),
        queries.status(),
        settings.stores,
        None
        if previews is None
        else PreviewsState.of(previews.cache.usage(), previews.workers),
        None if jobs is None else OwnDataState.of(jobs.own_scan_history()),
    )


@router.get("/health", response_model=Health, responses=problem_responses())
def get_health(
    request: Request,
    principal: _Principal,
    settings: _Settings,
    registry: _Registry,
    queries: _Queries,
) -> Health:
    """Return versions, producer plugins, the local index and each store's state.

    A store not scanned yet is `unknown`. An unavailable store (e.g. a
    disconnected share) is `stale`: lists still answer from the index as of
    its `indexed_at`. `previews` gives the preview cache's use against its
    limit and the render processes, `own_data` the end of the last scan of
    every project's own data and whether one waits or runs.
    """
    state = request.app.state
    pool: RenderPool | None = state.previews
    jobs: JobSupervisor | None = state.jobs
    return read_health(settings.get(), registry, queries, pool, jobs)


@router.get("/sources", response_model=SourceList, responses=problem_responses())
def list_sources(principal: _Principal, registry: _Registry) -> SourceList:
    """List producer plugins: state, library version, range, schemas and fix.

    A source other than `available` is a state, not a failure: requests
    needing it answer `503 source_unavailable` or `503 source_incompatible`.
    `default_root` is the directory the producer uses for a store when a call
    names none (path, where its settings found it, whether it exists and holds
    the store marker), `default_data_root` the one for its data root
    (Obserwator's, A-ADR-056): the first-run wizard offers them, Archiwista
    never uses them.
    """
    return source_list(registry)
