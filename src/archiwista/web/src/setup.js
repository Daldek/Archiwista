/**
 * The first-run wizard, and later the settings it edits (docs/SPEC.md 5.5):
 * stores (Kartograf's store
 * root, the directory with `kartograf-store.json`, and Obserwator's two roots, A-ADR-056:
 * its raw root, the directory with `obserwator-store.json` where its archives are
 * downloaded, and its data root, the directory with `obserwator-data.json` holding the
 * series, station catalogs and analyses Obserwator builds from the raw root; both while
 * the source `obserwator` is available or the store already has one, SPEC 5.8), project
 * directories, offline mode and the preview cache limit (with the cache's usage from
 * `/health`), saved at once with `PUT /settings`. The server checks the directories and
 * asks the producer about each new or moved one; anything wrong keeps the settings in
 * effect and comes back as Polish problems per field, shown at the field. The default store
 * and project directory Archiwista takes from `nogat.toml` (`derived` of `GET /settings`,
 * ADR-066) are shown read-only above the person's own stores and project directories, with
 * where each directory was found; they are not part of the draft, so a save leaves them
 * out of the body (the server keeps them) and a problem's index counts the body's own
 * entries. With the default store no first store is asked for. A new store's full scan is
 * started by the server's scheduler and its progress shows in the index banner.
 * Only an administrator saves settings (`settings.write`): anyone else walks the same
 * steps read-only from the start, without the step „Zapis” and its button, and the page
 * says whose role changes them.
 * The step lives in the address
 * (`?view=setup&step=projects`, `&saved=1` after a save), so Back walks the
 * steps and a reload keeps them.
 */

import { putSettings } from "./api.js";
import { storeLine } from "./banner.js";
import { useApp } from "./context.js";
import { int, plural } from "./format.js";
import { T, t } from "./labels/index.js";
import { navigate, useRoute } from "./router.js";
import { startView } from "./routes.js";
import { html, Icon, ProblemView, Spinner, useEffect, useId, useRef, useState } from "./ui.js";

const L = T.setup;
const STEPS = ["stores", "projects", "mode", "save"];
/** The steps of a person who may not save. */
const READ_STEPS = STEPS.filter((step) => step !== "save");
const STORE_ID = /^[a-z0-9][a-z0-9_-]{0,31}$/;
/** Settings fields of problems: `stores[0].kartograf`, `stores[0].obserwator`,
 * `stores[0].obserwator_data`, `project_dirs[1]`. */
const FIELD = /^(stores|project_dirs)\[(\d+)\](?:\.(\w+))?$/;
const STORE_FIELDS = new Set(["id", "name", "kartograf", "obserwator", "obserwator_data", "kind"]);
/** A store's directories, in the order the wizard shows them. */
const STORE_DIRECTORIES = ["kartograf", "obserwator", "obserwator_data"];
const NO_ERRORS = { stores: {}, projects: {}, preview: null, general: [] };
const LIMIT_GB = { min: 1, max: 10_000 };
const GIB = 1024 ** 3;
const MIB = 1024 ** 2;
const CACHE_SIZE = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 1 });
const SHARE = new Intl.NumberFormat("pl-PL", { style: "percent", maximumFractionDigits: 1 });
/** Nogat's catalogue of base maps, the kit's file the server reads too (A-ADR-061). */
const CATALOGUE = new URL("../nogat/nogat-basemaps.json", import.meta.url);
/** Settings the page's CSP follows: a change of one needs a new page. */
const CSP_SETTINGS = ["offline", "basemaps", "basemap_mirrors", "basemap_extra"];

let lastKey = 0;
const nextKey = () => ++lastKey;

/** Whether the session may change the settings; without it every field is read-only. */
function useWritable() {
  return useApp().session.roles.includes("admin");
}

/** The wizard view (route `setup`). */
export default function SetupView() {
  const app = useApp();
  // The sources of `/health` stand above the fields, and may add some.
  if (app.settings === undefined || !(app.health || app.healthError)) {
    return html`<div class="page">
      ${app.settingsError ? html`<${ProblemView} problem=${app.settingsError.problem} />` : html`<${Spinner} />`}
    </div>`;
  }
  return html`<${Wizard} initial=${app.settings} />`;
}

