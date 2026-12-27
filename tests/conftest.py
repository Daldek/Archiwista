"""Shared test fixtures for Archiwista test suites."""

import importlib.util
import logging
import os
import signal
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, cast

import fastapi.dependencies.models
import pytest

from archiwista.messages import language
from tests import user_directories
from tests.fixtures.isolation import Canary, isolated_producers
from tests.fixtures.obserwator_roots import data_root, raw_root

if TYPE_CHECKING:
    from obserwator.testing import FixtureVariant

# The directories of this machine's user, whose server may run beside the tests, are out
# of the reach of the tests and of the programs they start.
user_directories.isolate("ARCHIWISTA")

# The tests of the Obserwator adapter, of the index of its stores, of its stations
# and commands, and of the team projects (their share holds an Obserwator store)
# import Obserwator at module level. Without the extra `obserwator` (the second CI
# configuration, A-ADR-024) they are not collected; the rest of the suite passes
# without it.
collect_ignore = (
    []
    if importlib.util.find_spec("obserwator")
    else [
        "contract/test_former_names.py",
        "contract/test_obserwator.py",
        "contract/test_obserwator_actions.py",
        "contract/test_obserwator_default_root.py",
        "contract/test_obserwator_series.py",
        "contract/test_obserwator_stations.py",
        "contract/test_obserwator_tiers.py",
        "contract/test_obserwator_values.py",
        "contract/test_product_names.py",
        "contract/test_variable_names.py",
        "e2e/test_station_chart.py",
        "e2e/test_stations_map.py",
        "e2e/test_store_commands.py",
        "integration/test_commands.py",
        "integration/test_obserwator_index.py",
        "integration/test_obserwator_jobs.py",
        "integration/test_obserwator_series.py",
        "integration/test_obserwator_stations.py",
        "integration/test_obserwator_subset.py",
        "integration/test_obserwator_tiers.py",
        "integration/test_obserwator_trees.py",
        "integration/test_series_labels.py",
        "integration/test_station_compare_api.py",
        "integration/test_station_datasets_api.py",
        "integration/test_station_series_api.py",
        "integration/test_station_statistics_api.py",
        "integration/test_station_timeline_api.py",
        "integration/test_stations_api.py",
        "integration/test_stations_cli.py",
        "integration/test_team_permissions.py",
        "integration/test_team_projects.py",
        "integration/test_year_types.py",
        "unit/test_key_rescan.py",
    ]
)


@pytest.fixture(scope="module", autouse=True)
def applications_end_with_their_module() -> Iterator[None]:
    """Let the applications a module made go when it ends.

    FastAPI keeps what it learned of a route's functions in caches of 4096
    entries, and some of these functions hold their application. A server makes
    one; the suite makes hundreds, and they stayed: 7 million objects before
    ``test_serve.py``, whose collection stopped the process, its servers and their
    clients with it, for 2.5 to 4.8 s on a hosted runner. httpx waits 5 s.
    """
    yield
    for name, value in vars(fastapi.dependencies.models).items():
        if name.endswith("_cached") and hasattr(value, "cache_clear"):
            value.cache_clear()


@pytest.fixture(scope="session", autouse=True)
def interruptible_session() -> Iterator[None]:
    """Run the session with the default SIGINT handling of a foreground run.

    A run started in the background of a non-interactive shell (``cmd &``, a
    script, an agent) ignores SIGINT, and every process the tests start
    inherits that. A job worker is then deaf to the supervisor's interrupt
    until it has imported its modules and installed its handler, so stopping
    a server just after the scheduler started a job waits for the whole run
    of the worker: seconds under load, more than ``serving`` allows. The
    session therefore takes SIGINT back; started processes get the default
    disposition at exec.
    """
    ignored = signal.getsignal(signal.SIGINT) == signal.SIG_IGN
    if ignored:
        signal.signal(signal.SIGINT, signal.default_int_handler)
    yield
    if ignored:
        signal.signal(signal.SIGINT, signal.SIG_IGN)


@pytest.fixture(autouse=True)
def user_directories_untouched() -> Iterator[None]:
    """Fail the test that reached for the user's own directories, even caught."""
    yield
    found = user_directories.touched[:]
    user_directories.touched.clear()
    assert found == []


@pytest.fixture(autouse=True)
def isolate_package_logger() -> Iterator[None]:
    """Undo the handler and level a command puts on the package logger (DEV-12.1)."""
    logger = logging.getLogger("archiwista")
    handlers, level, propagate = list(logger.handlers), logger.level, logger.propagate
    yield
    logger.handlers[:] = handlers
    logger.setLevel(level)
    logger.propagate = propagate


