/**
 * The chart of a station's series: the tab „Wykres” of the station card
 * (docs/SPEC.md 6.7 „Wykres” and sketch 6.5 k; ADR-045 decision
 * 11, A-ADR-051), drawn by Nogat's kit chart module (`chart.js` `KitChart` over
 * `nogat/nogat-chart.js`, Nogat DEV-15.16, A-ADR-060).
 *
 * It draws one of the charts the card names (`charts` of `GET
 * /stations/{code}`: the address's `chart_dataset`, else its `dataset`, else
 * the first: a series of days, else of months, else the annual chart of the
 * half-year characteristics) from `GET /stations/{code}/series` for one
 * variable or two (`chart_variable`, `H` or `H,Q`; by default the address's
 * „Kolor punktów” `color`, else the chart's first), in the address's
 * `year_type` as the card, with `max_points` the plot's width in pixels (the
 * kit's `plotWidth()`, at most 2,000). Without `from` and `to` it shows the
 * variables' known span, the whole period their labels count: one of more units
 * than the plot has pixels comes as the least, mean and greatest value of
 * intervals, drawn as a band with the mean line and the note „wykres
 * uproszczony: min./śr./maks. z N dni”; a range of at most as many units as
 * pixels comes as each unit's value. A monthly series is drawn per variable: the
 * monthly mean as the line and the band from the monthly minimum to the maximum,
 * as IMGW-PIB published them. The annual chart („Roczne (z charakterystyk
 * półrocznych)”) draws per hydrological year the maximum and the minimum
 * Archiwista found in the half-year characteristics, each a dot on its line,
 * hollow for an incomplete year (one half without a value); it numbers
 * hydrological years whatever the card's year type, and the card says so beside
 * the switch.
 *
 * The range shown is the address's `from` and `to`: the kit's gestures (a drag
 * over the plot, Ctrl with the wheel, Shift with a drag, two fingers, the keys
 * `+`, `−` and the arrows past the range's edge, the bar under the chart) settle
 * a range, which `onRange` writes there in whole days, and the answer of that
 * range comes at the plot's width; `0`, a double click and „Cały zakres” remove
 * it. The wheel alone scrolls the page. Days are the kit's day numbers on a
 * `date` axis, each point at the middle of the days it covers, and are written
 * `RRRR.MM.DD` (`DATE_FORMAT`).
 *
 * A point without a value breaks the line, and so does a gap between two points
 * (a point without a value is put into the gap: never a line across it); each
 * gap (`gaps`, the gaps the variable's label counts: ADR-045 erratum 1) is a
 * grey `span` over its days, also one shorter than an interval. A unit without a
 * value outside them is no gap of the label (not known, or outside its years
 * y1–y2): no span. A value alone between two without one is a dot. Extremes the
 * provider published are dots, an accumulated sum a diamond (`markers`). A
 * second variable of another unit gets the right axis (`y2.side: "right"`). The
 * kit's readout gives the days and values under the pointer or the keys, and
 * the line under the chart what it cannot: a variable's gap or unknown value,
 * the provider's extremes of those days with their dates, an annual extreme's
 * days, half-year and occurrences. A line below sums the range, the points and
 * the gaps. The lines the providers' terms require with the chart's data, of a
 * monthly and an annual chart too, join the card's one strip
 * (provider-lines.js). The comparison of stations (views/station-compare.js)
 * draws its panels with `plotSpec` of this module.
 */

import { entries } from "../../nogat/nogat-app-menu.js";
import { copyHandoff, downloadHandoff, TEXTS as HANDOFF } from "../../nogat/nogat-handoff.js";
import { getStationHandoff, getStationSeries } from "../api.js";
import { DATE_FORMAT, KitChart } from "../chart.js";
import { useApp } from "../context.js";
import { count, day } from "../format.js";
import { useResource, useSize } from "../hooks.js";
import { providerName, t } from "../labels/index.js";
import { station as L } from "../labels/station.js";
import { useProviderLines } from "../provider-lines.js";
import { setParams } from "../router.js";
import {
  html,
  Icon,
  ProblemView,
  Seg,
  Spinner,
  Tech,
  useId,
  useMemo,
  useRef,
  useState,
} from "../ui.js";

const C = L.chart;
/** Address parameters of the chart: its range, its series and its variables. */
export const CHART_PARAMS = ["from", "to", "chart_dataset", "chart_variable"];
/** The most points of a variable the API gives (SPEC 9.2). */
export const MAX_POINTS = 2000;
const DAY = 86_400_000;
/** Height of the plot, px; the axes' labels lie outside it. */
export const PLOT_HEIGHT = 180;
/** The space of a value axis beside the plot, px: left, and right for a second unit. */
export const AXIS_WIDTH = 56;
/**
 * The kit's frame around the plot, px (`nogat-chart.js`, `chartLayout`): above it, under
 * it with the time axis's labels and without them, and right of it without a second axis;
 * a chart narrower than `SMALL` has the smaller ones. Charts one above another (the
 * comparison) have one plot height so.
 */
const FRAME = {
  wide: { top: 26, labelled: 38, bare: 8, rim: 16 },
  small: { top: 16, labelled: 28, bare: 6, rim: 10 },
};
const SMALL = 500;
/** The colour classes of the kit (`nogat-chart.css`) of the first and second variable. */
const SERIES = ["s1", "s2"];
/** The GUI a station's series is handed to (A-ADR-052), by its registry name. */
const HANDOFF_TARGET = "hydrolog";
/** „Do Hydrologa” before and between its actions. */
const HANDOFF_IDLE = { busy: false, note: null, byHand: false, problem: null };
/** The px a label of a year needs on the axis of an annual chart. */
const YEAR_PX = 46;
/** Units as people write them. */
const UNITS = { "m3/s": "m³/s", degC: "°C" };
/** A value in the readout and its line: as the API gives it, to three decimals. */
const NUMBER = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 3 });

/**
 * The time at the start of a day `YYYY-MM-DD` (UTC), ms.
 *
 * @param {string} iso
 * @returns {number}
 */
export function msOf(iso) {
  const [year, month, date] = iso.split("-").map(Number);
  return Date.UTC(year, month - 1, date);
}

