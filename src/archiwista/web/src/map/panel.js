/**
 * The „Wybór” panel of the map view (docs/SPEC.md 6.1, 6.3): the area
 * (including those of projects visible to the session) and its tools, the
 * product from the index with the filters, the local state of the area
 * and what the source has for it (map/source.js). Each piece of
 * information has this one place; the map shows the same choice. A station
 * product has the dataset and type chips in place of the files' filters.
 */

import { listProjects, setProjectArea } from "../api.js";
import { inDemo } from "../demo.js";
import { count } from "../format.js";
import { useAction, useResource } from "../hooks.js";
import { providerName, T, t } from "../labels/index.js";
import { demo as D } from "../labels/demo.js";
import { map as L } from "../labels/map.js";
import { projects as P } from "../labels/projects.js";
import {
  html,
  Icon,
  ProblemView,
  Spinner,
  Tech,
  useEffect,
  useId,
  useRef,
  useState,
} from "../ui.js";
import { segmentVariantNames } from "../variant.js";
import { LocalState } from "./coverage.js";
import { bboxText } from "./geo.js";
import { productTitle } from "./products.js";
import { SHOW_ALL } from "./shown.js";
import { scaleLabel, SHEET_GRIDS } from "./sheets.js";
import { BOUNDARY_PARAM, isMapProduct, METEO_KINDS } from "./stations.js";
import { ProjectAreaSelect, projectsOfArea } from "../views/project-areas.js";
import { SourceStep } from "./source.js";

const KM2 = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 2 });
const PRODUCT_SEARCH_FROM = 8;

/**
 * Filters of the map: the `/slots` parameters of the same name.
 *
 * @typedef {object} MapFilters
 * @property {string} [store]
 * @property {string} [product]
 * @property {string} [country]
 * @property {string} [years]
 * @property {string} [unit]
 * @property {string} [versions]
 * @property {string} [status]
 * @property {string} [q]
 */

/**
 * The area's size and countries in one line, e.g. `120,4 km² · PL`.
 *
 * @param {import("../types.js").Area} area
 * @returns {string}
 */
export function areaSummary(area) {
  const size = area.area_km2 === null ? L.area.no_km2 : t(L.area.km2, { value: KM2.format(area.area_km2) });
  return [size, area.countries.join(", ")].filter(Boolean).join(" · ");
}

/**
 * The name of an area for people.
 *
 * @param {import("../types.js").Area} area
 * @returns {string}
 */
export function areaName(area) {
  return area.name || L.area.source[area.source] || area.id;
}

/**
 * The panel's content.
 *
 * @param {object} props - See `AreaStep`, `ProductStep`, `LocalState` and
 *   `SourceStep`.
 */
export function SelectionPanel(props) {
  if (inDemo()) {
    return html`<div class="map-steps">
      <${AreaStep} ...${props} />
      <${ProductStep} ...${props} />
    </div>`;
  }
  return html`<div class="map-steps">
    <${AreaStep} ...${props} />
    <${ProductStep} ...${props} />
    <${LocalState} area=${props.area} filters=${props.filters} products=${props.products?.items ?? []}
      stores=${props.stores} names=${props.names} indexKey=${props.indexKey} layer=${props.mapLayer}
      onRefreshed=${props.onRefreshed} />
    <${SourceStep} area=${props.area} areaLabel=${props.area ? areaName(props.area) : null}
      projectAreas=${props.projectAreas} filters=${props.filters} stores=${props.stores} />
  </div>`;
}

function Step({ number, done, title, aside, children }) {
  const id = useId();
  return html`<section class=${`step ${done ? "done" : "current"}`} aria-labelledby=${id}>
    <div class="step-head">
      <span class="step-num" aria-hidden="true">
        ${done ? html`<${Icon} name="check" size=${12} stroke=${3} />` : number}
      </span>
      <h2 class="step-title" id=${id}>${title}</h2>
      ${aside}
    </div>
    ${children}
  </section>`;
}