@pytest.fixture(autouse=True)
def restore_umask() -> Iterator[None]:
    """Give every test the umask it started with (``archiwista`` sets 077)."""
    mask = os.umask(0o022)
    os.umask(mask)
    yield
    os.umask(mask)


@pytest.fixture(scope="session", autouse=True)
def producer_canary(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Canary]:
    """Run the session as on a computer without settings of Kartograf and Obserwator.

    The settings file is empty and every directory the producers would use, the
    default store roots among them, lies in a canary tree that does not exist
    (``tests/fixtures/isolation.py``). The variables are set once for the whole
    session, so the module and session fixtures meet them too, and the processes
    the tests start inherit them (``serving_*`` copy ``os.environ``).
    """
    with isolated_producers(tmp_path_factory.mktemp("producers")) as canary:
        yield canary


@pytest.fixture(autouse=True)
def producers_untouched(producer_canary: Canary) -> Iterator[None]:
    """Fail the test after which anything lies in the canary tree, and empty it."""
    yield
    producer_canary.check()


@pytest.fixture
def polish() -> Iterator[None]:
    """Make the texts the test provokes Polish, the language of the interface.

    The default is English; the API answers in Polish for ``Accept-Language:
    pl`` and the command line speaks Polish to a person.
    """
    with language("pl"):
        yield


@pytest.fixture(scope="session")
def obserwator_store(
    tmp_path_factory: pytest.TempPathFactory,
) -> Callable[[str], Path]:
    """Return ``store(variant)``, an offline Obserwator store built once per variant.

    The producer's own builder (``obserwator.testing.build_fixture_store``) writes it
    with its public writers and recorded answers, so no request leaves the process.
    The store is one directory with Obserwator's two roots (its ADR-017), ``raw/``
    and ``data/`` (``tests/fixtures/obserwator_roots.py``). Tests share a store
    read-only and copy it to change it. Without the extra `obserwator` every test
    that asks for it is skipped.
    """
    pytest.importorskip("obserwator")
    built: dict[str, Path] = {}

    def store(variant: str = "complete") -> Path:
        if variant not in built:
            from obserwator.testing import build_fixture_store

            root = tmp_path_factory.mktemp(f"obserwator-{variant}") / "store"
            build_fixture_store(
                raw_root(root),
                data_root=data_root(root),
                variant=cast("FixtureVariant", variant),
            )
            built[variant] = root
        return built[variant]

    return store


@pytest.fixture(scope="session")
def statistics_store(
    obserwator_store: Callable[[str], Path], tmp_path_factory: pytest.TempPathFactory
) -> Path:
    """Return ``complete`` with IMGW-PIB's half-year and monthly series, built once.

    Obserwator's ``sync_store`` downloads their archives of IMGW-PIB's layout
    through the stood-in source and ``build_series`` builds them
    (``tests/fixtures/obserwator_statistics.py``). Tests share the store
    read-only and copy it to change it.
    """
    from tests.fixtures.obserwator_statistics import build_statistics_store

    root = tmp_path_factory.mktemp("obserwator-statistics") / "store"
    return build_statistics_store(root, obserwator_store("complete"))


@pytest.fixture(scope="session")
def tiers_store(
    obserwator_store: Callable[[str], Path], tmp_path_factory: pytest.TempPathFactory
) -> Path:
    """Return ``groundwater`` with Obserwator 3.2.0's tiers, built once (A-ADR-059).

    IMGW-PIB's telemetry, a captured answer and the hourly series of two months
    beside ČHMÚ's groundwater, written by Obserwator's public writers
    (``tests/fixtures/obserwator_tiers.py``). Tests share the store read-only and
    copy it to change it.
    """
    from tests.fixtures.obserwator_tiers import build_tiers_store

    root = tmp_path_factory.mktemp("obserwator-tiers") / "store"
    return build_tiers_store(root, obserwator_store("groundwater"))


@pytest.fixture(scope="session")
def trees_store(
    obserwator_store: Callable[[str], Path], tmp_path_factory: pytest.TempPathFactory
) -> Path:
    """Return ``complete`` with catchments and profiles in its data root (A-ADR-063).

    Obserwator's catchments built from Kartograf's CAMELS-PL fixture store and a
    month of Copernicus Marine's profiles as Obserwator's ADR-047 writes them
    (``tests/fixtures/obserwator_trees.py``), offline. Tests share the store
    read-only and copy it to change it.
    """
    from tests.fixtures.obserwator_trees import build_trees_store

    root = tmp_path_factory.mktemp("obserwator-trees") / "store"
    return build_trees_store(root, obserwator_store("complete"))