/**
 * The day `YYYY-MM-DD` of a time (UTC).
 *
 * @param {number} ms
 * @returns {string}
 */
export function isoOf(ms) {
  return new Date(ms).toISOString().slice(0, 10);
}

/**
 * The day number of a day `YYYY-MM-DD`: days since 1970-01-01, the x of the kit's `date`
 * axis.
 *
 * @param {string} iso
 * @returns {number}
 */
export function dayOf(iso) {
  return Math.round(msOf(iso) / DAY);
}

/**
 * The day `YYYY-MM-DD` of a day number.
 *
 * @param {number} number
 * @returns {string}
 */
export function isoOfDay(number) {
  return isoOf(number * DAY);
}

/**
 * A unit as people write it: `m³/s`, `°C`.
 *
 * @param {string} unit - As the API gives it (`m3/s`, `degC`).
 * @returns {string}
 */
export function unitText(unit) {
  return UNITS[unit] ?? unit;
}

/**
 * The chart the address chooses among the card's: its `chart_dataset`, else
 * its `dataset`, else the first (days, then months, then annual).
 *
 * @param {import("../types.js").StationChartChoice[]} charts - Of the card.
 * @param {Object<string, string>} params
 * @returns {import("../types.js").StationChartChoice|null}
 */
export function chosenChart(charts, params) {
  return (
    charts.find((item) => item.dataset === params.chart_dataset) ??
    charts.find((item) => item.dataset === params.dataset) ??
    charts[0] ??
    null
  );
}

/**
 * The tab „Wykres” of the station card: the series and variables, the chart
 * of the address's range and the line summing it.
 *
 * @param {{station: import("../types.js").StationItem,
 *   charts: import("../types.js").StationChartChoice[], params: Object<string, string>,
 *   names: Map<string, string>, actions?: ((shown: {dataset: string, keys: string[]}) => *)|null}} props
 *   - `charts`: those of the card; `names`: the datasets' names; `actions`: more
 *   buttons of its toolbar for the series and variables it shows („Porównaj z…”),
 *   of a daily series only.
 */
export function StationChartTab({ station, charts, params, names, actions = null }) {
  const chosen = chosenChart(charts, params);
  if (!chosen) return html`<p class="faint">${C.none}</p>`;
  return html`<${SeriesChart} key=${chosen.dataset} station=${station} charts=${charts}
    chosen=${chosen} params=${params} names=${names} actions=${actions} />`;
}

/**
 * The chart's variables: those of the address the chart has (one or two),
 * else its „Kolor punktów”, else the chart's first.
 *
 * @param {import("../types.js").StationChartChoice} choice
 * @param {Object<string, string>} params
 * @returns {string[]}
 */
export function chartKeys(choice, params) {
  const keys = choice.variables.map((item) => item.key);
  const asked = [...new Set((params.chart_variable ?? "").split(","))].filter((key) => keys.includes(key));
  if (asked.length) return asked.slice(0, 2);
  return [keys.includes(params.color) ? params.color : keys[0]];
}

function SeriesChart({ station, charts, chosen, params, names, actions }) {
  const keys = chartKeys(chosen, params);
  const [box, setBox] = useState(null);
  const { width } = useSize(box);
  const annual = chosen.resolution === "annual";
  const units = keys.map((key) => variableOf(chosen, key).unit);
  const twoAxes = units.length > 1 && units[0] !== units[1];
  const [measured, setMeasured] = useState(null);
  const plot = plotOf(measured, width, twoAxes);
  const maxPoints = Math.min(MAX_POINTS, plot);
  const from = params.from ?? null;
  const to = params.to ?? null;
  // An annual chart numbers hydrological years whatever the card's switch says.
  const yearType = annual ? null : (params.year_type ?? null);
  const query = {
    store: station.store,
    provider: station.provider,
    dataset: chosen.dataset,
    resolution: annual ? "annual" : null,
    variable: keys,
    from,
    to,
    year_type: yearType,
    max_points: maxPoints,
  };
  const chart = useResource(
    (signal) => (maxPoints > 0 ? getStationSeries(station.station_code, query, { signal }) : Promise.resolve(null)),
    [station.store, station.provider, station.station_code, chosen.dataset, keys.join(","), from ?? "", to ?? "", yearType ?? "", maxPoints],
  );
  // The whole series as the API gave it without a range: the bound of a zoom out.
  const whole = useRef(null);
  const data = chart.data ?? null;
  useProviderLines(data);
  if (data && data.from && !from && !to && data.variables.map((item) => item.key).join(",") === keys.join(",")) {
    whole.current = { dataset: data.dataset, start: dayOf(data.from), end: dayOf(data.to) };
  }
  const extent = extentOf(chosen, keys, whole.current?.dataset === chosen.dataset ? whole.current : null);
  const zoomed = Boolean(from || to);
  const chooseKeys = (next) => setParams({ chart_variable: next.join(","), from: null, to: null });
  const onPlot = (next) => setMeasured((now) => (samePlot(now, next) ? now : next));
  const api = `/api/v1/stations/${encodeURIComponent(station.station_code)}/series?${seriesSearch(query)}`;
  return html`<div class="sch">
    <div class="sch-tools">
      ${charts.length > 1
        ? html`<${Seg} small label=${C.series} value=${chosen.dataset}
            onChange=${(value) => setParams({ chart_dataset: value, chart_variable: null, from: null, to: null })}
            options=${charts.map((item) => ({
              value: item.dataset,
              label: chartName(item, charts, names),
            }))} />`
        : null}
      <${Seg} small label=${C.variable} value=${keys[0]}
        onChange=${(value) => chooseKeys(keys[1] && keys[1] !== value ? [value, keys[1]] : [value])}
        options=${chosen.variables.map((item) => ({ value: item.key, label: item.key }))} />
      <${SecondVariable} choice=${chosen} keys=${keys} onChange=${chooseKeys} />
      <span class="sch-spacer"></span>
      ${actions && chosen.time_unit === "day" ? actions({ dataset: chosen.dataset, keys }) : null}
    </div>
    <${HandoffPanel} station=${station} charts=${charts} chosen=${chosen} variable=${keys[0]}
      names=${names} from=${from} to=${to} />
    <div class="sch-range">
      ${data?.from
        ? html`<span class="faint">${t(C.range, { from: day(data.from), to: day(data.to) })}</span>`
        : null}
    </div>
    <div class="sch-frame" ref=${setBox}>
      ${chart.error && !chart.loading ? html`<${ProblemView} problem=${chart.error.problem} compact />` : null}
      ${data && width > 0
        ? html`<${ChartFigure} chart=${data} width=${width} extent=${extent} from=${from} to=${to}
            loading=${chart.loading} whole=${!zoomed} onPlot=${onPlot} />`
        : chart.error
          ? null
          : html`<div class="sch-wait"><${Spinner} /></div>`}
    </div>
    <p class="sch-api faint"><${Tech} value=${[[C.api, api]]}>${C.api}</${Tech}></p>
  </div>`;
}

