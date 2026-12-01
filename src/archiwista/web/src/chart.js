/**
 * `KitChart`: a chart of Nogat's kit (`nogat/nogat-chart.js`, Nogat DEV-15.16, A-ADR-060) as a
 * Preact component, the one way the interface draws a chart over axes.
 *
 * ```js
 * html`<${KitChart} spec=${spec} range=${{min, max}} onDrawn=${(chart) => …} />`
 * ```
 *
 * The spec is the kit's (the head of `nogat-chart.js`): its scales, series, marks, legend,
 * readout and zoom, in the kit's Polish words with the dates as Archiwista writes a day
 * (`DATE_FORMAT`, ADR-016). The component draws it on mount, again in place when the spec
 * changes (so a spec is made once per answer: a new one is new data, which shows the whole
 * again), and empties its element when it goes. `range` is the range of x shown, kept outside
 * the chart (the address's `from` and `to`): set after each draw and whenever it changes, never
 * reported back (the kit's `zoom.set` and `zoom.reset` do not call `onRange`); `null` shows the
 * whole. `onDrawn` gets the kit's handle after each draw (its `plotWidth()`).
 */

import { drawChart } from "../nogat/nogat-chart.js";
import { html, loadStylesheet, useEffect, useLayoutEffect, useRef } from "./ui.js";

await loadStylesheet(new URL("../nogat/nogat-chart.css", import.meta.url));

/** A day in a chart's ticks, readout and range bar as everywhere else: `RRRR.MM.DD`. */
export const DATE_FORMAT = "YYYY.MM.DD";

/** Ends of a range closer than this (in x units) are the same end. */
const SAME = 1e-6;

/**
 * Show a range of x on a drawn chart, unless it shows it already.
 *
 * @param {ReturnType<typeof drawChart>} chart
 * @param {{min: number, max: number}|null} range - `null`: the whole.
 */
function showRange(chart, range) {
  const now = chart.zoom.range();
  if (!range) {
    if (now) chart.zoom.reset();
  } else if (!now || Math.abs(now.min - range.min) > SAME || Math.abs(now.max - range.max) > SAME) {
    chart.zoom.set(range.min, range.max);
  }
}

/**
 * A chart of the kit drawn from a spec.
 *
 * @param {{spec: object, range?: {min: number, max: number}|null,
 *   onDrawn?: (chart: ReturnType<typeof drawChart>) => void}} props
 */
export function KitChart({ spec, range = null, onDrawn }) {
  const host = useRef(null);
  const handle = useRef(null);
  const drawn = useRef(null);
  useLayoutEffect(() => {
    if (!handle.current) handle.current = drawChart(host.current, spec);
    else if (drawn.current !== spec) handle.current.update(spec);
    drawn.current = spec;
    showRange(handle.current, range);
    onDrawn?.(handle.current);
  }, [spec, range?.min, range?.max]);
  useEffect(
    () => () => {
      handle.current?.destroy();
      handle.current = null;
    },
    [],
  );
  // The kit sets its own classes on this element: Preact never changes its class
  return html`<div class="kit-chart" ref=${host}></div>`;
}
