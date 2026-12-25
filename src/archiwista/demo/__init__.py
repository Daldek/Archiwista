"""The demo mode: one closed set, read by anyone, and nothing else (A-ADR-073).

The table ``[demo]`` of ``config.toml`` turns ``archiwista serve`` into a public,
read-only view of one closed set of one project: no accounts, no sessions, no
downloads, no writes, no jobs and no schedule. Three layers keep the rest in:

- ``archiwista.index.demo`` copies the set, and only it, into an index of its own;
- ``archiwista.demo.shown`` lists the routes the demo answers, the query parameters
  each takes and the fields of each answer: a route, a parameter or a field that is
  not listed, one added later too, is not shown;
- ``archiwista.demo.app`` builds the application from that list, refuses any other
  request before a route sees it and answers every error with a text of its own.
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class DemoSite:
    """What a server in demo mode shows.

    Parameters
    ----------
    project : str
        The key of the project.
    set_name : str
        The name of its closed set.
    index_file : Path
        The index ``build_demo_index`` wrote for them.
    notice : Path
        The deployment's text file every visit opens with
        (``archiwista.demo.notice``).
    """

    project: str
    set_name: str
    index_file: Path
    notice: Path