/**
 * The kinds of data a station hands to Hydrolog (A-ADR-052): the daily values of each
 * series of days and the annual maxima of the annual chart, each with its variables.
 *
 * @param {import("../types.js").StationChartChoice[]} charts - The card's charts.
 * @returns {{key: string, chart: import("../types.js").StationChartChoice,
 *   annual: boolean}[]}
 */
export function handoffKinds(charts) {
  return charts
    .filter((chart) => chart.time_unit === "day" || chart.resolution === "annual")
    .map((chart) => ({
      key: `${chart.resolution}:${chart.dataset}`,
      chart,
      annual: chart.resolution === "annual",
    }));
}

/**
 * „Do Hydrologa” (A-ADR-052, A-ADR-054): what Hydrolog's „Statystyka przepływów” gets,
 * chosen here — the daily values of a series of days or the annual maxima of complete
 * hydrological years, and the variable — then „Kopiuj do Hydrologa” or „Plik przekazania”,
 * written by Nogat's kit (`nogat-handoff.js`, DEV-15.5): the file
 * `archiwista_handoff_<subject>.json` (DEV-19.21, the subject by the kit's `nameSlug`)
 * in 2-space JSON with a final newline; a copy goes to the clipboard, or where the browser
 * has no Clipboard API (a plain-HTTP address on the network) or refuses it, into a field
 * below with its text selected for Ctrl+C. It starts at the chart shown and its first
 * variable; the chart's range goes with its own kind only. What happened shows beside
 * them, with the years an annual hand-off leaves out and „Otwórz Hydrologa” when the
 * deployment's GUIs (`session.gui`) give Hydrolog's address.
 *
 * @param {{station: import("../types.js").StationItem,
 *   charts: import("../types.js").StationChartChoice[],
 *   chosen: import("../types.js").StationChartChoice, variable: string,
 *   names: Map<string, string>, from: string|null, to: string|null}} props - `names`: the
 *   datasets' names, which tell two series of days apart.
 */
function HandoffPanel({ station, charts, chosen, variable, names, from, to }) {
  const H = C.handoff;
  const id = useId();
  const field = useRef(null);
  const gui = useApp()?.session.gui;
  const kinds = handoffKinds(charts);
  const [picked, setPicked] = useState({ kind: null, variable: null });
  const [state, setState] = useState(HANDOFF_IDLE);
  if (!kinds.length) return null;
  const shown = `${chosen.resolution}:${chosen.dataset}`;
  const kind =
    kinds.find((item) => item.key === picked.kind) ??
    kinds.find((item) => item.key === shown) ??
    kinds[0];
  const keys = kind.chart.variables.map((item) => item.key);
  const key = [picked.variable, variable].find((item) => keys.includes(item)) ?? keys[0];
  const unit = kind.chart.variables.find((item) => item.key === key)?.unit;
  const ranged = kind.key === shown;
  const what = kind.annual ? H.what_annual : H.what_daily;
  const target = entries(gui).find(([name]) => name === HANDOFF_TARGET)?.[1];
  const choose = (patch) => {
    setPicked({ ...picked, ...patch });
    setState(HANDOFF_IDLE);
  };
  const act = async (way) => {
    setState({ ...HANDOFF_IDLE, busy: true });
    try {
      const doc = await getStationHandoff(station.station_code, {
        store: station.store,
        provider: station.provider,
        dataset: kind.chart.dataset,
        resolution: kind.annual ? "annual" : null,
        variable: key,
        from: ranged ? from : null,
        to: ranged ? to : null,
      });
      let note;
      let byHand = false;
      if (way === "copy") {
        byHand = (await copyHandoff(doc, field.current)) === "field";
        note = byHand ? HANDOFF.copyByHand : HANDOFF.copied;
      } else {
        note = HANDOFF.saved(downloadHandoff(doc));
      }
      const left = doc.provenance?.series?.left_out ?? [];
      if (left.length) note = `${note} · ${t(H.left_out, { years: left.join(", ") })}`;
      setState({ ...HANDOFF_IDLE, note, byHand });
    } catch (error) {
      if (!error.problem) throw error;
      setState({ ...HANDOFF_IDLE, problem: error.problem });
    }
  };
  const steps = {
    load: HANDOFF.loadFrom("archiwista"),
    paste: HANDOFF.paste,
    open_file: HANDOFF.openFile,
  };
  return html`<div class="sch-handoff" role="group" aria-label=${H.title}>
    <span class="sch-handoff-title">${H.title}</span>
    <label class="sch-second" for=${`${id}-kind`}>
      <span class="sch-second-label">${H.kind}</span>
      <select id=${`${id}-kind`} value=${kind.key}
        onChange=${(event) => choose({ kind: event.currentTarget.value })}>
        ${kinds.map((item) => {
          const daily = kinds.filter((other) => !other.annual).length > 1
            ? `${H.kind_daily} · ${names.get(item.chart.dataset) ?? item.chart.dataset}`
            : H.kind_daily;
          return html`<option value=${item.key} key=${item.key}>
            ${item.annual ? H.kind_annual : daily}</option>`;
        })}
      </select>
    </label>
    <label class="sch-second" for=${`${id}-variable`}>
      <span class="sch-second-label">${H.variable}</span>
      <select id=${`${id}-variable`} value=${key}
        onChange=${(event) => choose({ variable: event.currentTarget.value })}>
        ${kind.chart.variables.map(
          (item) => html`<option value=${item.key} key=${item.key}>
            ${`${item.key} (${unitText(item.unit)})`}</option>`,
        )}
      </select>
    </label>
    <button type="button" class="btn ghost sm" disabled=${state.busy}
      title=${t(H.copy_title, { what, variable: key, ...steps })} onClick=${() => act("copy")}>
      <${Icon} name="copy" size=${13} />${HANDOFF.copyTo(HANDOFF_TARGET)}</button>
    <button type="button" class="btn ghost sm" disabled=${state.busy}
      title=${t(H.file_title, { what, variable: key, ...steps })} onClick=${() => act("file")}>
      <${Icon} name="download" size=${13} />${HANDOFF.file}</button>
    <span class="faint sch-handoff-what">
      ${t(H.summary, { what, variable: key, unit: unitText(unit) })}
      ${ranged && (from || to) ? H.range_shown : ""}</span>
    ${state.note
      ? html`<span class="faint sch-handoff-note" role="status">${state.note}${target
          ? html` · <a href=${target} target=${`nogat-${HANDOFF_TARGET}`}>
              ${HANDOFF.open(HANDOFF_TARGET)}</a>`
          : null}</span>`
      : null}
    <textarea ref=${field} class="sch-handoff-field mono" hidden=${!state.byHand} readOnly
      rows="6" aria-label=${H.field}></textarea>
    ${state.problem ? html`<${ProblemView} problem=${state.problem} compact />` : null}
  </div>`;
}

