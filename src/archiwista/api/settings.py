"""Settings over HTTP: ``GET /settings``, ``PUT /settings`` (SPEC 9.2, 5.5).

``GET`` answers any session (the interface needs the base maps and offline
mode: ``basemap_entries``, what the map offers, A-ADR-061). ``PUT`` replaces
all settings: it needs ``settings.write`` (an administrator; the local owner
is one, A-ADR-029), and validates like the configuration file (problems per
field) and then the directories: they exist and can be read, producer
directories are not nested, the producer accepts each new or moved one. A
rejected change keeps the file and the settings in effect. A saved change
reaches subscribers (the scan scheduler) and the CSP of the following
responses, and the action log gets the settings it changed, before and after
(``settings.update``). The tables ``[team]`` and ``[demo]`` are neither shown nor
changed: a change writes back those the server read when it started (ADR-046), and the
read-only ``basemap_entries`` a body carries is ignored. So is ``derived``:
the default store and project directory of ``nogat.toml`` stay in effect and
are never written, whether a body gives them back or leaves them out
(ADR-066). The download schedule (``[[schedule]]``, ``[schedule_alert]``) is
neither shown nor changed here either: a change keeps the one in effect,
which ``/schedule`` changes (A-ADR-065). The year types of the station views
are each person's own
(``GET``/``PUT /preferences``), not a setting.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from archiwista.api.dependencies import authorizer, settings_service
from archiwista.api.errors import problem_responses
from archiwista.api.models import Settings
from archiwista.auth import Principal
from archiwista.auth.authorize import Authorizer
from archiwista.config import AppSettings, SettingsService, parse_settings
from archiwista.security import current_principal
from archiwista.state import StateStore

router = APIRouter(prefix="/settings", tags=["settings"])

_Principal = Annotated[Principal, Depends(current_principal)]
_Settings = Annotated[SettingsService, Depends(settings_service)]
# Fields the server builds for the page, which a body never sets.
_READ_ONLY = {"basemap_entries", "derived"}


def settings_writer(
    principal: _Principal, decisions: Annotated[Authorizer, Depends(authorizer)]
) -> Principal:
    """Return the principal allowed to change settings, or refuse with ``403``."""
    decisions.require(principal, "settings.write")
    return principal


def save_settings(service: SettingsService, body: Settings) -> Settings:
    """Validate and save complete new settings; return those in effect.

    Fields the body omits take their defaults, a store without ``kind`` has
    it detected; the tables ``[team]`` and ``[demo]`` stay as the server read them, the
    schedule as it is in effect, and the read-only ``basemap_entries`` is
    ignored.

    Raises
    ------
    SettingsValidationError
        A value or a directory is unusable; nothing changes.
    """
    given = body.model_dump(mode="json", exclude_unset=True, exclude=_READ_ONLY)
    changed = parse_settings(given)

    def kept(current: AppSettings) -> AppSettings:
        return changed.model_copy(
            update={
                "team": current.team,
                "demo": current.demo,
                "schedule": current.schedule,
                "schedule_alert": current.schedule_alert,
            }
        )

    _, after = service.modify(kept)
    return Settings.of(after)


def log_change(
    state: StateStore, actor: Principal, before: Settings, after: Settings
) -> None:
    """Log the settings a change changed, before and after (``settings.update``).

    A change that changed nothing writes nothing.
    """
    old = before.model_dump(mode="json", exclude=_READ_ONLY)
    new = after.model_dump(mode="json", exclude=_READ_ONLY)
    changed = sorted(key for key in new if old.get(key) != new[key])
    if changed:
        state.record(
            actor,
            "settings.update",
            "settings",
            before={key: old.get(key) for key in changed},
            after={key: new[key] for key in changed},
        )


@router.get("", response_model=Settings, responses=problem_responses())
def get_settings(principal: _Principal, service: _Settings) -> Settings:
    """Return the settings in effect: stores, project directories, basemaps."""
    return Settings.of(service.get())


@router.put("", response_model=Settings, responses=problem_responses(403, 400))
def put_settings(
    body: Settings,
    principal: Annotated[Principal, Depends(settings_writer)],
    service: _Settings,
    decisions: Annotated[Authorizer, Depends(authorizer)],
) -> Settings:
    """Replace all settings (administrator); answer those now in effect.

    Invalid values or unusable directories answer `400 validation_error`
    with `problems` (`code`, `field`, `message`, and `reason` and `hint` of a
    directory the producer refuses, e.g. a store without its marker) and
    change nothing. Changing offline mode or the base maps changes the CSP of
    later responses; `basemap_entries` is read only and ignored. The action log
    gets the settings that changed, before and after (`settings.update`).
    """
    before = Settings.of(service.get())
    after = save_settings(service, body)
    log_change(decisions.state, principal, before, after)
    return after
