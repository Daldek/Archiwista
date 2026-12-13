/**
 * The corners of a map (Nogat DEV-15.19, ECO-103; kit 1.5.0; plan 0.9.0 G6 to G8): top right
 * the kit's base-map control, bottom left the kit's legend control, bottom right MapLibre's
 * zoom, „Pokaż cały zasięg danych”, the scale and the credit (map/canvas.js), top left the year
 * buttons (map/previews.js).
 *
 * Top right, `maplibreBasemapControl` draws the button „Podkład mapy”, whose dialog beside it
 * (a sheet from the bottom up to 860 px) holds the kit's switcher <nogat-basemaps> with the
 * base maps the settings give the map (map/style.js, A-ADR-061); without an entry, offline
 * included, there is no button. Outside team mode the switcher keeps a person's choice in the
 * browser (`nogat-basemap`); in team mode (`remember="none"`) the choice is the account's
 * preference `basemap`, saved with `PUT /preferences` (A-ADR-047 decision 6). Bottom left,
 * `maplibreLegendControl` holds the view's <nogat-map-legend> (map/legend.js `MapLegend`),
 * which the view renders in a home of its own and the control moves into the corner as the map
 * starts; without a map it stays at home, in the same place.
 *
 * The comparison has the same corners on its stage, over both maps (`stage`): one control,
 * whose choice draws both maps, and one legend; its maps keep their own zoom, scale and credit.
 */

import { maplibreBasemapControl } from "../../nogat/nogat-basemaps.js";
import { maplibreLegendControl } from "../../nogat/nogat-map-legend.js";
import { useApp } from "../context.js";
import { useEffect, useMemo, useRef, useState } from "../ui.js";
import { entryOf, openingBasemap, preferenceOf } from "./style.js";

const NO_ENTRIES = [];

/**
 * The base map a map view shows and a person's choice of it.
 *
 * @typedef {object} BasemapChoice
 * @property {import("../types.js").BasemapEntry[]} entries - What the map offers (none: no
 *   button).
 * @property {boolean} team - Team mode: the account keeps the choice, not the browser.
 * @property {string|null} shown - The id shown, "none" for „bez podkładu”; `null` until the
 *   choice is known (in team mode, the account's preferences).
 * @property {import("../types.js").BasemapEntry|null} entry - The base map to draw.
 * @property {number} attempt - Grows with each choice, so one that failed is asked again.
 * @property {string[]} failed - Ids whose provider does not answer.
 * @property {boolean} unsaved - The account's preference could not be saved.
 * @property {(id: string) => void} choose - A person's choice: an id or "none".
 * @property {(id: string) => void} fail - An entry's TileJSON or first tiles failed.
 */

/**
 * The base map of a map view: the choice kept as the switcher keeps it, else the opening one
 * (map/style.js `openingBasemap`); in team mode a choice is saved as the account's preference.
 *
 * @returns {BasemapChoice}
 */
export function useBasemapChoice() {
  const { session, settings, preferences, preferencesError, savePreferences } = useApp();
  const [chosen, setChosen] = useState(undefined);
  const [attempt, setAttempt] = useState(0);
  const [failed, setFailed] = useState([]);
  const [unsaved, setUnsaved] = useState(false);
  const team = Boolean(session?.team);
  const entries = settings?.basemap_entries ?? NO_ENTRIES;
  const ids = entries.map((entry) => entry.id).join(",");
  // In team mode no base map is asked for before the account's choice is known (its
  // preferences); outside it the browser keeps the choice.
  const known = settings !== undefined && (!team || preferences !== undefined || preferencesError !== undefined);
  const opening = useMemo(
    () => (known ? openingBasemap(entries, team, preferences?.basemap) : null),
    [known, ids, team, preferences?.basemap],
  );
  const shown = chosen ?? opening;
  return {
    entries,
    team,
    shown,
    entry: entryOf(entries, shown),
    attempt,
    failed,
    unsaved,
    choose: (id) => {
      setChosen(id);
      setAttempt((n) => n + 1);
      setFailed((marked) => marked.filter((other) => other !== id));
      if (!team) return;
      setUnsaved(false);
      savePreferences({ basemap: preferenceOf(id) }).catch(() => setUnsaved(true));
    },
    fail: (id) => setFailed((marked) => (marked.includes(id) ? marked : [...marked, id])),
  };
}

/**
 * Put the corners on a map once it has started: the base-map control top right holding the
 * view's switcher, and the legend control bottom left holding the legend's element. On the
 * comparison's stage the controls stand in the stage's own corners (`stage`), over both maps,
 * as MapLibre would place them in a map's; the first map lends them its size.
 *
 * @param {*} map - The MapLibre map (the comparison's first), `null` until it starts.
 * @param {{current: HTMLElement|null}} legend - The view's <nogat-map-legend>.
 * @param {BasemapChoice} choice
 * @param {{current: HTMLElement|null}|null} [stage] - The comparison's stage, whose children
 *   `.maplibregl-ctrl-top-right` and `.maplibregl-ctrl-bottom-left` are its corners.
 */
export function useMapCorners(map, legend, choice, stage = null) {
  const switcher = useSwitcher(choice);
  useEffect(() => {
    if (!map || !legend.current) return undefined;
    const controls = [
      [maplibreBasemapControl(switcher), "top-right"],
      [maplibreLegendControl(legend.current), "bottom-left"],
    ];
    for (const [control, position] of controls) {
      if (!stage) {
        map.addControl(control, position);
        continue;
      }
      // As MapLibre's addControl: a bottom corner stacks each new control above the others.
      const corner = stage.current.querySelector(`:scope > .maplibregl-ctrl-${position}`);
      const element = control.onAdd(map);
      if (position.startsWith("bottom")) corner.prepend(element);
      else corner.append(element);
    }
    return () => {
      for (const [control] of controls) {
        // A map that is gone has taken its own controls off already.
        if (stage) control.onRemove(map);
        else if (map.hasControl(control)) map.removeControl(control);
      }
    };
  }, [map]);
}

/**
 * The kit's switcher <nogat-basemaps>, made once and kept in step with the choice: its entries
 * once the choice is known (none before, so no button), the base map shown, the marks of
 * those that do not answer, and in team mode `remember="none"`. A person's choice goes to
 * `choice.choose`.
 *
 * @param {BasemapChoice} choice
 * @returns {HTMLElement} The switcher, for the base-map control.
 */
function useSwitcher(choice) {
  const [switcher] = useState(() => document.createElement("nogat-basemaps"));
  const { entries, team, shown, failed } = choice;
  const chosen = useRef(choice.choose);
  chosen.current = choice.choose;
  const offered = shown === null ? "" : entries.map((entry) => entry.id).join(",");
  useEffect(() => {
    const changed = (event) => chosen.current(event.detail.id);
    switcher.addEventListener("change", changed);
    return () => switcher.removeEventListener("change", changed);
  }, []);
  useEffect(() => {
    if (team) switcher.setAttribute("remember", "none");
    else switcher.removeAttribute("remember");
  }, [team]);
  useEffect(() => {
    switcher.entries = shown === null ? NO_ENTRIES : entries;
  }, [offered]);
  useEffect(() => {
    if (shown !== null) switcher.value = shown;
  }, [offered, shown]);
  useEffect(() => {
    for (const id of failed) switcher.fail(id);
  }, [offered, failed]);
  return switcher;
}