function Wizard({ initial }) {
  const app = useApp();
  const route = useRoute();
  const writable = useWritable();
  const steps = writable ? STEPS : READ_STEPS;
  // A first run: no store in effect at all. With the default store of nogat.toml the app
  // opens as usual and this view is the settings, even before a store of the person's own.
  const [first] = useState(() => writable && initial.stores.length === 0);
  const derived = derivedOf(initial);
  const [draft, setDraft] = useState(() => draftOf(initial, derived, writable));
  const [errors, setErrors] = useState(NO_ERRORS);
  const [problem, setProblem] = useState(null);
  const [saving, setSaving] = useState(false);
  const heading = useRef(null);
  const step = steps.includes(route.params.step) ? route.params.step : steps[0];
  const saved = writable && route.params.saved === "1";

  useEffect(() => heading.current?.focus(), [step, saved]);
  // Opened as the first-run fallback of `/`: name the view, so the address
  // keeps the wizard once a store exists and the start view changes.
  useEffect(() => {
    if (route.view !== "setup") navigate("setup", route.params, { replace: true });
  }, [route.view]);

  const go = (target) => navigate("setup", { step: target });
  const change = (patch) => setDraft((current) => ({ ...current, ...patch }));

  const next = () => {
    if (writable && step === "stores") {
      const found = storeErrors(draft.stores, app.health?.sources, derived.store);
      setErrors({ ...NO_ERRORS, stores: found });
      if (Object.keys(found).length) return;
    }
    if (writable && step === "mode") {
      const limit = limitError(draft.previewLimit);
      setErrors({ ...NO_ERRORS, preview: limit });
      if (limit) return;
    }
    go(steps[steps.indexOf(step) + 1]);
  };

  const save = async () => {
    const found = storeErrors(draft.stores, app.health?.sources, derived.store);
    if (Object.keys(found).length) {
      setErrors({ ...NO_ERRORS, stores: found });
      go("stores");
      return;
    }
    const limit = limitError(draft.previewLimit);
    if (limit) {
      setErrors({ ...NO_ERRORS, preview: limit });
      go("mode");
      return;
    }
    const body = bodyOf(initial, draft);
    setSaving(true);
    setProblem(null);
    try {
      const answer = await putSettings(body.settings);
      const reload = CSP_SETTINGS.some(
        (key) => JSON.stringify(answer[key]) !== JSON.stringify(initial[key]),
      );
      setErrors(NO_ERRORS);
      navigate("setup", { step: "save", saved: "1" }, { replace: true });
      if (reload) {
        // The CSP belongs to the document: a new mode needs a new page.
        location.reload();
        return;
      }
      app.setSettings(answer);
      app.refreshHealth();
    } catch (error) {
      if (!error.problem) throw error;
      const fields = problemFields(error.problem, draft, body.projectKeys);
      setErrors(fields);
      setProblem(error.problem);
      if (Object.keys(fields.stores).length) go("stores");
      else if (Object.keys(fields.projects).length) go("projects");
      else if (fields.preview) go("mode");
    } finally {
      setSaving(false);
    }
  };

  const submit = (event) => {
    event.preventDefault();
    if (step === "save") save();
    else next();
  };

  const title = first ? L.title_first : L.title_edit;
  const body = saved
    ? html`<${Saved}
        stores=${[
          ...(derived.store ? [derived.store.id] : []),
          ...draft.stores.map((store) => store.id.trim()),
        ]}
        onEdit=${() => go("stores")} />`
    : html`<form class="wizard-form" onSubmit=${submit} novalidate>
        ${step === "stores"
          ? html`<${StoresStep} draft=${draft} change=${change} errors=${errors}
              problem=${problem} derived=${derived} />`
          : null}
        ${step === "projects"
          ? html`<${ProjectsStep} draft=${draft} change=${change} errors=${errors}
              problem=${problem} derived=${derived} />`
          : null}
        ${step === "mode"
          ? html`<${ModeStep} draft=${draft} change=${change} errors=${errors}
              own=${initial.basemap_extra ?? []} />`
          : null}
        ${step === "save"
          ? html`<${SaveStep} draft=${draft} problem=${problem} saving=${saving}
              derived=${derived} />`
          : null}
        <div class="wizard-actions">
          ${step !== steps[0]
            ? html`<button type="button" class="btn" onClick=${() => go(steps[steps.indexOf(step) - 1])}>
                ${T.common.actions.back}</button>`
            : null}
          ${step === "save"
            ? html`<button type="submit" class="btn primary" disabled=${saving}>
                ${saving ? html`<span class="spinner" aria-hidden="true"></span>${L.saving}` : first ? L.save : L.save_edit}
              </button>`
            : step !== steps[steps.length - 1]
              ? html`<button type="submit" class="btn primary">${T.common.actions.next}</button>`
              : null}
        </div>
      </form>`;
  return html`<div class="page wizard">
    <header class="wizard-head">
      <h1 tabindex="-1" ref=${heading}>${title}</h1>
      <p class="muted">${writable ? (first ? L.intro_first : L.intro_edit) : L.intro_read}</p>
      ${writable ? null : html`<p class="hint warn">${L.read_only}</p>`}
    </header>
    <ol class="wizard-steps" aria-label=${L.steps_label}>
      ${steps.map((name, index) => {
        const state = saved || index < steps.indexOf(step) ? "done" : name === step ? "current" : "";
        return html`<li class=${state} aria-current=${name === step && !saved ? "step" : null}>
          <button type="button" class="wizard-step" disabled=${saving} onClick=${() => go(name)}>
            <span class="step-num">${state === "done" ? html`<${Icon} name="check" size=${12} stroke=${3} />` : index + 1}</span>
            ${L.step[name]}
          </button>
        </li>`;
      })}
    </ol>
    ${body}
  </div>`;
}