/** A variable of a chart choice by its key. */
function variableOf(choice, key) {
  return choice.variables.find((item) => item.key === key);
}

/** „Druga zmienna”: none, or another variable of the chart (its unit's axis). */
function SecondVariable({ choice, keys, onChange }) {
  const id = useId();
  const others = choice.variables.filter((item) => item.key !== keys[0]);
  if (!others.length) return null;
  return html`<label class="sch-second" for=${id} title=${C.second_title}>
    <span class="sch-second-label">${C.second}</span>
    <select id=${id} value=${keys[1] ?? ""}
      onChange=${(event) => onChange(event.currentTarget.value ? [keys[0], event.currentTarget.value] : [keys[0]])}>
      <option value="">${C.second_none}</option>
      ${others.map((item) => {
        const text = `${item.key} (${unitText(item.unit)})`;
        return html`<option value=${item.key} key=${item.key}>${text}</option>`;
      })}
    </select>
  </label>`;
}

/**
 * A chart's chip: „Roczne (z charakterystyk półrocznych)” for the annual one,
 * else its time unit when no other series has it, else its dataset's name.
 */
function chartName(choice, all, names) {
  if (choice.resolution === "annual") return C.series_annual;
  const shared = all.filter((item) => item.time_unit === choice.time_unit).length > 1;
  if (shared) return names.get(choice.dataset) ?? choice.dataset;
  return C.series_units[choice.time_unit] ?? choice.dataset;
}

/** The query of the chart as the API's search string (repeatable `variable`). */
function seriesSearch(query) {
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(query)) {
    for (const item of Array.isArray(value) ? value : [value]) {
      if (item !== null && item !== undefined && item !== "") search.append(name, String(item));
    }
  }
  return search.toString();
}

/**
 * The days a zoom can reach: the whole series as the API gave it without a
 * range, else from the first to the last day with a value of the variables.
 *
 * @returns {{start: number, end: number}|null} Day numbers, both included.
 */
function extentOf(choice, keys, whole) {
  let start = whole?.start ?? Infinity;
  let end = whole?.end ?? -Infinity;
  for (const key of keys) {
    const variable = variableOf(choice, key);
    if (variable?.first) start = Math.min(start, dayOf(variable.first));
    if (variable?.last) end = Math.max(end, dayOf(variable.last));
  }
  return start < end ? { start, end } : null;
}

/**
 * The range of the address (`from`, `to`) in day numbers, an end it leaves out at the
 * extent's; `null` without one.
 *
 * @param {string|null} from
 * @param {string|null} to
 * @param {{start: number, end: number}|null} extent
 * @returns {{min: number, max: number}|null}
 */
export function rangeOf(from, to, extent) {
  if (!from && !to) return null;
  const min = from ? dayOf(from) : extent?.start;
  const max = to ? dayOf(to) : extent?.end;
  return Number.isFinite(min) && Number.isFinite(max) && max > min ? { min, max } : null;
}

/**
 * Write a range a person settled into the address, in whole days: each end the day whose
 * place it touches, held within the extent; the extent whole, or `null`, removes it.
 *
 * @param {{min: number, max: number}|null} range - Of the kit's `onRange`, in day numbers.
 * @param {{start: number, end: number}|null} extent
 */
export function writeRange(range, extent) {
  if (!range) {
    setParams({ from: null, to: null });
    return;
  }
  const first = Math.max(Math.round(range.min), extent?.start ?? -Infinity);
  const last = Math.max(first + 1, Math.min(Math.round(range.max), extent?.end ?? Infinity));
  if (extent && first <= extent.start && last >= extent.end) setParams({ from: null, to: null });
  else setParams({ from: isoOfDay(first), to: isoOfDay(last) });
}

/**
 * The plot's width to ask the API for, px: the kit's `plotWidth()` of the chart drawn at
 * this width with this many axes, else the width the kit's frame leaves it.
 *
 * @param {{width: number, twoAxes: boolean, plot: number}|null} measured
 * @param {number} width - Of the chart, px.
 * @param {boolean} twoAxes - A second unit has the right axis.
 * @returns {number}
 */
export function plotOf(measured, width, twoAxes) {
  if (measured && measured.width === width && measured.twoAxes === twoAxes) return measured.plot;
  return plotWidthOf(width, twoAxes);
}

/** Two measures of a plot (`plotOf`) alike. */
export function samePlot(a, b) {
  return Boolean(a && b) && a.width === b.width && a.twoAxes === b.twoAxes && a.plot === b.plot;
}

