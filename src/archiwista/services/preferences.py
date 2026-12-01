"""Each person's own preferences (ADR-047 decision 6, plan v0.4 C12).

The preferences of a principal are its account's: a signed-in person's, an
agent's account's, and ``local`` for the owner of a local installation (and
the command line, which acts as the owner). They hold the year type
remembered for hydro and for meteo data (the numbering of the station views
without ``year_type``), the base map of the map and the person's path aliases.
``read_preferences`` gives the defaults before the first change, and the id of
a catalogue entry for a base map an earlier Archiwista kept by its name
(A-ADR-061); ``save_preferences`` replaces them all, refusing a base map the
map does not offer unless it is the one already kept. Nothing is logged:
preferences change what one person sees, not what anyone may do. A path alias
only changes the paths shown and copied (``CopyPath.personal``); no route reads
a path through one.
"""

import logging

from pydantic import ValidationError

from archiwista.api.models import Preferences
from archiwista.auth import Principal
from archiwista.basemaps import LEGACY_PREFERENCE_NAMES
from archiwista.config import AppSettings
from archiwista.errors import InvalidChangeError
from archiwista.messages import message
from archiwista.state import StateStore

logger = logging.getLogger(__name__)


def read_preferences(state: StateStore, principal: Principal) -> Preferences:
    """Return a principal's preferences: the defaults before the first change.

    A document the table holds that no longer validates (e.g. a server
    prefix of another system, restored from a backup) gives the defaults
    too, with a warning in the server's log, until the person saves new ones.
    A ``basemap`` that names one of the two base maps Archiwista built in
    before 0.5 („OpenFreeMap szary”, „OSM GUGiK szary (tylko Polska)”) reads
    as the id of its catalogue entry (``openfreemap``, ``gugik-osm``); any
    other value is read as kept, and the map opens on its default while the
    value names no base map it offers.
    """
    record = state.preferences(principal.id)
    if record is None:
        return Preferences()
    try:
        preferences = Preferences.model_validate(record.document)
    except ValidationError as error:
        logger.warning(
            "The preferences of %s are not valid, the defaults apply: %s",
            principal.id,
            error,
        )
        return Preferences()
    renamed = LEGACY_PREFERENCE_NAMES.get(preferences.basemap or "")
    if renamed is None:
        return preferences
    return preferences.model_copy(update={"basemap": renamed})


def save_preferences(
    state: StateStore,
    settings: AppSettings,
    principal: Principal,
    preferences: Preferences,
) -> Preferences:
    """Replace a principal's preferences; return them as saved.

    ``basemap`` is the id of a base map the settings give the map (an
    allowed entry of the catalogue or an own base map, offline or not), ``""``
    or ``null``; a value no longer offered may stay as it is kept, so that
    saving the other preferences does not need a new choice.

    Raises
    ------
    InvalidChangeError
        ``basemap`` names no base map of the settings and is not the one kept
        (``400 validation_error``, reason ``unknown_basemap``,
        ``details.basemaps`` the ids a person may choose).
    NotFoundError
        The principal's account no longer exists.
    """
    ids = list(settings.basemap_ids())
    chosen = preferences.basemap
    if (
        chosen
        and chosen not in ids
        and chosen != read_preferences(state, principal).basemap
    ):
        raise InvalidChangeError(
            message(
                "preferences.unknown_basemap",
                basemap=chosen,
                ids=", ".join(ids) or "–",
            ),
            reason="unknown_basemap",
            details={"basemaps": ids},
        )
    record = state.set_preferences(principal.id, preferences.model_dump(mode="json"))
    return Preferences.model_validate(record.document)