/**
 * Step 1: the area and its tools.
 *
 * @param {object} props
 * @param {import("../types.js").Area|null} props.area
 * @param {boolean} props.areaBusy - An area is being saved.
 * @param {import("../types.js").Problem|null} props.areaProblem
 * @param {string|null} props.areaNote - A sheet not found and the like.
 * @param {"rect"|"poly"|null} props.tool
 * @param {(tool: "rect"|"poly"|null) => void} props.onTool
 * @param {() => void} props.onView
 * @param {(file: File, layer?: string) => void} props.onFile
 * @param {{file: File, layers: string[]}|null} props.fileLayers
 * @param {(sheet: string) => void} props.onSheetCode
 * @param {{on: boolean, system: string, scale: string}} props.grid
 * @param {(patch: object) => void} props.onGrid
 * @param {() => void} props.onClear
 * @param {import("preact").RefObject<HTMLElement>} props.areaRef - The step, to
 *   focus on „Zmień”.
 * @param {{items: import("../views/project-areas.js").UsableProjectArea[]}} props.projectAreas
 * @param {(areaId: string|null) => void} props.onProjectArea
 */
function AreaStep({
  area,
  areaBusy,
  areaProblem,
  areaNote,
  tool,
  onTool,
  onView,
  onFile,
  fileLayers,
  onSheetCode,
  grid,
  onGrid,
  onClear,
  areaRef,
  projectAreas,
  onProjectArea,
}) {
  const file = useRef(null);
  const ids = useId();
  const [sheet, setSheet] = useState("");
  const [layer, setLayer] = useState("");
  useEffect(() => setLayer(fileLayers?.layers[0] ?? ""), [fileLayers]);
  const toggle = (name) => onTool(tool === name ? null : name);
  const submitSheet = (event) => {
    event.preventDefault();
    if (sheet.trim()) onSheetCode(sheet.trim());
  };
  const aside = area
    ? html`<button type="button" class="btn ghost sm step-aside" onClick=${onClear}>${L.area.clear}</button>`
    : null;
  return html`<div ref=${areaRef} tabindex="-1" class="step-anchor">
    <${Step} number="1" done=${Boolean(area)} title=${L.steps.area} aside=${aside}>
      ${projectAreas.items.length
        ? html`<${ProjectAreaSelect} projects=${projectAreas.items} areaId=${area?.id ?? null}
            onChange=${onProjectArea} />`
        : null}
      ${projectAreas.error
        ? html`<${ProblemView} problem=${projectAreas.error.problem} compact />`
        : null}
      ${inDemo() ? null : html`<div class="tool-row">
        <button type="button" class=${`btn ${tool === "rect" ? "active" : ""}`} aria-pressed=${tool === "rect" ? "true" : "false"}
          onClick=${() => toggle("rect")}><${Icon} name="rect" />${L.area.rect}</button>
        <button type="button" class=${`btn ${tool === "poly" ? "active" : ""}`} aria-pressed=${tool === "poly" ? "true" : "false"}
          onClick=${() => toggle("poly")}><${Icon} name="poly" />${L.area.poly}</button>
        <button type="button" class="btn" title=${L.area.view_title} onClick=${onView}>
          <${Icon} name="map" />${L.area.view}</button>
        <button type="button" class="btn" title=${L.area.file_title} onClick=${() => file.current.click()}>
          <${Icon} name="file" />${L.area.file}</button>
      </div>`}
      <input ref=${file} type="file" class="visually-hidden" tabindex="-1" aria-label=${L.area.file_label}
        accept=".geojson,.json,.gpkg,.zip,application/geo+json,application/json,application/zip"
        onChange=${(event) => {
          const chosen = event.currentTarget.files?.[0];
          event.currentTarget.value = "";
          if (chosen) onFile(chosen);
        }} />
      ${fileLayers
        ? html`<div class="layer-choice">
            <label class="field">
              <span>${L.area.layers}</span>
              <select value=${layer} onChange=${(event) => setLayer(event.currentTarget.value)}>
                ${fileLayers.layers.map((name) => html`<option value=${name}>${name}</option>`)}
              </select>
            </label>
            <button type="button" class="btn sm primary" disabled=${!layer}
              onClick=${() => onFile(fileLayers.file, layer)}>${L.area.layer_submit}</button>
          </div>`
        : null}
      ${inDemo() ? null : html`<form class="sheet-form" onSubmit=${submitSheet}>
        <label class="field">
          <span>${L.area.sheet_label}</span>
          <span class="sheet-input">
            <input class="mono" value=${sheet} placeholder=${L.area.sheet_placeholder} spellcheck="false"
              autocomplete="off" onInput=${(event) => setSheet(event.currentTarget.value)} />
            <button type="submit" class="btn" disabled=${!sheet.trim()}>${L.area.sheet_submit}</button>
          </span>
        </label>
      </form>
      <div class="grid-row" role="group" aria-label=${L.area.grid}>
        <button type="button" class=${`btn sm ${grid.on ? "active" : ""}`} aria-pressed=${grid.on ? "true" : "false"}
          title=${L.area.grid_title} onClick=${() => onGrid({ on: !grid.on })}>
          <${Icon} name="grid" size=${14} />${L.area.grid}</button>
        <label class="visually-hidden" for=${`${ids}-system`}>${L.area.grid_system}</label>
        <select id=${`${ids}-system`} class="select-sm" value=${grid.system}
          onChange=${(event) => {
            const system = event.currentTarget.value;
            const scales = SHEET_GRIDS[system];
            onGrid({ system, scale: scales.includes(grid.scale) ? grid.scale : scales[scales.length - 1] });
          }}>
          ${Object.keys(SHEET_GRIDS).map(
            (system) => html`<option value=${system}>${L.area.systems[system] ?? system}</option>`,
          )}
        </select>
        <label class="visually-hidden" for=${`${ids}-scale`}>${L.area.grid_scale}</label>
        <select id=${`${ids}-scale`} class="select-sm" value=${grid.scale}
          onChange=${(event) => onGrid({ scale: event.currentTarget.value })}>
          ${SHEET_GRIDS[grid.system].map((scale) => html`<option value=${scale}>${scaleLabel(scale)}</option>`)}
        </select>
      </div>`}
      ${areaBusy ? html`<p class="hint"><${Spinner} label=${L.area.saving} /></p>` : null}
      ${areaProblem ? html`<${ProblemView} problem=${areaProblem} compact />` : null}
      ${areaNote ? html`<p class="hint warn" role="status">${areaNote}</p>` : null}
      ${area
        ? html`<${AreaCard} area=${area} projectAreas=${projectAreas} />`
        : html`<p class="hint">${inDemo() ? D.area_hint : L.area.hint}</p>`}
    <//>
  </div>`;
}

