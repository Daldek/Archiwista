"""The settings in effect: ``config.toml`` with what ``nogat.toml`` gives (ADR-066).

Nogat DEV-18.7 keeps every store and project of a deployment under one
``data_dir`` named in one file, ``nogat.toml`` (the approved plan
``2026-12-12-one-place-for-paths``, questions 1 and 2). So Archiwista takes its
default store from the producers' default roots, as each producer resolves its
own from its variable, ``nogat.toml`` or ``<data_dir>/<name>`` (DEV-18.1:
``sources.registry.read_default_root``, the adapters' capability of ADR-033 and
A-ADR-056), and its project directory ``<data_dir>/projects`` from ``data_dir``
of ``nogat.toml`` (``shared_settings``). Only a root that exists with its
producer's marker joins the store, ``DEFAULT_STORE_ID``; with none, there is no
default store, as on a computer that never ran a producer. ``config.toml`` keeps
only what a person adds by hand: a file with ``[[stores]]`` takes no default
store unless it says ``default_store = true`` (``config.wants_default_store``).
Both are derived each time a command or the server starts and never written to
``config.toml`` (``config.in_effect``, ``config.file_settings``).

``open_settings`` and ``load_settings`` are how the server and the commands read
their settings; a ``SettingsService`` made without ``derive`` takes nothing from
``nogat.toml``.
"""

from collections.abc import Callable

from archiwista.config import (
    STORE_DIRECTORIES,
    AppPaths,
    AppSettings,
    ConfigStore,
    DerivedPaths,
    SettingsService,
    derive_paths,
    in_effect,
    wants_default_store,
)
from archiwista.shared_settings import SharedSettings
from archiwista.sources import DefaultRoot
from archiwista.sources.markers import field_producer
from archiwista.sources.registry import PluginRegistry, read_default_root


def default_roots(registry: PluginRegistry) -> dict[str, DefaultRoot | None]:
    """Return each producer's default root by the settings field of its kind.

    Parameters
    ----------
    registry : PluginRegistry
        Producer plugins: each available one with the capability reports its
        default store root (``DefaultRootAdapter``) and data root
        (``DataRootAdapter``); reading them loads the plugins.

    Returns
    -------
    dict[str, DefaultRoot or None]
        By field of ``STORE_DIRECTORIES`` (``kartograf``, ``obserwator``,
        ``obserwator_data``); ``None`` for a producer that reports none.
    """
    found: dict[str, DefaultRoot | None] = {}
    for field in STORE_DIRECTORIES:
        producer = field_producer(field)
        found[field] = read_default_root(registry, producer, data=producer != field)
    return found


def deriver(
    registry: PluginRegistry, shared: SharedSettings | None = None
) -> Callable[[AppSettings], DerivedPaths]:
    """Return what derives the default store and project directory of settings.

    Parameters
    ----------
    registry : PluginRegistry
        Producer plugins, asked for their default roots only when the settings
        take the default store.
    shared : SharedSettings or None, optional
        ``nogat.toml`` as read; read now when omitted.

    Returns
    -------
    callable
        ``derive(saved)``: what ``nogat.toml`` gives settings as ``config.toml``
        holds them (``config.derive_paths``).
    """
    data_dir = (SharedSettings.read() if shared is None else shared).value("data_dir")

    def derive(saved: AppSettings) -> DerivedPaths:
        roots = default_roots(registry) if wants_default_store(saved) else {}
        return derive_paths(saved, roots, data_dir)

    return derive


def open_settings(
    paths: AppPaths, registry: PluginRegistry, *, shared: SharedSettings | None = None
) -> SettingsService:
    """Return the settings service of the server or of a command.

    Parameters
    ----------
    paths : AppPaths
        The configuration file.
    registry : PluginRegistry
        Producer plugins: probes of new directories and the default roots.
    shared : SharedSettings or None, optional
        ``nogat.toml`` as read; read now when omitted.

    Returns
    -------
    SettingsService
        Its settings in effect hold the default store and project directory.

    Raises
    ------
    SettingsValidationError
        ``config.toml`` cannot be used.
    """
    return SettingsService(
        ConfigStore(paths.config_file), registry, derive=deriver(registry, shared)
    )


def load_settings(
    paths: AppPaths, registry: PluginRegistry, *, shared: SharedSettings | None = None
) -> AppSettings:
    """Return the settings in effect for a command that only reads them.

    Parameters
    ----------
    paths, registry, shared
        As for ``open_settings``.

    Returns
    -------
    AppSettings
        ``config.toml``'s settings with the default store and project
        directory.

    Raises
    ------
    SettingsValidationError
        ``config.toml`` cannot be used.
    """
    saved = ConfigStore(paths.config_file).load()
    return in_effect(saved, deriver(registry, shared)(saved))
