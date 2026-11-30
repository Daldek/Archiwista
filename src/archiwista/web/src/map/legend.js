/**
 * Legend of the map view: what the colours mean — never colour alone, each
 * swatch has its text (docs/SPEC.md 6.1, WCAG) — and the base map: Nogat's
 * switcher <nogat-basemaps> under „Podkłady kartograficzne” (A-ADR-061).
 * Offline mode says that there is no base map and why. The previews on the
 * map (map/previews.js: a version, the chosen year layer) put their own
 * sections, with their legends, at its top. A station product has the
 * stations' legend in place of the outlines' (SPEC 6.7, 4.8.4): the three
 * shapes of the station types, the five fills of the "Kolor punktów"
 * variable's coverage, each with its text, and the neutral cluster.
 */

import { BASEMAP_TEXTS } from "../../nogat/nogat-basemaps.js";
import { t } from "../labels/index.js";
import { map as L } from "../labels/map.js";
import { NARROW } from "../hooks.js";
import { html, Icon, useEffect, useId, useRef, useState } from "../ui.js";
import { scaleLabel } from "./sheets.js";
import { ClusterSymbol, STATION_SHAPES, STATION_STATES, StationSymbol } from "./stations.js";

/**
 * The legend card.
 *
 * @param {object} props
 * @param {import("../types.js").MapView|undefined} props.view
 * @param {string} props.versions - The versions filter (`current` by default).
 * @param {{on: boolean, system: string, scale: string}} props.grid
 * @param {boolean} props.area - An area is chosen.
 * @param {boolean} props.offline
 * @param {import("../types.js").BasemapEntry[]} props.basemaps - What the map
 *   offers (none: no switcher).
 * @param {string|null} props.basemap - The id shown, "none" for none; `null`
 *   until the choice is known.
 * @param {string[]} props.failed - Ids whose provider does not answer.
 * @param {boolean} props.team - Team mode: the account keeps the choice, not the browser.
 * @param {(id: string) => void} props.onBasemap - A person's choice: an id or "none".
 * @param {string|null} [props.layer] - Title of the chosen year layer: the
 *   outlines are its versions'.
 * @param {{variable: string|null, shape: string, aggregated: boolean}|null} [props.stations] -
 *   The station view in place of the outlines: the "Kolor punktów" variable
 *   (none: points without a coverage colour), the shape its fills are drawn
 *   with and whether the view is the grid.
 * @param {*} [props.children] - Sections of the previews on the map.
 */
export function Legend({
  view,
  versions,
  grid,
  area,
  offline,
  basemaps,
  basemap,
  failed,
  team,
  onBasemap,
  layer = null,
  stations = null,
  children,
}) {
  const id = useId();
  const [open, setOpen] = useState(() => !window.matchMedia(NARROW).matches);
  const action = open ? L.legend.hide : L.legend.show;
  return html`<section class=${`legend map-legend float-card ${open ? "" : "closed"}`} aria-labelledby=${`${id}-title`}>
    <button type="button" class="legend-title" aria-expanded=${open ? "true" : "false"} aria-controls=${`${id}-rows`}
      title=${action} onClick=${() => setOpen(!open)}>
      <span id=${`${id}-title`}>${L.legend.title}</span><${Icon} name=${open ? "down" : "chevron"} size=${14} />
    </button>
    <div id=${`${id}-rows`} class="legend-rows" hidden=${!open}>
      ${children}
      ${stations && !stations.all
        ? null
        : view?.aggregated
          ? html`<div class="legend-row"><span class="sw sw-cells" aria-hidden="true"></span>${L.legend.cells}</div>`
          : html`<div class="legend-row"><span class="sw sw-footprint" aria-hidden="true"></span>
              ${layer === null
                ? t(L.legend.footprints, { versions: L.filters.versions_options[versions] ?? versions })
                : t(L.legend.layer_outlines, { title: layer })}</div>`}
      ${stations ? html`<${StationLegend} ...${stations} />` : null}
      ${area ? html`<div class="legend-row"><span class="sw sw-area" aria-hidden="true"></span>${L.legend.area}</div>` : null}
      ${grid.on
        ? html`<div class="legend-row"><span class="sw sw-sheet" aria-hidden="true"></span>
            ${t(L.legend.sheets, { system: L.area.systems[grid.system] ?? grid.system, scale: scaleLabel(grid.scale) })}</div>`
        : null}
      ${offline
        ? html`<p class="legend-note">${L.legend.offline}</p>`
        : basemaps.length && basemap !== null
          ? html`<div class="legend-basemaps">
              <p class="legend-basemaps-title">${BASEMAP_TEXTS.group}</p>
              <${BasemapSwitcher} entries=${basemaps} value=${basemap} failed=${failed}
                team=${team} onChoose=${onBasemap} />
            </div>`
          : null}
    </div>
  </section>`;
}

/**
 * The stations' rows: shapes, the fills of the "Kolor punktów" variable, the
 * cluster; with `all` („Wszystkie produkty”) the points have no fill.
 */
function StationLegend({ variable, shape, aggregated, all = false }) {
  const S = L.stations.legend;
  return html`<div class="legend-sub">${S.shapes}</div>
    ${STATION_SHAPES.map(
      (name) => html`<div class="legend-row" key=${name}><${StationSymbol} shape=${name} state="shape" />${S[name]}</div>`,
    )}
    ${variable
      ? html`<div class="legend-sub">${t(S.fills, { variable })}</div>
          ${STATION_STATES.map(
            (state) => html`<div class="legend-row" key=${state}>
              <${StationSymbol} shape=${shape} state=${state} />${S.states[state]}</div>`,
          )}`
      : html`<div class="legend-row"><${StationSymbol} shape=${shape} state="unknown" />
          ${all ? S.all_products : S.no_variable}</div>`}
    <div class="legend-row"><${ClusterSymbol} label="12" />${S.cluster}</div>
    ${aggregated ? html`<div class="legend-row"><${ClusterSymbol} label="40" />${S.cells}</div>` : null}`;
}

/**
 * The kit's switcher <nogat-basemaps> (Nogat DEV-15.15): the entries, the one
 * shown and those that do not answer; a person's choice goes to `onChoose`.
 * The element draws its own radios; in team mode (`remember="none"`) it keeps
 * nothing in the browser. It draws them again only for new entries, so a
 * radio chosen by its keys keeps the focus.
 */
function BasemapSwitcher({ entries, value, failed, team, onChoose }) {
  const ref = useRef(null);
  const chosen = useRef(onChoose);
  chosen.current = onChoose;
  useEffect(() => {
    const element = ref.current;
    const changed = (event) => chosen.current(event.detail.id);
    element.addEventListener("change", changed);
    return () => element.removeEventListener("change", changed);
  }, []);
  const ids = entries.map((entry) => entry.id).join(",");
  useEffect(() => {
    ref.current.entries = entries;
  }, [ids]);
  useEffect(() => {
    ref.current.value = value;
  }, [ids, value]);
  useEffect(() => {
    for (const id of failed) ref.current.fail(id);
  }, [ids, failed]);
  return html`<nogat-basemaps ref=${ref} remember=${team ? "none" : undefined}></nogat-basemaps>`;
}