/**
 * The width the kit's frame leaves the plot of a chart `width` px wide: the value axis on the
 * left and a second unit's on the right, else the frame's rim.
 *
 * @param {number} width
 * @param {boolean} twoAxes
 * @returns {number}
 */
export function plotWidthOf(width, twoAxes) {
  const frame = width < SMALL ? FRAME.small : FRAME.wide;
  return Math.max(0, Math.floor(width) - AXIS_WIDTH - (twoAxes ? AXIS_WIDTH : frame.rim));
}

/**
 * The height of a chart `width` px wide whose plot is `PLOT_HEIGHT` high: the kit's frame
 * above it and under it, with the time axis's labels or without them.
 *
 * @param {number} width
 * @param {boolean} labelled
 * @returns {number}
 */
function chartHeight(width, labelled) {
  const frame = width < SMALL ? FRAME.small : FRAME.wide;
  return PLOT_HEIGHT + frame.top + (labelled ? frame.labelled : frame.bare);
}

/**
 * The chart of an answer: the plot with its time axis (`PlotFigure`), the note of a
 * simplified chart, the legend of what it shows and the line summing it.
 */
function ChartFigure({ chart, width, extent, from, to, loading, whole, onPlot }) {
  if (!chart.from) return html`<p class="faint">${C.empty}</p>`;
  const annual = chart.resolution === "annual";
  const lines = chart.variables.map((variable, index) => ({ variable, color: index }));
  const markers = chart.variables.flatMap((variable) => variable.markers);
  const gaps = chart.variables.some((variable) => variable.gaps.length);
  const keys = chart.variables.map((variable) => variable.key).join(", ");
  return html`<figure class=${`sch-figure${loading ? " busy" : ""}`}>
    <${PlotFigure} chart=${chart} lines=${lines} width=${width} extent=${extent}
      range=${rangeOf(from, to, extent)} onPlot=${onPlot}
      title=${t(C.plot_label, { variables: keys, from: day(chart.from), to: day(chart.to) })} />
    <figcaption class="sch-caption">
      <p class="sch-note">${chartNote(chart, whole)}</p>
      <p class="sch-legend faint">
        ${annual ? html`<span>${C.annual_legend}</span>` : null}
        ${chart.time_unit === "month" ? html`<span>${C.monthly_legend}</span>` : null}
        ${gaps ? html`<span>${annual ? C.annual_gap_note : C.gap_note}</span>` : null}
        <span>${C.unknown_note}</span>
        ${markers.some((marker) => marker.kind !== "accumulated") ? html`<span>${C.extremes_note}</span>` : null}
        ${markers.some((marker) => marker.kind === "accumulated") ? html`<span>${C.accumulated_note}</span>` : null}
      </p>
      <p class="sch-summary">${chartSummary(chart)}</p>
      <p class="sch-keys faint">${C.keys}</p>
    </figcaption>
    ${loading ? html`<span class="sch-loading"><${Spinner} quiet /></span>` : null}
  </figure>`;
}

/**
 * A plot of the kit (`KitChart`) of one or two variables of an answer (`plotSpec`) and,
 * under it, the line of what its readout cannot say. `.sch-plot` names the range shown
 * (`data-from`, `data-to`) and where the plot lies in the chart (`data-left`, `data-width`,
 * px), the comparison's panels too.
 *
 * @param {{chart: {time_unit: string, interval: number, resolution?: string, from: string,
 *   to: string}, lines: Array<{variable: import("../types.js").ChartVariable, color: number}>,
 *   width: number, extent: {start: number, end: number}|null,
 *   range: {min: number, max: number}|null, title: string, labelled?: boolean,
 *   legend?: boolean, onPlot?: (measured: {width: number, twoAxes: boolean, plot: number})
 *   => void}} props
 */
export function PlotFigure(props) {
  const { chart, lines, width, extent, range, title, onPlot } = props;
  const { labelled = true, legend = true } = props;
  const [readout, setReadout] = useState(null);
  // The plot's width as the kit drew it [CSS px], once drawn.
  const [drawnPlot, setDrawnPlot] = useState(null);
  const variables = lines.map((line) => line.variable);
  const built = useMemo(
    () =>
      plotSpec(chart, lines, {
        width,
        extent,
        labelled,
        legend,
        title,
        onRange: (next) => writeRange(next, extent),
        onReadout: (index, x) => setReadout(index === null ? null : x),
      }),
    [chart, width, extent?.start, extent?.end, labelled, legend, title, ...variables],
  );
  const shown = range ?? built.domain;
  const detail = readout === null ? null : built.info.get(readout);
  const drawn = (kit) => {
    const plot = kit.plotWidth();
    if (!(plot > 0)) return;
    setDrawnPlot(plot);
    onPlot?.({ width, twoAxes: Boolean(built.spec.y2), plot });
  };
  return html`<div class="sch-plot" data-from=${isoOfDay(Math.round(shown.min))}
      data-to=${isoOfDay(Math.round(shown.max))} data-left=${AXIS_WIDTH}
      data-width=${drawnPlot ?? built.plot}>
      <${KitChart} spec=${built.spec} range=${range} onDrawn=${drawn} />
    </div>
    ${detail?.rows.length
      ? html`<p class="sch-readout"><b>${detail.heading}</b>
          ${detail.rows.map((row) => html`<span class="sch-readout-row">${row}</span>`)}</p>`
      : null}`;
}

/**
 * The note of a chart: „wykres uproszczony: min./śr./maks. z N dni” with
 * what zooming gives, or the values it shows; of an annual chart, who found
 * its values and in what (A-ADR-051).
 *
 * @param {{time_unit: string, interval: number, resolution?: string, provider?: string}} chart
 * @param {boolean} whole - The whole series is shown (no range asked).
 * @returns {string}
 */
export function chartNote(chart, whole) {
  if (chart.resolution === "annual") return t(C.annual_note, { provider: providerName(chart.provider) });
  const unit = chart.time_unit === "month" ? "month" : "day";
  if (chart.interval <= 1) return C.values[unit];
  const interval = count(chart.interval, C.interval_units[unit]);
  const more = whole ? `${C.simplified_whole}; ${C.simplified_more[unit]}` : C.simplified_more[unit];
  return `${t(C.simplified, { interval })} (${more})`;
}

