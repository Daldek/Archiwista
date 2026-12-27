"""No control moves once a person can press it, whichever answer comes last.

A view reads several parts of the API at once. An answer that adds a field or a line
above a button takes the button from under the pointer: the browser gives a click
pressed at that moment to what lies there, and nothing starts. Each view is opened
with one answer after the other held back, on a computer and on a phone.
"""

import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.test_acceptance_v03 import call
from tests.e2e.test_project_card import PROJECT, with_area
from tests.e2e.test_projects_view import open_projects, served_store
from tests.fixtures.browser import Served, Tab

Serve = Callable[..., Served]

# Every answer of the API comes later than the one asked before it, the paths of
# ``window.name`` last of all; ``__moves`` has each control that moved after it was
# shown: its name and how far, in CSS px.
WATCH = """
(() => {
  const ask = window.fetch;
  let asked = 0;
  window.__pending = 0;
  window.fetch = async (...call) => {
    const url = new URL(String(call[0]?.url ?? call[0]), location.href);
    if (!url.pathname.startsWith("/api/")) return ask(...call);
    const ends = window.name.split(" ");
    const late = ends.some((end) => end && url.pathname.endsWith(end));
    const wait = (late ? 900 : 0) + 60 * (asked++ % 6);
    window.__pending += 1;
    try {
      const answer = await ask(...call);
      await new Promise((go) => setTimeout(go, wait));
      return answer;
    } finally {
      window.__pending -= 1;
    }
  };
  window.__moves = [];
  const places = new Map();
  // Its place in the page's layout: a sheet of a phone slides in by a transform.
  const topOf = (element) => {
    let top = 0;
    for (let at = element; at; at = at.offsetParent) top += at.offsetTop;
    return top;
  };
  const seen = { visibilityProperty: true };
  const look = () => {
    const controls = document.querySelectorAll(
      "main :is(button, a.btn, select, input)");
    for (const control of controls) {
      if (control.closest(".map-pane")) continue;  // the legend follows the map
      if (!control.offsetHeight || !control.checkVisibility(seen)) continue;
      const top = topOf(control);
      const down = places.has(control) ? top - places.get(control) : 0;
      if (Math.abs(down) > 2) {
        const name = control.getAttribute("aria-label") || control.textContent
          || control.name || control.id;
        window.__moves.push([name.trim().slice(0, 40), down]);
      }
      places.set(control, top);
    }
    requestAnimationFrame(look);
  };
  look();
})()
"""
VIEWS = {
    "catalog-projects": ("view=catalog&product=nmt", "/projects"),
    "catalog-products": ("view=catalog&product=nmt", "/products"),
    "map-projects": ("view=map&product=nmt", "/projects"),
    "map-products": ("view=map&product=nmt", "/products /settings"),
    "settings": ("view=setup", "/health"),
    "schedule": ("view=jobs&tab=schedule", "/settings"),
    "own-data": (f"view=projects&project={PROJECT}", "/exports"),
}
# An export and an entry of the schedule: the rows that a late answer moves or adds.
FILLED: tuple[tuple[str, dict[str, Any]], ...] = (
    (f"/projects/{PROJECT}/exports", {"name": "raba"}),
    (
        "/schedule",
        {
            "id": "arkusz",
            "name": "Arkusz",
            "producer": "kartograf",
            "command": "elevation download",
            "options": {
                "product": "nmt",
                "sheet": "N-34-130-D-d-2-4",
                "resolution": "1m",
                "vertical_crs": "EVRF2007",
            },
            "when": "*-*-* 00:30:00 UTC",
        },
    ),
)
# The button of a phone that opens the panel of a view.
PANELS = {"catalog": re.compile("^Filtry"), "map": re.compile("^Wybór")}
# How long a view has to get every answer.
ANSWERS_S = 30.0


def quiet(page: Page) -> None:
    """Wait until the page asked for all it shows and drew it."""
    deadline = time.monotonic() + ANSWERS_S
    still = 0
    while still < 6:  # an answer may ask for more
        assert time.monotonic() < deadline, "the page still waits for answers"
        page.wait_for_timeout(100)
        still = still + 1 if page.evaluate("window.__pending === 0") else 0


@pytest.mark.parametrize("width", [1366, 393])
@pytest.mark.parametrize("name", list(VIEWS))
def test_a_late_answer_moves_no_control_of_a_view(
    serve: Serve, tab: Tab, tmp_path: Path, name: str, width: int
) -> None:
    """The controls come when their places are known, and then stay."""
    # Arrange
    page = tab.page
    _, served = served_store(serve, tmp_path, with_area)
    page.set_viewport_size({"width": width, "height": 745})
    open_projects(page, served, served.token_url(), PROJECT)
    for path, body in FILLED:
        answer = call(page, "POST", path, body)
        assert answer["status"] < 300, answer
    tab.settle()
    address, late = VIEWS[name]
    page.evaluate("(late) => { window.name = late; }", late)
    page.add_init_script(WATCH)

    # Act
    page.goto(f"{served.base}/?{address}")
    panel = PANELS.get(name.partition("-")[0])
    if panel and width < 860:
        page.get_by_role("button", name=panel).click()
        page.wait_for_timeout(100)
        page.evaluate("window.__moves.length = 0")  # the person's own doing
    quiet(page)

    # Assert
    moves: list[Any] = page.evaluate("window.__moves")
    assert moves == []
    expect(page.locator("main").get_by_role("button").first).to_be_visible()
    tab.assert_clean()