function AreaCard({ area, projectAreas }) {
  const names = projectsOfArea(area.id, projectAreas.items).map((item) => item.name);
  return html`<div class="area-card">
    <div class="big">${areaName(area)}</div>
    ${names.length
      ? html`<div class="muted">${t(P.area_choice.of, { name: names.join(", ") })}</div>`
      : null}
    <div class="muted tabular">${areaSummary(area)}</div>
    <div class="area-tech">
      <${Tech} value=${[
        [L.area.id, area.id],
        [L.area.bbox, bboxText(area.bbox)],
        [L.area.crs, area.area_crs ?? T.common.empty],
        [L.area.source_label, area.source],
      ]}>
        <span class="faint">${L.area.source[area.source] ?? area.source}</span>
      <//>
    </div>
    ${inDemo() ? null : html`<${AreaToProject} key=${area.id} area=${area} onChanged=${projectAreas.reload} />`}
  </div>`;
}

/**
 * „Ustaw jako obszar projektu…”: the area written into a project the session
 * may change (`PUT /projects/{project}/area`, A-ADR-049 decision 4).
 */
function AreaToProject({ area, onChanged }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState("");
  const [done, setDone] = useState(null);
  const action = useAction();
  const list = useResource(
    (signal) => (open ? listProjects({}, { signal }) : Promise.resolve(null)),
    [open],
  );
  const writable = (list.data?.items ?? []).filter(
    (item) => item.project_write && item.state === "ok",
  );
  const project = chosen || writable[0]?.project || "";
  const submit = async (event) => {
    event.preventDefault();
    if (!project) return;
    const answer = await action.run(() => setProjectArea(project, area.id));
    if (answer) {
      const name = writable.find((item) => item.project === project)?.name ?? project;
      setOpen(false);
      onChanged();
      setDone(t(L.area.to_project_done, { project: name }));
    }
  };
  if (!open) {
    return html`<div class="area-project">
      <button type="button" class="btn ghost sm" title=${L.area.to_project_title}
        onClick=${() => {
          setDone(null);
          setOpen(true);
        }}>
        <${Icon} name="folder" size=${13} />${L.area.to_project}</button>
      ${done ? html`<p class="hint" role="status">${done}</p>` : null}
    </div>`;
  }
  return html`<form class="area-project" aria-label=${L.area.to_project_form} onSubmit=${submit}>
    ${list.data === undefined && !list.error ? html`<${Spinner} />` : null}
    ${list.error ? html`<${ProblemView} problem=${list.error.problem} compact />` : null}
    ${list.data && !writable.length ? html`<p class="hint">${L.area.to_project_none}</p>` : null}
    ${writable.length
      ? html`<label class="field" for=${`${id}-project`}>
          <span>${L.area.to_project_choice}</span>
          <select id=${`${id}-project`} value=${project}
            onChange=${(event) => setChosen(event.currentTarget.value)}>
            ${writable.map(
              (item) => html`<option key=${item.project} value=${item.project}>
                ${item.name}</option>`,
            )}
          </select>
        </label>`
      : null}
    ${action.problem ? html`<${ProblemView} problem=${action.problem} compact />` : null}
    <div class="tool-row">
      <button type="submit" class="btn sm primary" disabled=${!project || action.busy}>
        ${L.area.to_project_submit}</button>
      <button type="button" class="btn sm ghost" onClick=${() => setOpen(false)}>
        ${L.area.to_project_cancel}</button>
    </div>
  </form>`;
}

