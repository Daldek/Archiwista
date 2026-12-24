"""What this server serves: ``GET /api/v1/server`` (Nogat AGI-6.7; SPEC 9.2).

The answer is ``nogat-server/1`` (Nogat ``schemas/exchange/server-1.schema.json``,
copied into ``schemas/nogat/``) with one service, Archiwista itself: its
version as ``/health`` reports it, the relative base of its API (AGI-6.9), the
address of its GUI (Archiwista's entry of ``[nogat.gui]``, else ``/``) and its
capabilities in its own words, each only when this server serves it. Latarnik
and Goniec read it before a sign-in, so it needs no session in either mode
(``security._is_public``); every other rule of a request still applies. It
names no provider, terms or instance: those lines belong with the data answers.
"""

from importlib.metadata import version
from typing import Final, Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from archiwista.api.docs import SERVER_URL
from archiwista.api.stations import STATION_PRODUCER
from archiwista.shared_settings import TOOL
from archiwista.sources.registry import APP_DISTRIBUTION, PluginRegistry

router = APIRouter(tags=["health"])

SERVER_SCHEMA: Final = "nogat-server/1"


class ServerService(BaseModel):
    """One service of the server: Archiwista itself."""

    tool: str = Field(description="The tool, `archiwista`.")
    version: str = Field(description="Archiwista's version, as `/health` reports it.")
    api: dict[str, str] = Field(
        description=(
            "Each served major of the API and its base, relative to this document."
        )
    )
    capabilities: list[str] = Field(
        description=(
            "What this server serves, each only when served: `stores`, `map`,"
            " `previews` (with the render pool), `projects`, `jobs`, `schedule`"
            " and `commands` (the producers' commands run as jobs; with the"
            " background jobs), `stations` (while the Obserwator plugin is"
            " available)."
        )
    )
    gui: str = Field(
        description=(
            "The address of the interface: Archiwista's entry of `[nogat.gui]`"
            " of `nogat.toml`, else `/`."
        )
    )


class ServerDocument(BaseModel):
    """What this server serves, as Nogat's `nogat-server/1`."""

    model_config = ConfigDict(
        serialize_by_alias=True,
        validate_by_alias=True,
        validate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "schema": SERVER_SCHEMA,
                    "services": [
                        {
                            "tool": TOOL,
                            "version": "0.9.0",
                            "api": {"1": SERVER_URL},
                            "capabilities": [
                                "stores",
                                "map",
                                "previews",
                                "projects",
                                "jobs",
                                "schedule",
                                "commands",
                                "stations",
                            ],
                            "gui": "/",
                        }
                    ],
                }
            ]
        },
    )

    server_schema: Literal["nogat-server/1"] = Field(
        alias="schema", description=f"`{SERVER_SCHEMA}`."
    )
    services: list[ServerService] = Field(description="Archiwista, the one service.")


def capabilities(request: Request) -> list[str]:
    """Return what this server serves, in Archiwista's own words.

    ``previews`` needs the render pool, ``jobs``, ``schedule`` and
    ``commands`` the background jobs, and ``stations`` an available
    Obserwator plugin.
    """
    state = request.app.state
    registry: PluginRegistry = state.registry
    served = ["stores", "map"]
    if state.previews is not None:
        served.append("previews")
    served.append("projects")
    if state.jobs is not None:
        served += ["jobs", "schedule", "commands"]
    if registry.state(STATION_PRODUCER).status == "available":
        served.append("stations")
    return served


@router.head("/server", include_in_schema=False)
@router.get("/server", response_model=ServerDocument)
def get_server(request: Request) -> Response:
    """Tell what this server serves (`nogat-server/1`), also `HEAD`.

    Needs no session in either mode: a client asks before it signs in.
    """
    document = ServerDocument(
        schema=SERVER_SCHEMA,
        services=[
            ServerService(
                tool=TOOL,
                version=version(APP_DISTRIBUTION),
                api={"1": SERVER_URL},
                capabilities=capabilities(request),
                gui=request.app.state.gui.get(TOOL) or "/",
            )
        ],
    )
    body = document.model_dump_json().encode()
    if request.method == "HEAD":
        return Response(
            headers={"content-length": str(len(body))}, media_type="application/json"
        )
    return Response(body, media_type="application/json")