function StoresStep({ draft, change, errors, problem, derived }) {
  const { health } = useApp();
  const writable = useWritable();
  const update = (key, patch) =>
    change({
      stores: draft.stores.map((store) => {
        if (store.key !== key) return store;
        const next = { ...store, ...patch };
        if ("name" in patch && !store.idEdited) next.id = slug(patch.name);
        if ("id" in patch) next.idEdited = true;
        return next;
      }),
    });
  const remove = (key) => change({ stores: draft.stores.filter((store) => store.key !== key) });
  // Beside the default store every store of the person's own may go; without it one stays.
  const removable = writable && (Boolean(derived.store) || draft.stores.length > 1);
  return html`<section class="wizard-step-body">
    <${Sources} sources=${health?.sources} />
    <${General} errors=${errors} problem=${problem} />
    ${derived.store
      ? html`<${DefaultStore} store=${derived.store} directories=${derived.directories} />`
      : null}
    ${draft.stores.length || derived.store ? null : html`<p class="muted">${L.store.none}</p>`}
    ${draft.stores.map((store, index) => {
      const fieldErrors = errors.stores[store.key] ?? {};
      return html`<fieldset class="step current" key=${store.key}>
        <legend class="step-title">${t(L.store.legend, { number: index + 1 })}</legend>
        <${TextField} label=${L.store.name} hint=${L.store.name_hint} value=${store.name}
          error=${fieldErrors.name} name=${`stores[${index}].name`}
          onInput=${(value) => update(store.key, { name: value })} />
        <${TextField} label=${L.store.id} hint=${L.store.id_hint} value=${store.id} mono
          error=${fieldErrors.id} name=${`stores[${index}].id`}
          onInput=${(value) => update(store.key, { id: value })} />
        <${TextField} label=${L.store.kartograf} hint=${L.store.kartograf_hint} value=${store.kartograf} mono
          error=${fieldErrors.kartograf} name=${`stores[${index}].kartograf`}
          onInput=${(value) => update(store.key, { kartograf: value })} />
        ${obserwatorOffered(store, health?.sources)
          ? html`<${TextField} label=${L.store.obserwator} hint=${L.store.obserwator_hint}
              value=${store.obserwator} mono error=${fieldErrors.obserwator}
              name=${`stores[${index}].obserwator`}
              onInput=${(value) => update(store.key, { obserwator: value })} />
            <${TextField} label=${L.store.obserwator_data} hint=${L.store.obserwator_data_hint}
              value=${store.obserwator_data} mono error=${fieldErrors.obserwator_data}
              name=${`stores[${index}].obserwator_data`}
              onInput=${(value) => update(store.key, { obserwator_data: value })} />`
          : null}
        <${SelectField} label=${L.store.kind} value=${store.kind} error=${fieldErrors.kind}
          name=${`stores[${index}].kind`} onChange=${(value) => update(store.key, { kind: value })}
          options=${[
            ["", L.store.kind_auto],
            ["local", T.common.store_kind.local],
            ["share", T.common.store_kind.share],
          ]} />
        ${removable
          ? html`<button type="button" class="btn ghost sm" onClick=${() => remove(store.key)}>
              <${Icon} name="trash" size=${14} />${L.store.remove}</button>`
          : null}
      </fieldset>`;
    })}
    ${writable
      ? html`<button type="button" class="btn" onClick=${() => change({ stores: [...draft.stores, emptyStore()] })}>
          <${Icon} name="plus" />${L.store.add}</button>`
      : null}
  </section>`;
}