/**
 * Step 2: the product from the index and the filters.
 *
 * @param {object} props
 * @param {import("../types.js").ProductList|undefined} props.products
 * @param {import("../api.js").ApiError|undefined} props.productsError
 * @param {MapFilters} props.filters
 * @param {string|null} props.shown - What the map shows: a product, `SHOW_ALL` or nothing.
 * @param {(choice: import("./shown.js").Shown) => void} props.onShow - A product or
 *   everything switched on, or off (`{}`).
 * @param {(patch: Object<string, string|null>) => void} props.onFilters
 * @param {import("preact").RefObject<HTMLElement>} props.productRef - The step, to focus
 *   on „Wybierz dane”.
 * @param {import("../types.js").StoreSettings[]} props.stores
 * @param {StationPanel|null} [props.station] - A station product: its
 *   choices in place of the variants and the filters of files.
 */
function ProductStep({ products, productsError, filters, shown, onShow, onFilters, productRef, stores, station = null }) {
  const [search, setSearch] = useState("");
  const [listOpen, setListOpen] = useState(null);
  const items = products?.items ?? [];
  const known = items.filter((item) => item.product);
  const unknown = items.filter((item) => !item.product);
  // The map's products: a station product only as a station kind (stations.js `isMapProduct`).
  const mapped = known.filter(isMapProduct);
  const chosen = mapped.find((item) => item.product === filters.product);
  // Unless a person opened or closed it, the list is open while no product is chosen.
  const open = (listOpen ?? !filters.product) || !chosen;
  const needle = search.trim().toLowerCase();
  const listed = needle
    ? mapped.filter((item) =>
        [item.product, productTitle(item), ...item.segments.map((s) => s.segment.label)].some((text) =>
          text.toLowerCase().includes(needle),
        ),
      )
    : mapped;
  // A switch: what is on goes off, and the map is empty again.
  const pick = (choice, on) => {
    setListOpen(on || !choice.product);
    onShow(on ? {} : choice);
  };
  const slots = known.reduce((sum, item) => sum + item.slots, 0);
  const toggle = (choice, on, name, meta) => html`<button type="button" key=${choice.product ?? SHOW_ALL}
    class=${`product-item ${on ? "on" : ""}`} aria-pressed=${on ? "true" : "false"} onClick=${() => pick(choice, on)}>
    <span class="product-name">${name}</span>
    <span class="product-meta">${meta}</span>
  </button>`;
  const item = (product) => {
    const meta = [
      product.countries.map((code) => L.countries[code] ?? code).join(", ") || T.common.empty,
      count(product.slots, L.units.slots),
      count(product.versions, T.common.units.versions),
    ].join(" · ");
    return toggle({ product: product.product }, product.product === shown, productTitle(product), meta);
  };
  const aside = open
    ? null
    : html`<button type="button" class="btn ghost sm step-aside" aria-expanded="false"
        onClick=${() => setListOpen(true)}>${L.product.change}</button>`;
  return html`<div ref=${productRef} tabindex="-1" class="step-anchor">
  <${Step} number="2" done=${Boolean(shown)} title=${L.steps.product} aside=${aside}>
    ${productsError ? html`<${ProblemView} problem=${productsError.problem} compact />` : null}
    ${!products && !productsError ? html`<${Spinner} />` : null}
    ${products && !items.length ? html`<p class="hint">${L.product.empty}</p>` : null}
    ${open && known.length > PRODUCT_SEARCH_FROM
      ? html`<input class="product-search" type="search" value=${search} placeholder=${L.product.search}
          aria-label=${L.product.search} onInput=${(event) => setSearch(event.currentTarget.value)} />`
      : null}
    ${!open ? html`<div class="product-list">${item(chosen)}</div>` : null}
    ${open && items.length
      ? html`<div class="product-list" role="group" aria-label=${L.product.list}>
          ${toggle({ show: SHOW_ALL }, shown === SHOW_ALL, L.product.all, t(L.product.all_hint, { slots: count(slots, L.units.slots) }))}
          ${listed.map(item)}
          ${unknown.length
            ? html`<div class="product-item static" title=${L.product.unknown_hint}>
                <span class="product-name">${L.product.unknown}</span>
                <span class="product-meta">${unknown
                  .flatMap((entry) => entry.segments.map((segment) => segment.segment.path ?? segment.segment.label))
                  .join(", ")}</span>
              </div>`
            : null}
        </div>`
      : null}
    ${station
      ? html`<${StationFields} station=${station} />`
      : html`${chosen ? html`<${Variants} product=${chosen} stores=${stores} />` : null}
          <${FilterFields} filters=${filters} onFilters=${onFilters} stores=${stores} products=${known} />`}
  <//>
  </div>`;
}