/**
 * The line summing a chart: its range, and each variable's points with a
 * value and its gaps; of an annual chart its years.
 *
 * @param {import("../types.js").StationChart} chart
 * @returns {string}
 */
export function chartSummary(chart) {
  const annual = chart.resolution === "annual";
  const forms = annual ? L.units.year : (L.units[chart.time_unit] ?? L.units.day);
  const parts = [t(C.summary_range, { from: day(chart.from), to: day(chart.to), units: count(chart.units, forms) })];
  for (const variable of chart.variables) parts.push(variableSummary(variable, forms, annual));
  return parts.join(" · ");
}

/**
 * A variable's part of the summary: its points with a value, its gaps.
 *
 * @param {import("../types.js").ChartVariable} variable
 * @param {string[]} forms - The forms of the chart's unit (`dni`, `lat`).
 * @param {boolean} [annual] - Its points are years with a maximum and a minimum.
 * @returns {string}
 */
export function variableSummary(variable, forms, annual = false) {
  const valued = variable.points.filter((point) =>
    annual ? point.max !== null || point.min !== null : point.mean !== null,
  ).length;
  const points = count(variable.points.length, annual ? C.years_of : C.points);
  const units = variable.gaps.reduce((sum, gap) => sum + gap.units, 0);
  const gaps = variable.gaps.length
    ? t(C.summary_gaps, { gaps: count(variable.gaps.length, C.gaps), units: count(units, forms) })
    : C.summary_no_gaps;
  return `${t(C.summary_variable, { key: variable.key, valued, points })}, ${gaps}`;
}

/** The axes of the lines: the first variable's unit on the left, another on the right. */
function axesOf(lines) {
  const axes = [];
  for (const line of lines) {
    const axis = axes.find((item) => item.unit === line.variable.unit);
    if (axis) axis.lines.push(line);
    else axes.push({ unit: line.variable.unit, lines: [line] });
  }
  return axes;
}

/** The two extremes of an annual chart: each year's maximum and minimum. */
const ANNUAL_EXTREMES = ["max", "min"];

/**
 * The kit's spec of a plot of one or two variables of an answer (`nogat-chart.js`): a `date`
 * x of day numbers over the extent, each point at the middle of the days it covers. Per
 * variable its line of values or means, broken at each point without a value and at each gap
 * (`lineOf`); the band of the least and greatest values of a simplified chart or of a month's
 * published minimum and maximum; a dot for a value alone; the provider's extremes (dots, a
 * minimum hollow) and accumulated sums (diamonds); of an annual chart each year's maximum and
 * minimum (dashed) as dots on their lines, hollow for an incomplete year. The gaps are grey
 * `span` marks (`<key>:<from>:<to>`), the first unit's axis is on the left and another on the
 * right. The readout steps over the lines and bands, its heading the point's days, and
 * `info` holds per x what it cannot say (`PlotFigure`'s line under the plot).
 *
 * @param {{time_unit: string, interval: number, resolution?: string, from: string,
 *   to: string}} chart - The answer (`StationChart`, `StationComparison`).
 * @param {Array<{variable: import("../types.js").ChartVariable, color: number}>} lines
 * @param {{width: number, extent: {start: number, end: number}|null, labelled?: boolean,
 *   legend?: boolean, title: string, onRange: Function, onReadout: Function}} options -
 *   `width` of the chart, px; `labelled`: the time axis's labels under the plot;
 *   `legend`: the variables' colours under it.
 * @returns {{spec: object, plot: number, domain: {min: number, max: number},
 *   info: Map<number, {heading: string, rows: string[]}>}}
 */
export function plotSpec(chart, lines, options) {
  const { width, extent, labelled = true, legend = true } = options;
  const annual = chart.resolution === "annual";
  const last = dayOf(chart.to);
  const domain = {
    min: Math.min(dayOf(chart.from), extent?.start ?? Infinity),
    max: Math.max(last, extent?.end ?? -Infinity),
  };
  const axes = axesOf(lines);
  const plot = plotWidthOf(width, axes.length > 1);
  // A hydrological year spans twelve months from 1 XI.
  const timeUnit = annual ? "month" : chart.time_unit;
  const interval = annual ? 12 : chart.interval;
  // A month's minimum and maximum are a band even when each point is a month.
  const banded = !annual && (interval > 1 || timeUnit === "month");
  const days = pointDays(lines[0]?.variable.points ?? [], timeUnit, interval, last);
  const info = new Map();
  days.forEach((span, index) => {
    const heading = annual
      ? t(C.tip_year, { year: lines[0].variable.points[index].year })
      : spanText(span, timeUnit === "month" && interval === 1);
    const rows = lines.flatMap(({ variable }) => pointRows(variable, index, span, annual));
    info.set(span.x, { heading, rows });
  });
  const series = [];
  const marks = [];
  axes.forEach((axis, side) => {
    for (const { variable, color } of axis.lines) {
      const key = variable.key;
      const common = {
        cls: SERIES[color % SERIES.length],
        unit: unitText(variable.unit),
        axis: side === 0 ? "y" : "y2",
      };
      const gaps = variable.gaps.map((gap) => ({
        ...gap,
        start: dayOf(gap.from) - 0.5,
        end: dayOf(gap.to) + 0.5,
      }));
      for (const { from, to, start, end } of gaps) {
        marks.push({ kind: "span", id: `${key}:${from}:${to}`, from: start, to: end });
      }
      const broken = (value, low, high) => {
        const drawn = lineOf(variable.points, days, gaps, value, low, high);
        for (const at of drawn.breaks) noteGap(info, at, key);
        return drawn;
      };
      // Dots the readout steps over through the line they lie on, or not at all.
      const dots = (id, data) =>
        series.push({ ...common, id, kind: "points", data, readout: false });
      if (annual) {
        for (const kind of ANNUAL_EXTREMES) {
          const { line } = broken((point) => point[kind]?.value ?? null);
          const cls = kind === "min" ? `${common.cls} sch-min` : common.cls;
          const label = `${key} ${C.marker[kind]}`;
          series.push({ ...common, id: `${key}:${kind}`, kind: "line", data: line, cls, label });
          const years = variable.points.flatMap((point, index) => {
            const extreme = point[kind];
            if (!extreme) return [];
            const shape = extreme.partial ? "hollow" : "dot";
            return [{ x: days[index].x, y: extreme.value, shape }];
          });
          dots(`${key}:${kind}:years`, years);
        }
        continue;
      }
      const { line, band } = broken(
        (point) => point.mean,
        (point) => point.min ?? point.mean,
        (point) => point.max ?? point.mean,
      );
      const label = banded ? t(C.readout_mean, { key }) : key;
      series.push({ ...common, id: key, kind: "line", data: line, label });
      if (banded) {
        const range = t(C.readout_band, { key });
        series.push({ ...common, id: `${key}:band`, kind: "band", data: band, label: range });
      }
      const lone = loneOf(line);
      if (lone.length) dots(`${key}:lone`, lone);
      if (variable.markers.length) {
        const data = variable.markers.map((marker) => ({
          x: dayOf(marker.t),
          y: marker.value,
          shape: MARKER_SHAPES[marker.kind],
        }));
        dots(`${key}:markers`, data);
      }
    }
  });
  const axisSpec = (axis) => ({
    label: `${axis.lines.map(({ variable }) => variable.key).join(", ")} [${unitText(axis.unit)}]`,
    unit: unitText(axis.unit),
    zero: false,
    width: AXIS_WIDTH,
  });
  const spec = {
    x: {
      scale: "date",
      min: domain.min,
      max: domain.max,
      tickLabels: labelled,
      ...(annual ? { tickList: yearTicks(domain.min, domain.max, plot) } : {}),
    },
    y: axes.length ? axisSpec(axes[0]) : {},
    ...(axes.length > 1 ? { y2: { ...axisSpec(axes[1]), side: "right" } } : {}),
    series,
    marks,
    legend: legend ? legendOf(lines, annual, banded) : false,
    readout: {
      x: (x) => info.get(x)?.heading ?? day(isoOfDay(Math.round(x))),
      value: (value) => NUMBER.format(value),
    },
    size: { width, height: chartHeight(width, labelled) },
    dateFormat: DATE_FORMAT,
    title: options.title,
    onRange: options.onRange,
    onReadout: options.onReadout,
  };
  return { spec, plot, domain, info };
}