/**
 * The default store of `nogat.toml`, read-only (ADR-066): its name and id, and each of its
 * directories with where it was found. It is moved in `nogat.toml`, never here.
 *
 * @param {{store: import("./types.js").StoreSettings,
 *   directories: Object<string, import("./types.js").DerivedDirectory>}} props
 */
function DefaultStore({ store, directories }) {
  return html`<fieldset class="step current">
    <legend class="step-title">${L.default_store.legend}</legend>
    <p class="hint">${L.default_store.hint}</p>
    <dl class="kv summary">
      <dt>${L.store.name}</dt>
      <dd><b>${store.name}</b> <code>${store.id}</code></dd>
      ${STORE_DIRECTORIES.filter((field) => directories[field]).map(
        (field) => html`<dt>${L.store[field]}</dt>
          <dd><${DerivedPath} directory=${directories[field]} /></dd>`,
      )}
    </dl>
  </fieldset>`;
}

/**
 * A directory taken from `nogat.toml` and where it was found: under the data directory, a
 * variable (of the environment or of a `.env` file), or a key of `nogat.toml`.
 *
 * @param {{directory: import("./types.js").DerivedDirectory}} props
 */
function DerivedPath({ directory }) {
  const origin = L.default_store.origin[directory.source];
  return html`<span class="mono path">${directory.path}</span>${origin
      ? html` <span class="muted">(${t(origin, { name: directory.name ?? "" })})</span>`
      : null}`;
}

function ProjectsStep({ draft, change, errors, problem, derived }) {
  const writable = useWritable();
  const update = (key, path) =>
    change({ projects: draft.projects.map((dir) => (dir.key === key ? { ...dir, path } : dir)) });
  const remove = (key) => change({ projects: draft.projects.filter((dir) => dir.key !== key) });
  return html`<section class="wizard-step-body">
    <${General} errors=${errors} problem=${problem} />
    <fieldset class="step current">
      <legend class="step-title">${L.projects.legend}</legend>
      <p class="hint">${L.projects.hint}</p>
      ${derived.projectDir
        ? html`<dl class="kv summary">
            <dt>${L.projects.default}</dt>
            <dd><${DerivedPath} directory=${derived.projectDir} /></dd>
          </dl>
          <p class="hint">${L.projects.default_hint}</p>`
        : null}
      ${draft.projects.length || derived.projectDir
        ? null
        : html`<p class="muted">${L.projects.none}</p>`}
      ${draft.projects.map(
        (dir, index) => html`<div class="field-row" key=${dir.key}>
          <${TextField} label=${t(L.projects.path, { number: index + 1 })} value=${dir.path} mono
            error=${errors.projects[dir.key]} name=${`project_dirs[${index}]`}
            onInput=${(value) => update(dir.key, value)} />
          ${writable
            ? html`<button type="button" class="btn ghost icon-btn" onClick=${() => remove(dir.key)}
                title=${L.projects.remove} aria-label=${L.projects.remove}><${Icon} name="trash" /></button>`
            : null}
        </div>`,
      )}
      ${writable
        ? html`<button type="button" class="btn" onClick=${() => change({ projects: [...draft.projects, { key: nextKey(), path: "" }] })}>
            <${Icon} name="plus" />${L.projects.add}</button>`
        : null}
    </fieldset>
  </section>`;
}

