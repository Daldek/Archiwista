/**
 * Style of the map views (docs/SPEC.md 5.4): a neutral background with the
 * packaged glyphs, and under the data the base map, drawn by Nogat's kit
 * (nogat/nogat-basemaps.js, DEV-15.15, A-ADR-061).
 *
 * The base maps are those the settings give the map (`basemap_entries` of
 * `GET /settings`): the entries of Nogat's catalogue the deployment allows,
 * in its order, a copy of `basemap_mirrors` in its provider's place, then the
 * deployment's own base maps, all in the catalogue's shape; none in offline
 * mode, so the browser asks nothing outside Archiwista. The page's CSP names
 * exactly their origins. The kit draws an entry under the first data layer
 * (`maplibreBasemap`): a TileJSON of the OpenMapTiles schema in its grey
 * style, names Polish where the tiles have them (`name:pl`, else Latin, else
 * local) in the packaged glyphs, its tiles checked to stay on the entry's
 * origin before any is asked; a raster as tiles, grey where the entry says
 * so. Each carries its credit in the map's attribution control. A base map
 * whose TileJSON or first tiles fail leaves the map and `onFailure` says so;
 * nothing switches by itself.
 *
 * The choice, made with the switcher of „Podkład mapy” in the map's top-right
 * corner (map/corners.js): outside team mode the kit's switcher keeps it in
 * the browser (`localStorage` `nogat-basemap`); in team mode it is the
 * account's preference `basemap` (A-ADR-047 decision 6), an id, `""` for
 * „bez podkładu” or `null` for the default. Either way the map opens on it
 * while it is offered, else on the first allowed catalogue entry marked as a
 * default, else on „bez podkładu” (Nogat's B3).
 */

import {
  maplibreBasemap,
  removeMaplibreBasemap,
  repaintMaplibreBasemap,
} from "../../nogat/nogat-basemaps.js";
import { GLYPHS } from "../maplibre.js";
import { onThemeChange, themeColors } from "../theme.js";

/**
 * The map's data colours, Archiwista's variables of styles.css (A-ADR-068): the name
 * `footprint` is `--map-footprint`.
 */
const DATA_COLORS = [
  "footprint",
  "cell",
  "hover",
  "sheet",
  "area",
  "own",
  "preview",
  "features",
  "paper",
  "label",
  "halo",
  "station",
  "station-line",
  "groundwater",
  "groundwater-line",
  "continuous",
  "continuous-line",
  "gaps",
  "gaps-line",
  "no-data-line",
  "unknown-line",
  "cluster",
  "cluster-line",
];
/** Under the data (and the whole map without a base map): the kit's grey of its base maps. */
const BACKGROUND = "var(--nogat-basemap-bg, var(--bg))";
/** The layer under which a base map goes: the first data layer. */
export const FIRST_DATA_LAYER = "cells-fill";
/** The switcher's value of „bez podkładu”. */
export const NO_BASEMAP = "none";
/** The kit's source of the base map: a tile that fails once it is drawn is no fault of the page. */
export const BASEMAP_SOURCE = "nogat-basemap";
/** Up to this width the credit folds behind „i” at the first drag (nogat-basemaps.css). */
export const CREDIT_FOLDS = "(max-width: 860px)";
/** The page's language: the base map's names in `name:pl`. */
const LOCALE = "pl";

/**
 * The map's colours as the theme shows them now: each data colour by its name (`DATA_COLORS`)
 * and `background`, what MapLibre and a canvas take.
 *
 * @returns {Object<string, string>}
 */
export function mapColors() {
  return themeColors({
    background: BACKGROUND,
    ...Object.fromEntries(DATA_COLORS.map((name) => [name, `var(--map-${name})`])),
  });
}

/**
 * The style a map view starts with: the background and the packaged glyphs;
 * the base map comes with `showBasemap` once the map has loaded.
 *
 * @returns {object} MapLibre style specification.
 */
export function mapStyle() {
  return {
    version: 8,
    glyphs: GLYPHS,
    // No shading: the outlines' flat extrusions (canvas.js) keep their colour.
    light: { anchor: "map", color: "white", intensity: 0 },
    sources: {},
    layers: [{ id: "background", type: "background", paint: { "background-color": mapColors().background } }],
  };
}