/**
 * The choices of a station product (map/stations.js `stationChoice`).
 *
 * @typedef {object} StationPanel
 * @property {import("./stations.js").StationChoice} choice
 * @property {boolean} loading - The datasets are being read.
 * @property {import("../api.js").ApiError|undefined} error - Of the datasets.
 * @property {(patch: Object<string, string|null>) => void} onChange - Changes
 *   the station parameters of the address.
 */

/**
 * The dataset chips, the type chips of a meteo or mixed product and the
 * stations on an area's boundary (SPEC 6.7, ADR-045); a hydro or groundwater
 * product has no type chips.
 *
 * @param {{station: StationPanel}} props
 */
function StationFields({ station }) {
  const id = useId();
  const { choice, loading, error, onChange } = station;
  const S = L.stations;
  const toggleKind = (kind) => {
    const next = choice.meteoKinds.includes(kind)
      ? choice.meteoKinds.filter((item) => item !== kind)
      : [...choice.meteoKinds, kind];
    onChange({ meteo_kind: METEO_KINDS.filter((item) => next.includes(item)).join(",") || null });
  };
  const chip = (key, text, on, title, onClick) => html`<button type="button" key=${key}
    class=${`chip${on ? " on" : ""}`} aria-pressed=${on ? "true" : "false"} title=${title} onClick=${onClick}>${text}</button>`;
  return html`<div class="station-fields">
    <div class="station-field" role="group" aria-labelledby=${`${id}-dataset`}>
      <span class="station-field-label" id=${`${id}-dataset`}>${S.dataset}</span>
      ${error ? html`<${ProblemView} problem=${error.problem} compact />` : null}
      ${loading && !choice.datasets.length ? html`<${Spinner} label=${S.datasets_loading} />` : null}
      ${!loading && !error && !choice.datasets.length ? html`<p class="hint">${S.no_datasets}</p>` : null}
      ${choice.datasets.length
        ? html`<div class="chip-row">${choice.datasets.map((item) =>
            chip(item.dataset, item.name ?? item.dataset, item.dataset === choice.dataset?.dataset, datasetTitle(item), () =>
              onChange({ dataset: item.dataset, color: null }),
            ),
          )}</div>`
        : null}
    </div>
    ${choice.kind === "hydro" || choice.kind === "groundwater"
      ? null
      : html`<div class="station-field" role="group" aria-labelledby=${`${id}-types`}>
          <span class="station-field-label" id=${`${id}-types`}>${S.types}</span>
          <div class="chip-row">${METEO_KINDS.map((kind) =>
            chip(kind, S.type_chips[kind], choice.meteoKinds.includes(kind), S.kind[kind], () => toggleKind(kind)),
          )}</div>
          <span class="field-hint">${S.types_hint}</span>
        </div>`}
    <div class="check-field station-boundary">
      <input type="checkbox" id=${`${id}-boundary`} checked=${choice.boundary}
        aria-describedby=${`${id}-boundary-hint`}
        onChange=${(event) => onChange({ [BOUNDARY_PARAM]: event.currentTarget.checked ? null : "false" })} />
      <label for=${`${id}-boundary`}>${S.boundary}</label>
    </div>
    <span class="field-hint" id=${`${id}-boundary-hint`}>${S.boundary_hint}</span>
  </div>`;
}

