"""A store whose data root holds Obserwator's ``catchments/`` and ``profiles/`` trees.

``build_trees_store`` copies the ``complete`` store of ``obserwator.testing`` and
adds to its data root, with no request leaving the process (A-ADR-063):

* the CAMELS-PL catchments of IMGW-PIB's gauges (Obserwator ADR-037): one version
  of the slot ``catchments:pl.imgw.catchments`` in ``CATCHMENTS``, built by
  Obserwator's ``build_catchments`` from Kartograf's CAMELS-PL fixture store
  (``kartograf.testing.build_camels_store``), which lies beside the store;
* the profiles of Copernicus Marine's moorings of November 2026 (Obserwator
  ADR-047, its branch ``feature/cmems``): one version of the slot
  ``PROFILES_KEY`` in ``PROFILES``, the index ``profiles.json``
  (``obserwator-profiles/1``) and its sidecar as that branch writes them, with
  no station file (nothing here reads one).

The Obserwator Archiwista pins does not know ``profiles/`` and reports the tree
as its problem ``unknown_entry``; ``with_profiles`` gives ``iter_store`` as a
producer of ADR-047 answers it, the profile versions in that problem's place.
"""

import hashlib
import json
import shutil
from collections.abc import Callable, Collection, Iterator, Mapping
from pathlib import Path
from typing import Any, cast

from kartograf.testing import build_camels_store
from obserwator import StoreEntry, build_catchments, read_meta

from tests.fixtures.network import no_network
from tests.fixtures.obserwator_roots import data_root

CATCHMENTS = "catchments/versions/imgw_catchments"
CATCHMENTS_KEY = "catchments:pl.imgw.catchments"
PROFILES_DATASET = "eu.cmems.mooring_profiles"
PROFILES_MONTH = "2026-11"
# The key that Obserwator 3.5.2 wrote into the files; a later one reads it as the new.
_WRITTEN_DATASET = "xx.cmems.mooring_profiles"
PROFILES = f"profiles/versions/cmems_mooring_profiles/{PROFILES_MONTH}"
PROFILES_KEY = f"profiles:{PROFILES_DATASET}:{PROFILES_MONTH}"
# The dataset of each directory of profiles/versions/ (Obserwator ADR-047).
_PROFILE_SLUGS = {"cmems_mooring_profiles": PROFILES_DATASET}
_PROFILES_FILE = "profiles.json"
_LABEL = "2026-12-06"
_ATTRIBUTION = (
    "Generated using E.U. Copernicus Marine Service Information;"
    " https://doi.org/10.48670/moi-00032"
)

type IterStore = Callable[..., Iterator[StoreEntry]]


def build_trees_store(root: Path, complete: Path) -> Path:
    """Copy ``complete`` to ``root`` and add the catchments and a month of profiles.

    Kartograf's store of CAMELS-PL is ``<root>-kartograf``.

    Raises
    ------
    AssertionError
        A request left the process, or the catchments were not built.
    """
    shutil.copytree(complete, root)
    data = data_root(root)
    with no_network() as attempts:
        kartograf = build_camels_store(root.with_name(f"{root.name}-kartograf")).root
        report = build_catchments(data, kartograf_root=kartograf)
    assert attempts == []
    assert report.status == "new", report
    _write_profiles(data)
    return root


def with_profiles(real: IterStore) -> IterStore:
    """Return ``iter_store`` as a producer of Obserwator's ADR-047 answers it.

    The entries of ``real``, but where it reports the data root's ``profiles/``
    as an unknown directory, the profile versions that tree holds: kind
    ``profiles``, the slot ``profiles:<dataset>:<YYYY-MM>``, the sidecar read,
    or ``skipped`` without it for a version of ``skip_versions``. A producer
    that lists them itself gives no such problem, and its entries pass as they
    are.
    """

    def iter_store(
        root: Path,
        /,
        *,
        kind: str | None = None,
        provider: str | None = None,
        skip_versions: Mapping[str, Collection[str]] | None = None,
    ) -> Iterator[StoreEntry]:
        base = Path(root).expanduser().absolute()
        for entry in real(
            root, kind=kind, provider=provider, skip_versions=skip_versions
        ):
            if (
                entry.problem_code == "unknown_entry"
                and entry.version == base / "profiles"
            ):
                yield from _profile_entries(base, skip_versions or {})
            else:
                yield entry

    return iter_store


def _profile_entries(
    root: Path, known: Mapping[str, Collection[str]]
) -> Iterator[StoreEntry]:
    """Yield the versions of ``profiles/versions/<slug>/<YYYY-MM>/`` of a data root."""
    for main in sorted(
        (root / "profiles" / "versions").glob(f"*/*/*/{_PROFILES_FILE}")
    ):
        month = main.parent.parent
        slot = f"profiles:{_PROFILE_SLUGS[month.parent.name]}:{month.name}"
        skipped = main.parent.relative_to(root).as_posix() in known
        yield StoreEntry(
            kind=cast("Any", "profiles"),
            slot=slot,
            version=main,
            meta=None if skipped else read_meta(main),
            problem_code=None,
            problem=None,
            provider="CMEMS",
            skipped=skipped,
        )


def _write_profiles(data: Path) -> Path:
    """Write a version of the mooring profiles of ``PROFILES_MONTH``; return it."""
    index = {
        "attribution": [_ATTRIBUTION],
        "dataset": _WRITTEN_DATASET,
        "month": PROFILES_MONTH,
        "schema": "obserwator-profiles/1",
        "stations": {},
    }
    payload = json.dumps(index, separators=(",", ":")).encode()
    digest = hashlib.sha256(payload).hexdigest()
    version = data / PROFILES / f"{_LABEL}_{digest[:8]}"
    version.mkdir(parents=True)
    main = version / _PROFILES_FILE
    main.write_bytes(payload)
    sidecar = {
        "country": "XX",
        "dataset": _WRITTEN_DATASET,
        "downloaded_at": f"{_LABEL}T15:59:41.109866Z",
        "extra": {
            "derived": "profiles",
            "manifest": [],
            "profiles_schema": "obserwator-profiles/1",
            "source_files": [],
            "version": {"label": _LABEL, "label_source": "inputs"},
        },
        "license": {
            "attribution": _ATTRIBUTION,
            "id": "Copernicus-Marine-Service",
            "url": "https://marine.copernicus.eu/user-corner/service-commitments-and-licence",
        },
        "producer": "obserwator",
        "producer_version": "3.5.2",
        "provider": "CMEMS",
        "publication": "public",
        "request": {"dataset": _WRITTEN_DATASET, "month": PROFILES_MONTH},
        "schema": "obserwator-meta/1",
        "sha256": digest,
        "size_bytes": len(payload),
        "tier": "operational",
    }
    main.with_name(f"{_PROFILES_FILE}.meta.json").write_text(
        json.dumps(sidecar, indent=2), encoding="utf-8"
    )
    return main