/** A provider's value shown on its own: an extreme a dot (a minimum hollow), a sum a diamond. */
const MARKER_SHAPES = { max: "dot", min: "hollow", accumulated: "diamond" };

/**
 * The days of a point for a person: one day, a month (`monthly`), or the first and the last
 * day of an interval.
 *
 * @param {{start: number, end: number}} span - Of `pointDays`.
 * @param {boolean} monthly - A point is a month.
 * @returns {string}
 */
function spanText(span, monthly) {
  const first = day(isoOfDay(span.start));
  if (monthly) return first.slice(0, 7);
  return span.end > span.start ? `${first}–${day(isoOfDay(span.end))}` : first;
}

/**
 * What the readout cannot say of a variable at a point: that it has no value there, in a gap
 * of its label or not; the provider's extremes and sums of its days with their dates; of an
 * annual chart the year's maximum and minimum with their days, half-years and occurrences.
 *
 * @param {import("../types.js").ChartVariable} variable
 * @param {number} index - Of the point.
 * @param {{start: number, end: number}} span - Its days.
 * @param {boolean} annual
 * @returns {string[]}
 */
function pointRows(variable, index, span, annual) {
  const point = variable.points[index];
  const unit = unitText(variable.unit);
  const key = variable.key;
  const missing = () => t(inGap(variable, span) ? C.tip_gap : C.tip_unknown, { key });
  if (annual) {
    const found = ANNUAL_EXTREMES.filter((kind) => point?.[kind]);
    if (!found.length) return [missing()];
    return found.map((kind) => annualText(key, kind, point[kind], unit));
  }
  const rows = !point || point.mean === null ? [missing()] : [];
  for (const marker of variable.markers) {
    const at = dayOf(marker.t);
    if (at >= span.start && at <= span.end) rows.push(markerText(marker, key, unit));
  }
  return rows;
}

/** Whether a gap of a variable covers any of a point's days. */
function inGap(variable, span) {
  return variable.gaps.some((gap) => dayOf(gap.from) <= span.end && dayOf(gap.to) >= span.start);
}

/**
 * An extreme the provider published or an accumulated sum, for a person: „Q maks. roku:
 * 223 m³/s · 2024.03.02 (wartość opublikowana przez dostawcę)”.
 *
 * @param {import("../types.js").ChartMarker} marker
 * @param {string} key - The variable's.
 * @param {string} unit - As people write it.
 * @returns {string}
 */
function markerText(marker, key, unit) {
  const value = NUMBER.format(marker.value);
  if (marker.kind === "accumulated") {
    return `${key} ${t(C.accumulated, { value, unit, day: day(marker.t) })}`;
  }
  const last = marker.end && marker.end !== marker.t ? marker.end : null;
  const when = last ? `${day(marker.t)}–${day(last)}` : day(marker.t);
  const text = t(C.extreme, {
    kind: C.marker[marker.kind] ?? marker.kind,
    period: C.periods[marker.period ?? "annual"] ?? marker.period,
    value,
    unit,
    when,
  });
  return `${key} ${text}`;
}

/**
 * Note in the readout's line the point without a value put into a gap (`lineOf`): the gap's
 * days and the variable's gap.
 *
 * @param {Map<number, {heading: string, rows: string[]}>} info
 * @param {{x: number, gap: {from: string, to: string}}} at
 * @param {string} key
 */
function noteGap(info, at, key) {
  const row = t(C.tip_gap, { key });
  const known = info.get(at.x);
  if (known) known.rows.push(row);
  else {
    const { from, to } = at.gap;
    info.set(at.x, { heading: from === to ? day(from) : `${day(from)}–${day(to)}`, rows: [row] });
  }
}

