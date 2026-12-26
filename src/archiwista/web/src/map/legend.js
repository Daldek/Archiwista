/**
 * The legend of the map views: the kit's <nogat-map-legend> (Nogat DEV-15.19, kit 1.5.0), one
 * card in the map's bottom-left corner (map/corners.js) with the heading „Legenda”, whose fold
 * the browser keeps (`archiwista/map-legend`; up to 860 px it opens folded), then the view's
 * parts, each a <section data-part> under its subheading: what the colours mean — never colour
 * alone, each swatch or symbol has its text (docs/SPEC.md 6.1, WCAG).
 *
 * The map view's parts: the previews on the map first (map/previews.js: the version shown,
 * the chosen year layer; map/own.js: the project's own files), then `files` („Pliki w
 * magazynie”: the outlines, a year layer's, or the grid's cells), `stations` (the shapes of
 * the station types, the fills of the „Kolor punktów” variable's coverage and the clusters, as
 * map/stations.js draws them; SPEC 6.7, 4.8.4), `area` („Obszar”), `sheets` („Siatka godeł”)
 * and in offline mode `offline`, a note alone. A station product has the stations in place of
 * the files. The comparison's parts are its sides' legends (views/compare.js).
 */

import "../../nogat/nogat-map-legend.js";
import { t } from "../labels/index.js";
import { map as L } from "../labels/map.js";
import { html } from "../ui.js";
import { scaleLabel } from "./sheets.js";
import { ClusterSymbol, STATION_SHAPES, STATION_STATES, StationSymbol } from "./stations.js";

/** Where the browser keeps the legend's fold (the kit's `storage-key`). */
export const LEGEND_KEY = "archiwista/map-legend";
const TEXTS = { title: L.legend.title };

/**
 * The legend's element in a home of its own over the map, bottom left: the map's legend
 * control moves it into the map's corner as the map starts (map/corners.js); without a map it
 * stays here. The view's parts are its children, rendered in place wherever it stands.
 *
 * @param {{home: {current: HTMLElement|null}, children: *}} props - `home`: the ref the
 *   element is given; `children`: the parts (`LegendPart`).
 */
export function MapLegend({ home, children }) {
  return html`<div class="map-legend-home">
    <nogat-map-legend ref=${home} storage-key=${LEGEND_KEY} texts=${TEXTS}>${children}</nogat-map-legend>
  </div>`;
}

/**
 * A part of the legend: the kit's <section data-part>, its subheading `label` (none
 * without), `wide` asking for the kit's wider card above 860 px where a legend needs room;
 * `class` "legend-section" lays out a part of buttons and notes (map.css).
 *
 * @param {{id: string, label?: string|null, wide?: boolean, class?: string, children: *}} props
 */
export function LegendPart({ id, label = null, wide = false, class: name = null, children }) {
  return html`<section class=${name ?? undefined} data-part=${id} data-label=${label ?? undefined}
    data-wide=${wide ? "" : undefined}>
    ${children}
  </section>`;
}

/**
 * A row of a part: a swatch of the map's colours (`sw-<kind>` of map.css), then its text.
 *
 * @param {{kind: string, children: *}} props
 */
export function SwatchRow({ kind, children }) {
  return html`<li class="nogat-legend-row"><span class=${`sw sw-${kind}`} aria-hidden="true"></span>
    <span>${children}</span></li>`;
}

/**
 * The map view's parts after the previews': the files or the stations, the area, the sheet
 * grid and offline mode's note.
 *
 * @param {object} props
 * @param {boolean} props.files - Outlines of files are shown.
 * @param {import("../types.js").MapView|undefined} props.view
 * @param {string} props.versions - The versions filter (`current` by default).
 * @param {{on: boolean, system: string, scale: string}} props.grid
 * @param {string|null} props.area - The name of the area chosen, none without.
 * @param {boolean} props.offline
 * @param {string|null} [props.layer] - Title of the chosen year layer: the outlines are its
 *   versions'.
 * @param {{variable: string|null, shape: string, aggregated: boolean, all?: boolean}|null}
 *   [props.stations] - The stations drawn: the "Kolor punktów" variable (none: points without
 *   a coverage colour), the shape its fills are drawn with, whether the view is the grid; `all`
 *   („Pokaż wszystko”): beside the files, without a fill.
 */
export function MapParts({ files, view, versions, grid, area, offline, layer = null, stations = null }) {
  const P = L.legend.parts;
  return [
    !files
      ? null
      : html`<${LegendPart} key="files" id="files" label=${P.files}><ul>
          ${view?.aggregated
            ? html`<${SwatchRow} kind="cells">${L.legend.cells}</${SwatchRow}>`
            : html`<${SwatchRow} kind="footprint">${layer === null
                ? t(L.legend.footprints, { versions: L.filters.versions_options[versions] ?? versions })
                : t(L.legend.layer_outlines, { title: layer })}</${SwatchRow}>`}
        </ul></${LegendPart}>`,
    stations
      ? html`<${LegendPart} key="stations" id="stations" label=${P.stations}>
          <${StationRows} ...${stations} />
        </${LegendPart}>`
      : null,
    area
      ? html`<${LegendPart} key="area" id="area" label=${P.area}>
          <ul><${SwatchRow} kind="area">${area}</${SwatchRow}></ul>
        </${LegendPart}>`
      : null,
    grid.on
      ? html`<${LegendPart} key="sheets" id="sheets" label=${P.sheets}><ul>
          <${SwatchRow} kind="sheet">${t(L.legend.sheets, {
            system: L.area.systems[grid.system] ?? grid.system,
            scale: scaleLabel(grid.scale),
          })}</${SwatchRow}>
        </ul></${LegendPart}>`
      : null,
    offline
      ? html`<${LegendPart} key="offline" id="offline"><p class="nogat-legend-note">${L.legend.offline}</p></${LegendPart}>`
      : null,
  ];
}

/**
 * The stations' rows: the shapes, the fills of the "Kolor punktów" variable, the cluster;
 * with `all` („Pokaż wszystko”) the points have no fill. Each symbol is map/stations.js's
 * drawing of the map's image.
 */
function StationRows({ variable, shape, aggregated, all = false }) {
  const S = L.stations.legend;
  return html`<p class="legend-sub">${S.shapes}</p>
    <ul>
      ${STATION_SHAPES.map(
        (name) => html`<li class="nogat-legend-row" key=${name}><${StationSymbol} shape=${name} state="shape" />
          <span>${S[name]}</span></li>`,
      )}
    </ul>
    ${variable
      ? html`<p class="legend-sub">${t(S.fills, { variable })}</p>
          <ul>
            ${STATION_STATES.map(
              (state) => html`<li class="nogat-legend-row" key=${state}><${StationSymbol} shape=${shape} state=${state} />
                <span>${S.states[state]}</span></li>`,
            )}
          </ul>`
      : html`<ul><li class="nogat-legend-row"><${StationSymbol} shape=${shape} state="unknown" />
          <span>${all ? S.all_products : S.no_variable}</span></li></ul>`}
    <ul>
      <li class="nogat-legend-row"><${ClusterSymbol} label="12" /><span>${S.cluster}</span></li>
      ${aggregated ? html`<li class="nogat-legend-row"><${ClusterSymbol} label="40" /><span>${S.cells}</span></li>` : null}
    </ul>`;
}