function ModeStep({ draft, change, errors, own }) {
  const id = useId();
  const writable = useWritable();
  const catalogue = useCatalogue();
  const allow = (entry, on) => {
    const others = draft.basemaps.filter((other) => other !== entry);
    change({ basemaps: on ? [...others, entry] : others });
  };
  const owned = own.map((basemap) => `${basemap.name} (${basemap.attribution})`).join(", ");
  return html`<section class="wizard-step-body">
    <fieldset class="step current">
      <legend class="step-title">${L.mode.legend}</legend>
      <div class="check-field">
        <input type="checkbox" id=${id} checked=${draft.offline} disabled=${!writable} aria-describedby=${`${id}-hint`}
          onChange=${(event) => change({ offline: event.currentTarget.checked })} />
        <label for=${id}>${L.mode.offline}</label>
      </div>
      <p class="hint" id=${`${id}-hint`}>${L.mode.offline_hint}</p>
      <div class="basemap-choices" role="group" aria-labelledby=${`${id}-basemaps`}>
        <p class="hint" id=${`${id}-basemaps`}>${L.mode.basemaps}</p>
        ${catalogue === null
          ? html`<${Spinner} />`
          : catalogue.map((entry) => html`<div class="check-field" key=${entry.id}>
              <input type="checkbox" id=${`${id}-${entry.id}`}
                checked=${draft.basemaps.includes(entry.id)} disabled=${!writable}
                aria-describedby=${`${id}-${entry.id}-credit`}
                onChange=${(event) => allow(entry.id, event.currentTarget.checked)} />
              <label for=${`${id}-${entry.id}`}>${entry.label}</label>
              <span class="hint" id=${`${id}-${entry.id}-credit`}>${entry.credit?.text ?? ""}</span>
            </div>`)}
      </div>
      <p class="hint">${L.mode.basemaps_own} ${owned || L.mode.basemaps_none}</p>
    </fieldset>
    <fieldset class="step current">
      <legend class="step-title">${L.previews.legend}</legend>
      <p class="hint">${L.previews.hint}</p>
      <${TextField} label=${L.previews.limit} hint=${L.previews.limit_hint} value=${draft.previewLimit}
        error=${errors.preview} name="preview_cache_limit_gb" type="number" min=${LIMIT_GB.min}
        max=${LIMIT_GB.max} short onInput=${(value) => change({ previewLimit: value })} />
      <${CacheUsage} />
    </fieldset>
  </section>`;
}

/**
 * The entries of Nogat's catalogue of base maps, in its order: `null` while
 * the file loads, none when it cannot be read.
 */
function useCatalogue() {
  const [entries, setEntries] = useState(null);
  useEffect(() => {
    let live = true;
    fetch(CATALOGUE)
      .then((answer) => (answer.ok ? answer.json() : { entries: [] }))
      .then((document) => live && setEntries(document.entries ?? []), () => live && setEntries([]));
    return () => {
      live = false;
    };
  }, []);
  return entries;
}

/** The preview cache against its limit, as the server's `/health` gives it. */
function CacheUsage() {
  const { health } = useApp();
  const usage = health?.previews;
  if (!usage) return html`<p class="hint">${L.previews.usage_none}</p>`;
  const share = usage.limit_bytes ? usage.used_bytes / usage.limit_bytes : 0;
  return html`<div class="cache-usage">
    <p class="hint">${t(L.previews.usage, {
      used: cacheSize(usage.used_bytes),
      limit: cacheSize(usage.limit_bytes),
      percent: SHARE.format(share),
      objects: int(usage.objects),
      files: plural(usage.objects, T.common.units.files),
    })}</p>
    <progress max=${usage.limit_bytes} value=${Math.min(usage.used_bytes, usage.limit_bytes)}
      aria-label=${L.previews.usage_label}></progress>
  </div>`;
}

function SaveStep({ draft, problem, saving, derived }) {
  const projects = [
    ...(derived.projectDir ? [derived.projectDir.path] : []),
    ...draft.projects.map((dir) => dir.path.trim()).filter(Boolean),
  ];
  return html`<section class="wizard-step-body">
    ${problem
      ? html`${problem.details?.problems?.length ? html`<p class="hint warn">${L.invalid}</p>` : null}
          <${ProblemView} problem=${problem} />`
      : null}
    <fieldset class="step current" disabled=${saving}>
      <legend class="step-title">${L.summary.legend}</legend>
      <dl class="kv summary">
        <dt>${L.summary.stores}</dt>
        <dd>
          ${derived.store
            ? html`<${SummaryStore} store=${derived.store} note=${L.default_store.legend} />`
            : null}
          ${draft.stores.map((store) => html`<${SummaryStore} store=${store} />`)}
        </dd>
        <dt>${L.summary.projects}</dt>
        <dd>${projects.length
          ? projects.map((path) => html`<div class="mono path">${path}</div>`)
          : L.projects.none}</dd>
        <dt>${L.summary.mode}</dt>
        <dd>${draft.offline ? L.summary.offline : L.summary.online}</dd>
        <dt>${L.summary.previews}</dt>
        <dd>${t(L.summary.previews_value, { limit: draft.previewLimit.trim() })}</dd>
      </dl>
    </fieldset>
  </section>`;
}