/**
 * Repaint a loaded map at every change of theme: its background, the kit's vector base map
 * (a raster keeps its tiles' colours) and each paint property of the layers `layers` gives
 * in the theme's colours, then `paint` what else the map draws in them.
 *
 * @param {*} map - A MapLibre map with its data layers.
 * @param {(colors: Object<string, string>) => object[]} layers - The data layers, as added.
 * @param {(colors: Object<string, string>) => void} [paint]
 * @returns {() => void} Stops it.
 */
export function followTheme(map, layers, paint) {
  return onThemeChange(() => {
    const colors = mapColors();
    map.setPaintProperty("background", "background-color", colors.background);
    repaintMaplibreBasemap(map);
    for (const layer of layers(colors)) {
      if (!map.getLayer(layer.id)) continue;
      for (const [property, value] of Object.entries(layer.paint ?? {})) {
        map.setPaintProperty(layer.id, property, value);
      }
    }
    paint?.(colors);
  });
}

/**
 * The switcher's value of an account's preference `basemap`.
 *
 * @param {string|null|undefined} preference - An id, `""` for none, `null` for the default.
 * @returns {string|null} The id, `NO_BASEMAP`, or `null` for the default.
 */
export function chosenOf(preference) {
  if (preference === "") return NO_BASEMAP;
  return preference ?? null;
}

/**
 * The account's preference `basemap` of the switcher's value.
 *
 * @param {string} id - An entry's id or `NO_BASEMAP`.
 * @returns {string} The id, `""` for none.
 */
export function preferenceOf(id) {
  return id === NO_BASEMAP ? "" : id;
}

/**
 * The base map a map opens on, as the kit's switcher shows it: the choice
 * while it is offered, else the first catalogue entry marked as a default,
 * else „bez podkładu”. Asked of a switcher not on the page, before the map's
 * own switcher has entries, so it is the same in every view of a map.
 *
 * @param {import("../types.js").BasemapEntry[]} entries - What the map offers.
 * @param {boolean} team - Team mode: the account's preference, not the browser's.
 * @param {string|null|undefined} [preference] - The account's `basemap`.
 * @returns {string} The id of an entry, or `NO_BASEMAP`.
 */
export function openingBasemap(entries, team, preference = null) {
  const switcher = document.createElement("nogat-basemaps");
  if (team) switcher.setAttribute("remember", "none");
  switcher.entries = entries;
  if (team) switcher.value = chosenOf(preference);
  return switcher.value;
}

/**
 * The entry of an id, or `null` for „bez podkładu” or an id not offered.
 *
 * @param {import("../types.js").BasemapEntry[]} entries
 * @param {string|null|undefined} id
 * @returns {import("../types.js").BasemapEntry|null}
 */
export function entryOf(entries, id) {
  return entries.find((entry) => entry.id === id) ?? null;
}

/**
 * Draw a base map under the data of a loaded map, in place of the one drawn
 * before, or take it off (`null`). A call that a later one overtakes draws
 * nothing.
 *
 * @param {*} map - A MapLibre map with its data layers.
 * @param {import("../types.js").BasemapEntry|null} entry
 * @param {object} [options]
 * @param {string} [options.before] - The lowest layer of the data; without
 *   it, the first layer above the background.
 * @param {(id: string) => void} [options.onFailure] - The entry's TileJSON or
 *   first tiles failed: the map shows the background and the data.
 */
export function showBasemap(map, entry, { before = FIRST_DATA_LAYER, onFailure } = {}) {
  if (!entry) {
    removeMaplibreBasemap(map);
    return;
  }
  const failed = (id) => {
    // The kit keeps the base map drawn before when the entry's TileJSON
    // fails: take it off, so the map shows what the note and the mark say.
    removeMaplibreBasemap(map);
    onFailure?.(id);
  };
  const options = { map, glyphs: GLYPHS, locale: LOCALE, before, onFailure: failed };
  // A failure has called `failed`; an overtaken call rejects with an AbortError.
  maplibreBasemap(entry, options).catch(() => {});
}