/** A dataset's key, provider and default years, for its chip's title. */
function datasetTitle(item) {
  return t(L.stations.dataset_title, {
    dataset: item.dataset,
    provider: providerName(item.provider),
    year_type: L.stations.year_types[item.year_type] ?? item.year_type,
    years: item.years ? `${item.years.from}–${item.years.to}` : T.common.empty,
  });
}

function Variants({ product, stores }) {
  const several = new Set(product.segments.map((segment) => segment.store)).size > 1;
  const storeName = (id) => stores.find((store) => store.id === id)?.name ?? id;
  const names = segmentVariantNames(product);
  return html`<details class="variants">
    <summary>${L.product.variants} (${product.segments.length})</summary>
    <ul>
      ${product.segments.map(
        (item) => html`<li key=${`${item.store}:${item.segment.path}`}>
          <${Tech} value=${[
            [L.product.producer_name, item.segment.label],
            [L.product.segment, item.segment.path ?? T.common.empty],
            [L.product.dataset_key, item.segment.dataset_key ?? T.common.empty],
          ]}>${names.get(item.segment.path)}<//>
          <span class="faint">${[
            several ? storeName(item.store) : null,
            count(item.slots, L.units.slots),
            count(item.versions, T.common.units.versions),
          ]
            .filter(Boolean)
            .join(" · ")}</span>
        </li>`,
      )}
    </ul>
  </details>`;
}

const TEXT_FILTERS = ["years", "unit", "q"];