/**
 * A store of the summary: its name, id, directories and kind; `note` says where it comes
 * from when it is not the person's own (the default store of `nogat.toml`).
 */
function SummaryStore({ store, note }) {
  return html`<div class="summary-store">
    <b>${store.name}</b> <code>${store.id}</code>
    <${SummaryPath} label=${L.summary.kartograf} path=${store.kartograf} />
    <${SummaryPath} label=${L.summary.obserwator} path=${store.obserwator} />
    <${SummaryPath} label=${L.summary.obserwator_data} path=${store.obserwator_data} />
    <div class="muted">${store.kind ? T.common.store_kind[store.kind] : L.summary.kind_auto}</div>
    ${note ? html`<div class="muted">${note}</div>` : null}
  </div>`;
}

/** A store directory of the summary, named by its producer; nothing when the store has none. */
function SummaryPath({ label, path }) {
  if (!path?.trim()) return null;
  return html`<div class="mono path"><span class="muted">${label}</span> ${path}</div>`;
}

function Saved({ stores, onEdit }) {
  const { health } = useApp();
  const start = startView();
  const items = stores.map((id) => health?.stores.find((item) => item.store === id));
  return html`<section class="wizard-step-body">
    <div class="step done saved" role="status">
      <div class="step-head"><span class="step-num"><${Icon} name="check" size=${12} stroke=${3} /></span>
        <span class="step-title">${L.saved}</span></div>
      <h2 class="section-title">${L.progress_title}</h2>
      <p class="hint">${L.progress_note}</p>
      <ul class="saved-stores">
        ${items.map((item, index) => html`<li key=${stores[index]}>${item ? html`<${StoreOutcome} item=${item} />` : html`<${Spinner} />`}</li>`)}
      </ul>
    </div>
    <div class="wizard-actions">
      <button type="button" class="btn" onClick=${onEdit}>${L.edit_again}</button>
      ${start.id !== "setup"
        ? html`<button type="button" class="btn primary" onClick=${() => navigate(null)}>${L.go_start}</button>`
        : null}
    </div>
  </section>`;
}

function StoreOutcome({ item }) {
  const { state } = item;
  if (state.status === "available" && state.indexed_at && !state.running_job) {
    return html`<span class="outcome ok"><${Icon} name="check" size=${14} />
      ${t(L.indexed, {
        store: item.name,
        slots: int(state.slots),
        files: plural(state.slots, T.common.units.files),
        versions: int(state.versions),
        versions_word: plural(state.versions, T.common.units.versions),
      })}</span>`;
  }
  const line = storeLine(item);
  if (line && line.level !== "info") return html`<span class="outcome warn"><${Icon} name="alert" size=${14} />${line.text}</span>`;
  return html`<${Spinner} label=${t(L.scanning, { store: item.name })} />`;
}

function Sources({ sources }) {
  if (!sources) return null;
  return html`<div class="sources">
    <h2 class="section-title">${L.sources_title}</h2>
    ${sources.length
      ? sources.map(
          (source) => html`<div class=${`source ${source.status === "available" ? "ok" : "bad"}`}>
            <${Icon} name=${source.status === "available" ? "check" : "alert"} size=${14} />
            <span>${source.message}${source.fix ? html` <b>${source.fix}</b>` : null}</span>
          </div>`,
        )
      : html`<p class="hint warn">${L.sources_none}</p>`}
  </div>`;
}

/** The validation summary above the fields after a refused save. */
function General({ errors, problem }) {
  if (!problem?.details?.problems?.length) return null;
  return html`<div class="general-errors">
    <p class="hint warn">${L.invalid}</p>
    ${errors.general.length ? html`<ul>${errors.general.map((text) => html`<li>${text}</li>`)}</ul>` : null}
  </div>`;
}

