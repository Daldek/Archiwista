/**
 * A map that cannot be drawn (map/canvas.js, map/compare.js): why, for people,
 * with the library's own message one click away and a link to the Catalog,
 * which lists the same files and stations without a map.
 */

import { map as L } from "../labels/map.js";
import { Link } from "../router.js";
import { html, Tech, useState } from "../ui.js";

/**
 * The note over a map that failed. A browser without WebGL2 is told so; any
 * other failure is the map's own `text`.
 *
 * @param {{failure: Error, text: string, params?: Object<string, *>}} props -
 *   `params`: the address's parameters the Catalog keeps (filters, area).
 */
export function MapFailure({ failure, text, params }) {
  const [webgl2] = useState(() => Boolean(document.createElement("canvas").getContext("webgl2")));
  return html`<div class="map-failure float-card" role="alert">
    <${Tech} value=${[[L.failure.message, failure.message ?? String(failure)]]}>
      ${webgl2 ? text : L.failure.no_webgl2}</${Tech}>
    <${Link} view="catalog" params=${params}>${L.failure.catalog}</${Link}>
  </div>`;
}
