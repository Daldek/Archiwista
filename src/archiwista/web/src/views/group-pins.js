/**
 * The pins of a set, however many: its card gives the first `CARD_PINS` with
 * every pin counted (`counts`); „Pokaż więcej” and the search ask the server
 * for the others (`GET /projects/{project}/groups/{group}/pins`), at most
 * `MOST_PINS` on the page at once, so that a set of tens of thousands of
 * sheets neither travels whole nor stops the browser.
 */

import { CARD_PINS, listGroupPins } from "../api.js";
import { int } from "../format.js";
import { useResource } from "../hooks.js";
import { T, t } from "../labels/index.js";
import { projects as L } from "../labels/projects.js";
import { html, ProblemView, useEffect, useState } from "../ui.js";

// Most pins listed at once: the server's own limit of the list.
const MOST_PINS = 1000;
const TYPING_MS = 300;

/**
 * The pins of a set to show, and the parts that find the others.
 *
 * @param {string} project - Project id.
 * @param {import("../types.js").ProjectGroup} group - Of a card read with `pins`.
 * @returns {{pins: import("../types.js").ProjectPin[], search: *, more: *}}
 *   `search` stands above the list, `more` below it; both null in a set the
 *   card gives whole.
 */
export function useGroupPins(project, group) {
  const { total } = group.counts;
  const whole = total <= group.pins.length;
  const [typed, setTyped] = useState("");
  const [text, setText] = useState("");
  const [want, setWant] = useState(CARD_PINS);
  useEffect(() => {
    // Not when the card opens: the timer would undo „Pokaż więcej” pressed at once.
    if (typed.trim() === text) return undefined;
    const timer = setTimeout(() => {
      setText(typed.trim());
      setWant(CARD_PINS);
    }, TYPING_MS);
    return () => clearTimeout(timer);
  }, [typed]);
  const asked = !whole && (text !== "" || want > CARD_PINS);
  const found = useResource(
    (signal) =>
      asked
        ? listGroupPins(project, group.name, { q: text, limit: want }, { signal })
        : Promise.resolve(null),
    [project, group.name, asked, text, want, group.pins],
  );
  if (whole) return { pins: group.pins, search: null, more: null };
  const page = (asked && found.data) || { total, items: group.pins };
  const shown = page.items.length;
  const next = Math.min(want + CARD_PINS, MOST_PINS);
  return {
    pins: page.items,
    search: html`<input type="search" class="pc-pins-search" value=${typed} autocomplete="off"
      spellcheck="false" aria-label=${t(L.card.pins_search_label, { group: group.name })}
      placeholder=${L.card.pins_search} onInput=${(event) => setTyped(event.currentTarget.value)} />`,
    more: html`<div class="pc-pins-more">
      ${found.error ? html`<${ProblemView} problem=${found.error.problem} compact />` : null}
      <span class="faint tabular" role="status">${page.total
        ? t(L.card.pins_shown, { shown: int(shown), total: int(page.total) })
        : L.card.pins_none_found}</span>
      ${shown < page.total && want < MOST_PINS
        ? html`<button type="button" class="btn sm" disabled=${asked && found.loading}
            onClick=${() => setWant(next)}>${T.common.actions.show_more}</button>`
        : null}
      ${shown < page.total && want >= MOST_PINS
        ? html`<span class="faint">${L.card.pins_narrow}</span>`
        : null}
    </div>`,
  };
}