function TextField({ label, hint, error, value, onInput, name, mono, short, type = "text", min, max, children }) {
  const id = useId();
  const writable = useWritable();
  const described = [hint ? `${id}-hint` : null, error ? `${id}-error` : null].filter(Boolean).join(" ");
  const classes = [mono ? "mono" : null, short ? "short" : null].filter(Boolean).join(" ");
  return html`<div class=${error ? "field invalid" : "field"}>
    <label for=${id}>${label}</label>
    <input id=${id} name=${name} type=${type} class=${classes || null} value=${value} min=${min} max=${max}
      readonly=${!writable} spellcheck="false" autocomplete="off" aria-invalid=${error ? "true" : null}
      aria-describedby=${described || null} onInput=${(event) => onInput(event.currentTarget.value)} />
    ${error ? html`<span class="field-error" id=${`${id}-error`}>${error}</span>` : null}
    ${hint ? html`<span class="field-hint" id=${`${id}-hint`}>${hint}</span>` : null}
    ${children}
  </div>`;
}

function SelectField({ label, value, error, options, onChange, name }) {
  const id = useId();
  const writable = useWritable();
  return html`<div class=${error ? "field invalid" : "field"}>
    <label for=${id}>${label}</label>
    <select id=${id} name=${name} value=${value} disabled=${!writable} aria-invalid=${error ? "true" : null}
      onChange=${(event) => onChange(event.currentTarget.value)}>
      ${options.map(([option, text]) => html`<option value=${option}>${text}</option>`)}
    </select>
    ${error ? html`<span class="field-error">${error}</span>` : null}
  </div>`;
}

// Draft, body and problems -----------------------------------------------------

/**
 * What the settings in effect take from `nogat.toml` (`derived`, ADR-066): the default
 * store (the first of `stores`) with where each of its directories was found, and the
 * project directory (the first of `project_dirs`). None of them is part of the draft.
 *
 * @param {import("./types.js").Settings} settings
 * @returns {{store: import("./types.js").StoreSettings|null,
 *   directories: Object<string, import("./types.js").DerivedDirectory>,
 *   projectDir: import("./types.js").DerivedDirectory|null}}
 */
function derivedOf(settings) {
  const derived = settings.derived ?? {};
  return {
    store: (derived.store && settings.stores.find((store) => store.id === derived.store)) || null,
    directories: derived.directories ?? {},
    projectDir: derived.project_dir ?? null,
  };
}

/**
 * The wizard's draft: the settings in effect without what `derived` names, with an empty
 * first store to fill in when there is none and the session may save (`writable`).
 */
function draftOf(settings, derived, writable) {
  const stores = settings.stores
    .filter((store) => store !== derived.store)
    .map((store) => ({
      key: nextKey(),
      id: store.id,
      name: store.name,
      kartograf: store.kartograf ?? "",
      obserwator: store.obserwator ?? "",
      obserwator_data: store.obserwator_data ?? "",
      kind: store.kind ?? "",
      idEdited: true,
      original: store,
    }));
  const projectDirs = settings.project_dirs ?? [];
  const own = derived.projectDir && projectDirs[0] === derived.projectDir.path
    ? projectDirs.slice(1)
    : projectDirs;
  return {
    // With the default store a store of the person's own is optional; without it, asked for.
    stores: stores.length || derived.store || !writable ? stores : [emptyStore()],
    projects: own.map((path) => ({ key: nextKey(), path })),
    offline: Boolean(settings.offline),
    basemaps: [...(settings.basemaps ?? [])],
    previewLimit: String(settings.preview_cache_limit_gb ?? 20),
  };
}

function emptyStore() {
  return {
    key: nextKey(),
    id: "",
    name: "",
    kartograf: "",
    obserwator: "",
    obserwator_data: "",
    kind: "",
    idEdited: false,
    original: null,
  };
}

/**
 * The settings to save: those in effect with the wizard's changes (PUT
 * replaces everything), and the draft keys of the saved project directories.
 * The default store and project directory of `nogat.toml` are left out, as is
 * `derived` itself: the server keeps them in effect, so a problem's index
 * (`stores[i]`, `project_dirs[i]`) counts the body's own entries, the draft's.
 */