/**
 * A variable's line (`[x, value]`, `null` without a value) and band (`[x, low, high]`): a gap
 * between the middles of two points with a value gets a point without one, so the line breaks
 * there as at a point without a value and never crosses it.
 *
 * @param {object[]} points - The variable's.
 * @param {Array<{x: number}>} days - Of `pointDays`.
 * @param {Array<{start: number, end: number}>} gaps - Their places on x, in order.
 * @param {(point: object) => number|null} value - Of a point on the line.
 * @param {(point: object) => number|null} [low] - Of the band, where the line has a value.
 * @param {(point: object) => number|null} [high]
 * @returns {{line: Array, band: Array, breaks: Array<{x: number, gap: object}>}}
 */
export function lineOf(points, days, gaps, value, low = value, high = value) {
  const line = [];
  const band = [];
  const breaks = [];
  let previous = null;
  points.forEach((point, index) => {
    const y = value(point);
    const { x } = days[index];
    if (y !== null && previous !== null) {
      const gap = gaps.find((item) => item.start < x && item.end > previous);
      if (gap) {
        const at = (Math.max(previous, gap.start) + Math.min(x, gap.end)) / 2;
        line.push([at, null]);
        band.push([at, null, null]);
        breaks.push({ x: at, gap });
      }
    }
    line.push([x, y]);
    band.push([x, y === null ? null : low(point), y === null ? null : high(point)]);
    previous = y === null ? null : x;
  });
  return { line, band, breaks };
}

/** The values of a line alone between two points without one: a line of one point is a dot. */
function loneOf(line) {
  return line.flatMap(([x, y], at) => {
    if (y === null) return [];
    const before = line[at - 1]?.[1] ?? null;
    const after = line[at + 1]?.[1] ?? null;
    return before === null && after === null ? [{ x, y }] : [];
  });
}

/**
 * The legend under a plot (the kit's items): each variable's colour with its unit, the band of
 * a simplified or monthly chart, an annual chart's maximum and minimum (dashed), and the gaps.
 */
function legendOf(lines, annual, banded) {
  const items = [];
  for (const { variable, color } of lines) {
    const cls = SERIES[color % SERIES.length];
    const unit = unitText(variable.unit);
    const key = variable.key;
    if (annual) {
      items.push({ label: `${key} ${C.marker.max} [${unit}]`, kind: "line", cls });
      const dashed = `${cls} sch-min`;
      items.push({ label: `${key} ${C.marker.min} [${unit}]`, kind: "stroke", cls: dashed });
    } else {
      items.push({ label: `${key} [${unit}]`, kind: "line", cls });
      if (banded) items.push({ label: t(C.readout_band, { key }), kind: "band", cls });
    }
  }
  if (lines.some(({ variable }) => variable.gaps.length)) {
    items.push({ label: C.legend_gap, kind: "span" });
  }
  return items;
}

/**
 * A year's maximum or minimum for a person: „Q maks.: 223 m³/s · 2024.03.02
 * (półrocze zimowe)”, its occurrences when more than one, and „niepełny rok:
 * brak półrocza letniego” when the other half has no value.
 *
 * @param {string} key
 * @param {"max"|"min"} kind
 * @param {import("../types.js").AnnualExtreme} extreme
 * @param {string} unit - As people write it.
 * @returns {string}
 */
export function annualText(key, kind, extreme, unit) {
  const number = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 3 });
  const { start, end } = extreme;
  let when = C.undated;
  if (start) when = !end || end === start ? day(start) : `${day(start)}–${day(end)}`;
  const half = extreme.halves.length > 1 ? C.halves_both : C.halves[extreme.halves[0]];
  const value = number.format(extreme.value);
  const parts = [t(C.tip_annual, { key, kind: C.marker[kind], value, unit, when, half })];
  const times = extreme.occurrences;
  if (times !== null && times > 1) parts.push(count(times, C.occurrences));
  if (extreme.partial) parts.push(C.partial[extreme.partial]);
  return parts.join(" · ");
}

/**
 * The days each point covers, both ends included, and its x, their middle: from its first day
 * (`t`) its unit or interval, the last one up to the range's last day.
 *
 * @param {Array<{t: string}>} points
 * @param {string} timeUnit - `day` or `month` (an annual chart: 12 months from 1 XI).
 * @param {number} interval - Units of a point.
 * @param {number} last - The range's last day number.
 * @returns {Array<{start: number, end: number, x: number}>}
 */
export function pointDays(points, timeUnit, interval, last) {
  return points.map((point) => {
    const start = dayOf(point.t);
    const date = new Date(start * DAY);
    const next =
      timeUnit === "month"
        ? Math.round(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + interval, 1) / DAY)
        : start + interval;
    const end = Math.max(start, Math.min(next - 1, last));
    return { start, end, x: (start + end) / 2 };
  });
}

/** Steps of the axis of an annual chart, in years. */
const YEAR_STEPS = [1, 2, 5, 10, 20, 50, 100];

/**
 * The ticks of an annual chart's time axis (the kit's `tickList`): hydrological years at the
 * middle of each, where its dots lie, labelled with their numbers, as many as fit `width`.
 *
 * @param {number} start - The range's first day number.
 * @param {number} end - Its last day number.
 * @param {number} width - Of the plot, px.
 * @returns {Array<{value: number, label: string}>}
 */
export function yearTicks(start, end, width) {
  // A day from 1 XI belongs to the next hydrological year.
  const yearOf = (number) => {
    const date = new Date(number * DAY);
    return date.getUTCFullYear() + (date.getUTCMonth() >= 10 ? 1 : 0);
  };
  const first = yearOf(start);
  const last = yearOf(end);
  const years = last - first + 1;
  const step = YEAR_STEPS.find((size) => years / size <= width / YEAR_PX) ?? YEAR_STEPS.at(-1);
  const middle = (year) => (Date.UTC(year - 1, 10, 1) / DAY + Date.UTC(year, 9, 31) / DAY) / 2;
  const ticks = [];
  for (let year = Math.ceil(first / step) * step; year <= last; year += step) {
    ticks.push({ value: middle(year), label: String(year) });
  }
  return ticks.length ? ticks : [{ value: middle(first), label: String(first) }];
}
