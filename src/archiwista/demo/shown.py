"""What the demo mode answers: the closed list of routes, parameters and fields.

``SHOWN`` names every route the demo has, by its path template. ``query`` are the
parameters it takes; ``fields`` is the tree of the fields its JSON answer shows. An
entry ``None`` in the tree shows the whole value and stands only for a plain value, a
list of them or a GeoJSON object; a model's fields are always listed. A field that is
not listed is answered empty (``null``, ``[]`` for a list), so the page finds the shape
it knows and a field added later stays hidden until someone lists it here.

``tests/unit/test_demo_mode.py`` walks every route of Archiwista and fails for one that
neither this list nor the test's list of refused routes names.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from starlette.routing import compile_path

from archiwista.api import API_PREFIX, PAGE_PREFIX

type Fields = Mapping[str, Fields | None]


def _fields(names: str = "", **models: Fields) -> dict[str, Fields | None]:
    """Return plain fields, by name, with the fields of each model."""
    return {**dict.fromkeys(names.split()), **models}


@dataclass(frozen=True, slots=True)
class ShownRoute:
    """A route the demo answers.

    Parameters
    ----------
    fields : Fields or None, optional
        The fields of its JSON answer; ``None`` for a page, a file or an image.
    query : frozenset[str], optional
        The query parameters it takes; another one is refused.
    page : bool, optional
        A route of the interface itself, which takes any query and answers
        ``HEAD`` too.
    own : bool, optional
        A route of the demo itself, in place of one of the normal mode.
    """

    fields: Fields | None = None
    query: frozenset[str] = field(default_factory=frozenset)
    page: bool = False
    own: bool = False


_STALE = _fields("stale", stale_stores=_fields("store status indexed_at"))
_LINES = _fields("attribution terms_notice")
_CRS = _fields("horizontal vertical")
_LOCATION = _fields("kind reason source")
_SEGMENT = _fields("country dataset_key known label path producer product product_name")
_VERSION = _fields(
    "data_date data_year full_sheet is_current is_full_sheet label label_source path"
    " publication ref resolution sha256 size_bytes state tier",
    crs=_CRS,
    location=_LOCATION,
    pinned_by=_fields("group name project state"),
)
_PROJECT = _fields(
    "missing_pins name pins project scanned_at state", area=_fields("area_id state")
)
_PIN = _fields(
    "is_current label producer sha256 size_bytes slot state store unit version"
)
_LAYER = _fields(
    "campaigns data_dates key kind outlines subtitle title units_count versions_count"
    " year",
    coverage=_fields("label percent ratio"),
    preview=_fields("minzoom ready state thumbnail_url tiles_url total"),
    variant=_fields("formats horizontal_crs product resolution segments vertical_crs"),
    versions=_fields("bounds ref slot unit", preview=_fields("state tiles_url")),
)
_LEGEND = _fields("kind colors min max unit", items=_fields("color label value"))
_FILTERS = "q store product country years unit versions status project"
_LAYERS = "store product area_id segment group"
_VERSION_PATH = "/stores/{store}/versions/{version:path}"


def _query(names: str) -> frozenset[str]:
    return frozenset(names.split())


SHOWN: Final[Mapping[str, ShownRoute]] = {
    "/": ShownRoute(page=True),
    "/static": ShownRoute(page=True),
    "/guide": ShownRoute(page=True),
    "/instrukcja": ShownRoute(page=True),
    "/health": ShownRoute(page=True),
    f"{API_PREFIX}/session/methods": ShownRoute(
        _fields("mode password proxy"), own=True
    ),
    f"{API_PREFIX}/session": ShownRoute(
        _fields(
            "actor expires_at groups gui kind label method name"
            " password_change_required roles store_write team",
            demo=_fields(
                "project set",
                notice=_fields(
                    "kind level",
                    spans=_fields("href text"),
                    items=_fields("href text"),
                ),
            ),
        ),
        own=True,
    ),
    f"{API_PREFIX}/health": ShownRoute(
        _fields(
            "archiwista",
            stores=_fields(
                "kind name producers store",
                state=_fields("indexed_at slots stale status versions"),
            ),
        )
    ),
    f"{API_PREFIX}/settings": ShownRoute(
        _fields(
            "offline",
            basemap_entries=_fields(
                "blocks bounds default grey id kind label maxzoom minzoom origin url",
                credit=_fields("links text"),
            ),
            stores=_fields("id name"),
        )
    ),
    f"{API_PREFIX}/products": ShownRoute(
        {
            **_fields(
                items=_fields(
                    "countries name product slots versions",
                    segments=_fields(
                        "resolution slots store versions", crs=_CRS, segment=_SEGMENT
                    ),
                )
            ),
            **_STALE,
        },
        _query("store"),
    ),
    f"{API_PREFIX}/slots": ShownRoute(
        {
            **_fields(
                "next_cursor",
                groups=_fields("country footprint none"),
                items=_fields(
                    "country name product slot status store unit versions_count",
                    location=_LOCATION,
                    segment=_SEGMENT,
                    version=_VERSION,
                ),
            ),
            **_LINES,
            **_STALE,
        },
        _query(f"{_FILTERS} location segment area_id limit cursor"),
    ),
    f"{API_PREFIX}/stores/{{store}}/slots/{{slot:path}}": ShownRoute(
        {
            **_fields(
                "country current full_sheet name product slot status store unit",
                segment=_SEGMENT,
                versions=_VERSION,
            ),
            **_STALE,
        }
    ),
    f"{API_PREFIX}{_VERSION_PATH}/preview": ShownRoute(
        _fields(
            "auto_build bounds default_style features_url format kind layers legends"
            " maxzoom minzoom points ref size_bytes state styles thumbnail_url"
            " tiles_url",
            legend=_LEGEND,
            reason=_fields("code message"),  # ``fix`` names a button of the full page
        )
    ),
    f"{API_PREFIX}{_VERSION_PATH}/preview.png": ShownRoute(query=_query("style size")),
    f"{PAGE_PREFIX}{_VERSION_PATH}/tiles/{{z}}/{{x}}/{{y}}.png": ShownRoute(
        query=_query("style")
    ),
    f"{API_PREFIX}{_VERSION_PATH}/features": ShownRoute(
        query=_query("bbox zoom layer limit")
    ),
    f"{API_PREFIX}{_VERSION_PATH}": ShownRoute(
        {
            **_fields(
                "campaign country coverage dataset dataset_key edition footprint"
                " has_meta license native_crs nodata product ref resolution slot store"
                " survey_work_id unit",
                segment=_SEGMENT,
                version=_VERSION,
            ),
            **_LINES,
            **_STALE,
        }
    ),
    f"{API_PREFIX}/map/footprints": ShownRoute(
        {
            **_fields(
                "aggregated extent total",
                cells=_fields("count max_lat max_lon min_lat min_lon"),
                groups=_fields("country footprint none"),
                items=_fields(
                    "data_year geometry label product segment slot source store version"
                ),
            ),
            **_STALE,
        },
        _query(f"{_FILTERS} bbox limit grid_columns"),
    ),
    f"{API_PREFIX}/local-layers": ShownRoute(
        {
            **_fields(
                "group product segment stale_reason store",
                area=_fields("area_km2 countries id"),
                frame=_fields("bbox crs"),
                layers=_LAYER,
            ),
            **_STALE,
        },
        _query(_LAYERS),
    ),
    f"{API_PREFIX}/local-layers/thumbnail.png": ShownRoute(
        query=_query(f"{_LAYERS} layer size style v")
    ),
    f"{PAGE_PREFIX}/local-layers/tiles/{{z}}/{{x}}/{{y}}.png": ShownRoute(
        query=_query(f"{_LAYERS} layer style v")
    ),
    f"{API_PREFIX}/projects": ShownRoute(
        {**_fields(items=_PROJECT), **_LINES, **_STALE}, _query("store")
    ),
    f"{API_PREFIX}/projects/{{project}}": ShownRoute(
        {
            **_PROJECT,
            **_fields(
                groups=_fields(
                    "closed_at name state",
                    counts=_fields("total"),
                    pins=_PIN,
                )
            ),
            **_LINES,
            **_STALE,
        },
        _query("pins"),
    ),
    f"{API_PREFIX}/projects/{{project}}/groups/{{group}}/pins": ShownRoute(
        _fields("total", items=_PIN), _query("q limit offset")
    ),
    f"{API_PREFIX}/areas/{{area_id}}": ShownRoute(
        _fields("area_crs area_km2 bbox countries geometry id source")
    ),
}
"""Every route of the demo, by its path template."""

_PATTERNS: Final[tuple[tuple[re.Pattern[str], bool], ...]] = tuple(
    (compile_path(f"{path}/{{file:path}}" if path == "/static" else path)[0], item.page)
    for path, item in SHOWN.items()
)


def answers(method: str, path: str) -> bool:
    """Return whether the demo answers a request: a read of a listed route."""
    if method not in ("GET", "HEAD"):
        return False
    return any(
        (page or method == "GET") and pattern.match(path) is not None
        for pattern, page in _PATTERNS
    )


def shown_part(value: Any, fields: Fields) -> Any:
    """Return a JSON value with its listed fields; the others are empty."""
    if isinstance(value, list):
        return [shown_part(item, fields) for item in value]
    if not isinstance(value, dict):
        return value
    shown: dict[str, Any] = {}
    for name, item in value.items():
        if name not in fields:
            shown[name] = [] if isinstance(item, list) else None
            continue
        part = fields[name]
        shown[name] = item if part is None else shown_part(item, part)
    return shown