function bodyOf(initial, draft) {
  const { derived: _derived, ...inEffect } = initial;
  const projects = draft.projects.filter((dir) => dir.path.trim());
  return {
    settings: {
      ...inEffect,
      offline: draft.offline,
      basemaps: draft.basemaps,
      preview_cache_limit_gb: Number(draft.previewLimit.trim()),
      project_dirs: projects.map((dir) => dir.path.trim()),
      stores: draft.stores.map((store) => ({
        id: store.id.trim(),
        name: store.name.trim(),
        kartograf: store.kartograf.trim() || null,
        obserwator: store.obserwator.trim() || null,
        obserwator_data: store.obserwator_data.trim() || null,
        kind: store.kind || null,
        path_aliases: store.original?.path_aliases ?? {},
      })),
    },
    projectKeys: projects.map((dir) => dir.key),
  };
}

/**
 * Whether a store's Obserwator fields (its raw and data roots) are offered: the source
 * `obserwator` is available (SPEC 5.8), or the store has a directory of it already (saved,
 * or typed): a hidden entry would be dropped silently.
 */
function obserwatorOffered(store, sources) {
  const obserwator = (sources ?? []).find((source) => source.producer === "obserwator");
  const held = [
    store.original?.obserwator,
    store.original?.obserwator_data,
    store.obserwator,
    store.obserwator_data,
  ].some((path) => path?.trim());
  return obserwator?.status === "available" || held;
}

/**
 * Problems of the draft's stores before a save, by draft key and field. `taken` is the
 * default store, not in the draft: its id is taken too.
 */
function storeErrors(stores, sources, taken = null) {
  const errors = {};
  const ids = new Set(taken ? [taken.id] : []);
  for (const store of stores) {
    const found = {};
    const id = store.id.trim();
    if (!store.name.trim()) found.name = L.store.name_required;
    const directories = [store.kartograf, store.obserwator, store.obserwator_data];
    if (!directories.some((path) => path.trim())) {
      const either = obserwatorOffered(store, sources);
      found.kartograf = either ? L.store.directory_required : L.store.kartograf_required;
    }
    if (!STORE_ID.test(id)) found.id = L.store.id_invalid;
    else if (ids.has(id)) found.id = t(L.store.id_duplicate, { id });
    ids.add(id);
    if (Object.keys(found).length) errors[store.key] = found;
  }
  return errors;
}

/** Why a preview cache limit cannot be saved, or `null`. */
function limitError(value) {
  const text = value.trim();
  const number = Number(text);
  const valid = /^\d+$/.test(text) && number >= LIMIT_GB.min && number <= LIMIT_GB.max;
  return valid ? null : L.previews.limit_invalid;
}

/** Bytes of the preview cache in its own unit: GB and MB of 1024³ and 1024² bytes. */
function cacheSize(bytes) {
  if (bytes >= GIB / 10) return `${CACHE_SIZE.format(bytes / GIB)} GB`;
  return `${CACHE_SIZE.format(bytes / MIB)} MB`;
}

/**
 * Problems of `PUT /settings` by the draft entry and field they concern: the message of a
 * problem, followed by its hint when the producer gave one (the command that fixes it).
 */
function problemFields(problem, draft, projectKeys) {
  const fields = { stores: {}, projects: {}, preview: null, general: [] };
  for (const item of problem.details?.problems ?? []) {
    const match = FIELD.exec(item.field ?? "");
    const index = match ? Number(match[2]) : -1;
    const text = item.hint ? `${item.message} — ${item.hint}` : item.message;
    if (match?.[1] === "stores" && draft.stores[index]) {
      const name = STORE_FIELDS.has(match[3]) ? match[3] : "kartograf";
      const entry = (fields.stores[draft.stores[index].key] ??= {});
      entry[name] = entry[name] ? `${entry[name]} ${text}` : text;
    } else if (match?.[1] === "project_dirs" && projectKeys[index] !== undefined) {
      fields.projects[projectKeys[index]] = text;
    } else if (item.field === "preview_cache_limit_gb") {
      fields.preview = text;
    } else {
      fields.general.push(text);
    }
  }
  return fields;
}

/** A store id from its name: „Zespół Kraków” → `zespol-krakow`. */
function slug(name) {
  return name
    .toLowerCase()
    .replaceAll("ł", "l")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9_-]+/g, "-")
    .replace(/^[-_]+|-+$/g, "")
    .slice(0, 32);
}