function FilterFields({ filters, onFilters, stores, products }) {
  const id = useId();
  const [draft, setDraft] = useState(() => pickText(filters));
  useEffect(() => setDraft(pickText(filters)), [TEXT_FILTERS.map((name) => filters[name] ?? "").join("|")]);
  const set = (name, value) => onFilters({ [name]: value || null });
  const apply = (event) => {
    event?.preventDefault();
    const patch = {};
    for (const name of TEXT_FILTERS) {
      const value = draft[name].trim();
      if (value !== (filters[name] ?? "")) patch[name] = value || null;
    }
    if (Object.keys(patch).length) onFilters(patch);
  };
  const countries = [...new Set(products.flatMap((item) => item.countries))].sort();
  const active = ["store", "country", "years", "unit", "versions", "status", "q"].filter((name) => filters[name]);
  const field = (name, label, control, hint) => html`<div class="field">
    <label for=${`${id}-${name}`}>${label}</label>${control}
    ${hint ? html`<span class="field-hint" id=${`${id}-${name}-hint`}>${hint}</span>` : null}
  </div>`;
  const text = (name, placeholder, hint) => html`<input id=${`${id}-${name}`} class=${name === "q" ? "" : "mono"}
    value=${draft[name]} placeholder=${placeholder} spellcheck="false" autocomplete="off"
    aria-describedby=${hint ? `${id}-${name}-hint` : null}
    onInput=${(event) => setDraft({ ...draft, [name]: event.currentTarget.value })} onBlur=${apply} />`;
  return html`<details class="map-filters" open=${active.length > 0}>
    <summary>${L.filters.title}${active.length ? html` <span class="badge-count">${active.length}</span>` : null}</summary>
    <form class="filter-fields" onSubmit=${apply}>
      ${stores.length > 1
        ? field(
            "store",
            L.filters.store,
            html`<select id=${`${id}-store`} value=${filters.store ?? ""} onChange=${(event) => set("store", event.currentTarget.value)}>
              <option value="">${L.filters.store_all}</option>
              ${stores.map((store) => html`<option value=${store.id}>${store.name}</option>`)}
            </select>`,
          )
        : null}
      ${field(
        "country",
        L.filters.country,
        html`<select id=${`${id}-country`} value=${filters.country ?? ""} onChange=${(event) => set("country", event.currentTarget.value)}>
          <option value="">${L.filters.country_all}</option>
          ${countries.map((code) => html`<option value=${code}>${L.countries[code] ? `${L.countries[code]} (${code})` : code}</option>`)}
        </select>`,
      )}
      ${field("years", L.filters.years, text("years", L.filters.years_placeholder))}
      ${field("unit", L.filters.unit, text("unit", L.filters.unit_placeholder, L.filters.unit_hint), L.filters.unit_hint)}
      ${field(
        "versions",
        L.filters.versions,
        html`<select id=${`${id}-versions`} value=${filters.versions ?? "current"}
          onChange=${(event) => set("versions", event.currentTarget.value === "current" ? null : event.currentTarget.value)}>
          ${Object.entries(L.filters.versions_options).map(([value, label]) => html`<option value=${value}>${label}</option>`)}
        </select>`,
      )}
      ${field(
        "status",
        L.filters.status,
        html`<select id=${`${id}-status`} value=${filters.status ?? ""} onChange=${(event) => set("status", event.currentTarget.value)}>
          <option value="">${L.filters.status_all}</option>
          ${Object.entries(L.filters.status_options).map(([value, label]) => html`<option value=${value}>${label}</option>`)}
        </select>`,
      )}
      ${field("q", L.filters.q, text("q", L.filters.q_placeholder))}
      <div class="filter-actions">
        <button type="submit" class="btn sm">${L.filters.apply}</button>
        ${active.length
          ? html`<button type="button" class="btn sm ghost"
              onClick=${() => onFilters(Object.fromEntries(active.map((name) => [name, null])))}>${L.filters.clear}</button>`
          : null}
      </div>
    </form>
  </details>`;
}

function pickText(filters) {
  return Object.fromEntries(TEXT_FILTERS.map((name) => [name, filters[name] ?? ""]));
}
