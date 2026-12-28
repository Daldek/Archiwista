/**
 * „Zestaw”: the one set a demo shows (demo.js), in the place of „Projekty”: its
 * project, when it was closed, the way to the map and the catalog, and the files it
 * pins, each leading to its file card. The view's strip names the providers' lines.
 */

import { CARD_PINS, getProject } from "../api.js";
import { demoSite } from "../demo.js";
import { count, size, stamp } from "../format.js";
import { useResource } from "../hooks.js";
import { demo as L } from "../labels/demo.js";
import { T, t } from "../labels/index.js";
import { SHOW_ALL, SHOW_PARAM } from "../map/shown.js";
import { ViewLayout } from "../panels.js";
import { SourcesStrip, useProviderLines } from "../provider-lines.js";
import { Link } from "../router.js";
import { html, Icon, ProblemView, Spinner } from "../ui.js";
import { Badge, FileLink, loadCardStyles, pinStateName } from "./cards.js";
import { useGroupPins } from "./group-pins.js";

await loadCardStyles();

/** The view of the demo's set (route `projects`). */
export default function DemoSet() {
  const site = demoSite();
  const { data: card, error } = useResource((signal) => getProject(site.project, { pins: CARD_PINS, signal }), []);
  useProviderLines(card);
  const group = card?.groups[0] ?? null;
  const area = card?.area?.state === "ok" ? card.area.area_id : null;
  return html`<${ViewLayout} id="set"><div class="center-bar">
      <h1 class="view-title">${t(L.title, { set: site.set })}</h1>
      ${card ? html`<span class="faint">${t(L.of_project, { project: card.name })}</span>` : null}
    </div>
    <div class="cards-scroll">
      ${error ? html`<${ProblemView} problem=${error.problem} />` : null}
      ${!card && !error ? html`<${Spinner} />` : null}
      ${group
        ? html`<p>${L.intro}</p>
            <p class="chip-row">
              <${Badge} level="info">${count(group.counts.total, T.common.units.files)}</${Badge}>
              ${group.closed_at
                ? html`<${Badge} level="ok">${t(L.closed_at, { at: stamp(group.closed_at) })}</${Badge}>`
                : null}
            </p>
            <div class="pc-actions">
              <${Link} class="btn sm primary" view="map" params=${{ area_id: area, [SHOW_PARAM]: SHOW_ALL }}>
                <${Icon} name="map" size=${14} />${L.on_map}</${Link}>
              <${Link} class="btn sm" view="catalog"><${Icon} name="table" size=${14} />${L.in_catalog}</${Link}>
            </div>
            <${Pins} project=${site.project} group=${group} />`
        : null}
    </div>
    <${SourcesStrip} /></${ViewLayout}>`;
}

function Pins({ project, group }) {
  const C = L.columns;
  const { pins, search, more } = useGroupPins(project, group);
  return html`${search}<div class="table-wrap">
    <table class="projects-table">
      <thead><tr>
        <th scope="col">${C.file}</th>
        <th scope="col">${C.unit}</th>
        <th scope="col">${C.label}</th>
        <th scope="col" class="num">${C.size}</th>
        <th scope="col">${C.state}</th>
      </tr></thead>
      <tbody>
        ${pins.map((pin) => {
          const name = pin.version.slice(pin.version.lastIndexOf("/") + 1);
          return html`<tr key=${`${pin.producer}/${pin.version}`}>
            <td class="nw">${pin.slot && pin.store
              ? html`<${FileLink} class="row-link" store=${pin.store} slot=${pin.slot} version=${pin.version}>
                  ${name}</${FileLink}>`
              : name}</td>
            <td class="mono">${pin.unit ?? T.common.empty}</td>
            <td class="mono">${pin.label ?? T.common.empty}</td>
            <td class="num tabular">${size(pin.size_bytes)}</td>
            <td><${Badge} level=${pin.state === "ok" ? "ok" : "bad"}>${pinStateName(pin.state)}</${Badge}></td>
          </tr>`;
        })}
      </tbody>
    </table>
  </div>${more}`;
}
