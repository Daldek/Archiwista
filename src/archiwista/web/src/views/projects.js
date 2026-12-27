/**
 * The Projects view (docs/SPEC.md UC-06, 6.5 g; A-ADR-049): the
 * projects found in the project directories that the session sees — as the
 * API filters them, nothing filtered here — each a directory with
 * Archiwista's file `archiwista-project.json`: its name and description, the
 * store of each producer whose versions it pins, its groups of pinned
 * versions with how many are sets in the making, the missing ones, and an
 * invalid or newer file. „Nowy projekt…”: every person creates a project in
 * a project directory of the settings (its directory, name, description and
 * area; Archiwista writes the file) and owns it.
 *
 * The chosen project (`?view=projects&project=<id>`) is in the side panel:
 * its directory to copy, the store of each producer with its match or that
 * it matches no configured one, its area with the state of the area file,
 * links to its map and filtered catalog, and the store's file counts there;
 * when and by whom it was created, its problems, and its groups („Zestawy”)
 * in the file's order — each with where its versions came from (a plan's
 * command lines, the first three and „i N więcej”, and the requests that
 * chose versions from the store, in words), its state (open, „w budowie”,
 * or closed with when, by whom and the start of its digest to copy; a
 * digest the pins no longer match is warned), its jobs and its pins with
 * their state, the state of their command (D5) and what the last job found,
 * leading to their file cards. For a session that may change the project:
 * „Zamknij zestaw” of an open set (disabled with its reasons; a refusal
 * shows at the set), „Otwórz do edycji” of a closed one, „Odepnij” at a pin
 * and „Usuń polecenie” at a call of an open set, and „Usuń zestaw”, each
 * change but closing after a question; „Nowy zestaw w budowie…” makes an
 * empty set in the making. A download that ends reads the card again.
 * „Zmień…” changes the name, the
 * description, the area and the store of a producer; „Udostępnij…” opens the
 * sharing screen (views/sharing.js): who sees the project, its owner and its
 * data folder; „Usuń projekt…” removes the project from Archiwista, never its
 * data, after a dialog naming what goes and what stays and the project's name
 * typed, and returns to the list with a notice. The three are the owner's or
 * an administrator's (`project_write`); otherwise they are disabled with the
 * reason. The
 * project's „Weryfikuj” and „Sprawdź aktualizacje” and each group's „Sprawdź
 * aktualizacje” are its jobs (views/project-jobs.js); each group's „Przepnij”
 * and „Przywróć brakujące” open the set's plan window (views/project-plan.js),
 * which checks the set first and starts the job once its plan is confirmed.
 * Each is disabled with its reason; the card lists the reasons in force once.
 * Beside the
 * groups, „Dane własne” (SPEC 4.7.1): the project's data folder with its
 * state, files, sizes and problems, each file with its change since its last
 * snapshot leading to its card (views/own.js), „Odśwież” (an `own_scan` of
 * the folder, followed to its end; after the sharing screen changed the
 * folder, the scan the server started) and „Pokaż na mapie” (the project's
 * map: its own data and pinned versions). Between them „Eksport”, the
 * project's exports with „Eksportuj…” (views/project-exports.js). Last
 * „Aktywność”: what was done to the project and its jobs, from the action log
 * (views/project-activity.js).
 *
 * At the foot of the list, the view's one strip of the providers' lines
 * (provider-lines.js, A-ADR-055): those of the data the listed projects and
 * the chosen one pin, as their answers give them; none without such data.
 */

import {
  addProjectGroup,
  CARD_PINS,
  closeGroup,
  createProject,
  deleteProject,
  formatCommand,
  getProject,
  listJobs,
  listOwnFiles,
  listProjects,
  listSlots,
  removeGroupCall,
  removeProjectGroup,
  reopenGroup,
  setProjectArea,
  setProjectStore,
  startProjectScan,
  unpinGroupPins,
  updateProject,
  uploadArea,
} from "../api.js";
import { useApp } from "../context.js";
import { useDownloadEnd } from "../downloads.js";
import { count, int, size, stamp } from "../format.js";
import { useAction, useResource } from "../hooks.js";
import { T, t } from "../labels/index.js";
import { pins as PIN } from "../labels/pins.js";
import { previews as P } from "../labels/previews.js";
import { projectJobs as JL } from "../labels/project-jobs.js";
import { projects as L } from "../labels/projects.js";
import { ChangeBadge, OwnCardLink, ownName, PROJECT_PARAM, StateBadge } from "../map/own.js";
import { ViewLayout } from "../panels.js";
import { useProductNames } from "../product-names.js";
import { projectFolders } from "../project-folders.js";
import { SourcesStrip, useProviderLines } from "../provider-lines.js";
import { Link, setParams } from "../router.js";
import {
  CopyButton,
  html,
  Icon,
  Modal,
  ProblemView,
  Seg,
  Spinner,
  Tech,
  useEffect,
  useId,
  useState,
} from "../ui.js";
import {
  actorName,
  Badge,
  FileLink,
  IssueList,
  JobStatus,
  loadCardStyles,
  pathToCopy,
  pinStateName,
  ServerPath,
  StaleNote,
  storeName,
  useJob,
} from "./cards.js";
import { FieldNote, MAX_GROUP_NAME, pinRefusalField } from "./pin-dialog.js";
import { ProjectActivity } from "./project-activity.js";
import { ProjectExports } from "./project-exports.js";
import { ProjectPlan } from "./project-plan.js";
import {
  AskMany,
  closeReasons,
  groupJobReason,
  JobButton,
  PinCommand,
  PinMark,
  projectJob,
  projectJobSummary,
  ReasonList,
  reason,
  reasonId,
  useProjectJobs,
} from "./project-jobs.js";
import { useGroupPins } from "./group-pins.js";
import { SharingDialog } from "./sharing.js";

await loadCardStyles();

const ALL = "";
// Own files of one page of the group (the API's largest).
const OWN_PAGE = 200;
const FOLDER_LEVEL = { ok: "ok", missing: "bad", unreadable: "bad", invalid: "bad" };
const AREA_LEVEL = { ok: "ok", missing: "bad", changed: "warn", invalid: "bad" };
// The command lines of a plan group shown before „i N więcej”.
const SHOWN_CALLS = 3;
// The characters of a closed set's digest shown; the title holds all of it.
const DIGEST_SHOWN = 12;
// The pins „Usuń polecenie” names before „i N więcej”.
const SHOWN_PINS = 10;
// The problems of a pin (`missing_pins` counts them).
const PIN_PROBLEMS = new Set(["missing_pin", "pin_sha256_mismatch"]);

/**
 * The Projects view (route `projects`).
 *
 * @param {{route: import("../router.js").Route}} props - Parameters:
 *   `project` (the chosen project's id), `store` (only projects of a store).
 */
export default function ProjectsView({ route }) {
  const chosen = route.params.project || null;
  const store = route.params.store || null;
  // What „Usuń projekt…” said after it removed the chosen project, until
  // another one is chosen.
  const [notice, setNotice] = useState(null);
  useEffect(() => {
    if (chosen) setNotice(null);
  }, [chosen]);
  const list = useResource(
    (signal) => listProjects(store ? { store } : {}, { signal }),
    [store],
  );
  const deleted = (name) => {
    setNotice(t(L.remove.done, { name }));
    setParams({ project: null });
    list.reload();
  };
  const panel = {
    label: L.panel,
    open: chosen !== null,
    onClose: () => setParams({ project: null }),
    content: chosen
      ? html`<${ProjectCard} key=${chosen} id=${chosen} onChanged=${list.reload}
          onDeleted=${deleted} />`
      : null,
  };
  return html`<${ViewLayout} id="projects" right=${panel}>
    <${ProjectList} list=${list} chosen=${chosen} store=${store} route=${route} notice=${notice} />
  </${ViewLayout}>`;
}

function ProjectList({ list, chosen, store, route, notice }) {
  const { health, settings } = useApp();
  const id = useId();
  const [creating, setCreating] = useState(false);
  const stores = health?.stores ?? [];
  const items = list.data?.items ?? [];
  useProviderLines(list.data);
  const pick = (project) => setParams({ project });
  const createWhy = settings && !settings.project_dirs?.length ? L.create.no_dirs : null;
  return html`<div class="center-bar">
      <h1 class="view-title">${L.title}</h1>
      ${list.data ? html`<span class="faint">${count(items.length, L.count)}</span>` : null}
      ${stores.length > 1
        ? html`<div class="filter-group">
            <span class="filter-label">${L.store_filter}</span>
            <${Seg} small label=${L.store_filter} value=${store ?? ALL}
              onChange=${(value) => setParams({ store: value || null, project: null })}
              options=${[
                { value: ALL, label: L.all_stores },
                ...stores.map((item) => ({ value: item.store, label: item.name })),
              ]} />
          </div>`
        : null}
      <div class="pc-new-open">
        <button type="button" class="btn sm" disabled=${createWhy !== null || creating}
          title=${createWhy ?? L.create.open_title}
          aria-describedby=${createWhy ? `${id}-why` : null}
          onClick=${() => setCreating(true)}><${Icon} name="plus" size=${14} />${L.create.open}</button>
        ${createWhy
          ? html`<span class="faint pc-why-inline" id=${`${id}-why`}>${createWhy}</span>`
          : null}
      </div>
    </div>
    <div class="cards-scroll">
      ${notice
        ? html`<p class="pc-done" role="status"><${Icon} name="check" size=${15} /><span>${notice}</span></p>`
        : null}
      ${creating
        ? html`<${NewProject} onClose=${() => setCreating(false)}
            onCreated=${(card) => {
              setCreating(false);
              list.reload();
              pick(card.project);
            }} />`
        : null}
      ${list.error ? html`<${ProblemView} problem=${list.error.problem} />` : null}
      ${list.data ? html`<${StaleNote} stores=${list.data.stale_stores} />` : null}
      ${!list.data && !list.error ? html`<${Spinner} />` : null}
      ${list.data && !items.length
        ? html`<div class="cards-empty">
            <p>${L.empty}</p>
            <p class="hint">${L.empty_hint}</p>
            <${Link} class="btn sm" view="setup" params=${{ step: "projects" }}>${L.settings}</${Link}>
          </div>`
        : null}
      ${items.length
        ? html`<div class="table-wrap">
            <table class="projects-table">
              <thead><tr>
                <th scope="col">${L.columns.name}</th>
                <th scope="col">${L.columns.stores}</th>
                <th scope="col" class="num">${L.columns.groups}</th>
                <th scope="col" class="num">${L.columns.pins}</th>
                <th scope="col" class="num">${L.columns.missing_pins}</th>
                <th scope="col">${L.columns.scanned_at}</th>
              </tr></thead>
              <tbody>
                ${items.map(
                  (item) => html`<tr key=${item.project}
                    class=${item.project === chosen ? "sel" : ""}
                    onClick=${(event) => {
                      if (!event.target.closest("a, button")) pick(item.project);
                    }}>
                    <td>
                      <${Link} view="projects" params=${{ ...route.params, project: item.project }}
                        class="row-link" aria-current=${item.project === chosen ? "true" : null}>
                        ${item.name}</${Link}>
                      ${item.project !== item.name
                        ? html` <span class="faint mono">${item.project}</span>`
                        : null}
                      ${item.description
                        ? html`<p class="faint pc-row-description">${item.description}</p>`
                        : null}
                      ${item.problem
                        ? html`<p class="row-problem"><${Icon} name="alert" size=${13} />
                            <span>${fileProblem(item.problem)}</span></p>`
                        : null}
                    </td>
                    <td><${StoreLines} stores=${item.stores} /></td>
                    <td class="num tabular">${int(item.groups)}
                      ${item.open_groups > 0
                        ? html`<span class="faint pc-open-count">
                            ${t(L.columns.open_groups, { count: int(item.open_groups) })}</span>`
                        : null}</td>
                    <td class="num tabular">${int(item.pins)}</td>
                    <td class=${item.missing_pins ? "num tabular bad-text" : "num tabular"}>
                      ${int(item.missing_pins)}</td>
                    <td class="nw">${stamp(item.scanned_at)}</td>
                  </tr>`,
                )}
              </tbody>
            </table>
          </div>`
        : null}
    </div>
    <${SourcesStrip} />`;
}

/** The text of a project file that is not used: invalid, or of a newer format. */
function fileProblem(problem) {
  return L.file_problem[problem] ?? problem;
}

/**
 * The store of each producer of a project: the configured store its root
 * matches, or that it matches none (with the root the file writes; a file that
 * names none means this computer's store, the default one: ADR-066).
 *
 * @param {{stores: import("../types.js").ProjectStore[]}} props
 */
function StoreLines({ stores }) {
  const { health } = useApp();
  if (!stores.length) return html`<span class="faint">${T.common.empty}</span>`;
  return stores.map(
    (item) => html`<div key=${item.producer}>
      <span class="faint mono">${item.producer}:</span>${" "}
      <${Tech} value=${[
        ["producer", item.producer],
        ["root", item.root ?? "–"],
        ["store", item.store ?? "–"],
      ]}>
        ${item.store
          ? storeName(health, item.store)
          : html`<span class="warn-text">${L.unknown_store}</span>`}
      </${Tech}>
    </div>`,
  );
}

/** The first value of a new project's directory: the first project directory of the settings. */
function initialPath(dirs) {
  return dirs.length ? `${dirs[0]}/` : "";
}

/**
 * Keep the area of a chosen geometry file (`POST /areas`), `null` without one.
 *
 * @param {File|null} file
 * @returns {Promise<string|null>} The area's id.
 */
async function keptArea(file) {
  if (!file) return null;
  const area = await uploadArea(file, { name: file.name });
  return area.id;
}

/**
 * „Nowy projekt”: the project's directory in a project directory of the
 * settings, its name, description and area (a geometry file kept as an area
 * first); Archiwista writes the project file (`POST /projects`).
 *
 * @param {{onClose: () => void,
 *   onCreated: (card: import("../types.js").ProjectCard) => void}} props
 */
function NewProject({ onClose, onCreated }) {
  const { settings } = useApp();
  const id = useId();
  const dirs = settings?.project_dirs ?? [];
  const [form, setForm] = useState({ path: initialPath(dirs), name: "", description: "", area: null });
  const [saving, setSaving] = useState(false);
  const [refusal, setRefusal] = useState(null);
  const ready = form.path.trim() !== "" && !saving;
  const change = (patch) => {
    setForm((now) => ({ ...now, ...patch }));
    setRefusal(null);
  };
  const submit = async (event) => {
    event.preventDefault();
    if (!ready) return;
    setSaving(true);
    setRefusal(null);
    let stage = "area";
    try {
      const areaId = await keptArea(form.area);
      stage = "create";
      const body = { path: form.path.trim() };
      if (form.name.trim()) body.name = form.name.trim();
      if (form.description.trim()) body.description = form.description.trim();
      if (areaId) body.area_id = areaId;
      onCreated(await createProject(body));
    } catch (error) {
      if (!error.problem) throw error;
      const option = error.problem.details?.option ?? null;
      const field = stage === "area" ? "area" : option === "path" ? "path" : null;
      setRefusal({ problem: error.problem, field });
    } finally {
      setSaving(false);
    }
  };
  const at = (field) => (refusal?.field === field ? refusal.problem : null);
  return html`<form class="pc-form pc-new" aria-labelledby=${`${id}-title`} onSubmit=${submit}>
    <h2 class="section-title" id=${`${id}-title`}>${L.create.title}</h2>
    <div class=${`field${at("path") ? " invalid" : ""}`}>
      <label for=${`${id}-path`}>${L.create.path}</label>
      <input id=${`${id}-path`} class="mono" value=${form.path} autocomplete="off" spellcheck="false"
        aria-invalid=${at("path") ? "true" : null} aria-describedby=${`${id}-path-note`}
        onInput=${(event) => change({ path: event.currentTarget.value })} />
      ${at("path")
        ? html`<span class="field-error" id=${`${id}-path-note`} role="alert">${at("path").detail}</span>`
        : html`<span class="field-hint" id=${`${id}-path-note`}>
            ${t(L.create.path_hint, { dirs: dirs.join(", ") || "–" })}</span>`}
    </div>
    <${TextFields} id=${id} form=${form} onChange=${change} nameHint=${L.create.name_hint} />
    <${AreaField} id=${id} file=${form.area} problem=${at("area")} layout="en"
      onChange=${(area) => change({ area })} />
    ${refusal && refusal.field === null ? html`<${ProblemView} problem=${refusal.problem} compact />` : null}
    <div class="pc-form-actions">
      <button type="submit" class="btn sm primary" disabled=${!ready}>
        ${saving
          ? html`<span class="spinner" aria-hidden="true"></span>`
          : html`<${Icon} name="plus" size=${14} />`}
        ${L.create.submit}</button>
      <button type="button" class="btn sm ghost" disabled=${saving} onClick=${onClose}>
        ${L.create.cancel}</button>
    </div>
  </form>`;
}

/** The name and the description of a project's form. */
function TextFields({ id, form, onChange, nameHint }) {
  return html`<div class="pc-form-row">
      <div class="field">
        <label for=${`${id}-name`}>${L.form.name}</label>
        <input id=${`${id}-name`} value=${form.name} autocomplete="off"
          aria-describedby=${`${id}-name-note`}
          onInput=${(event) => onChange({ name: event.currentTarget.value })} />
        <span class="field-hint" id=${`${id}-name-note`}>${nameHint}</span>
      </div>
    </div>
    <div class="field">
      <label for=${`${id}-description`}>${L.form.description}</label>
      <textarea id=${`${id}-description`} class="pc-description" rows="2" value=${form.description}
        onInput=${(event) => onChange({ description: event.currentTarget.value })}></textarea>
    </div>`;
}

/**
 * A geometry file to keep as the project's area, with the server's refusal of it;
 * the hint names the area folder of the project's `layout` (`en` for a new one).
 */
function AreaField({ id, file, problem, layout, label = L.form.area, onChange }) {
  return html`<div class=${`field${problem ? " invalid" : ""}`}>
    <label for=${`${id}-area`}>${label}</label>
    <input id=${`${id}-area`} type="file" accept=".geojson,.json,.gpkg,.zip"
      aria-invalid=${problem ? "true" : null} aria-describedby=${`${id}-area-note`}
      onChange=${(event) => onChange(event.currentTarget.files?.[0] ?? null)} />
    ${problem
      ? html`<span class="field-error" id=${`${id}-area-note`} role="alert">${problem.detail}</span>`
      : html`<span class="field-hint" id=${`${id}-area-note`}>
          ${file ? file.name : t(L.form.area_hint, projectFolders(layout))}</span>`}
  </div>`;
}

/**
 * The producers whose store a project may name: those of its file and the
 * available ones with a directory in some configured store.
 */
function storeProducers(card, health) {
  const stores = health?.stores ?? [];
  const names = card.stores.map((item) => item.producer);
  for (const source of health?.sources ?? []) {
    const held = stores.some((item) => item.producers.includes(source.producer));
    if (source.status === "available" && held && !names.includes(source.producer)) {
      names.push(source.producer);
    }
  }
  return names;
}

/**
 * „Zmień projekt”: its name, description, area (a new geometry file, or none)
 * and the store of each producer; each change goes by its own route
 * (`PATCH /projects/{project}`, `PUT …/area`, `PUT …/stores/{producer}`) and
 * the first refusal stops the rest.
 *
 * @param {{card: import("../types.js").ProjectCard, onClose: () => void,
 *   onSaved: () => void, onChanged: () => void}} props - `onChanged`: some
 *   change was written before a refusal.
 */
function EditProject({ card, onClose, onSaved, onChanged }) {
  const { health } = useApp();
  const id = useId();
  const producers = storeProducers(card, health);
  const current = Object.fromEntries(card.stores.map((item) => [item.producer, item.store]));
  const [form, setForm] = useState({
    name: card.name,
    description: card.description,
    area: null,
    clearArea: false,
    stores: Object.fromEntries(producers.map((name) => [name, current[name] ?? ""])),
  });
  const [saving, setSaving] = useState(false);
  const [refusal, setRefusal] = useState(null);
  const change = (patch) => {
    setForm((now) => ({ ...now, ...patch }));
    setRefusal(null);
  };
  const text = {};
  if (form.name.trim() && form.name.trim() !== card.name) text.name = form.name.trim();
  if (form.description.trim() !== card.description) text.description = form.description.trim();
  const stores = producers.filter((name) => form.stores[name] && form.stores[name] !== current[name]);
  const changes = Object.keys(text).length + stores.length + (form.area || form.clearArea ? 1 : 0);
  const ready = changes > 0 && !saving;
  const submit = async (event) => {
    event.preventDefault();
    if (!ready) return;
    setSaving(true);
    setRefusal(null);
    let written = false;
    let field = null;
    try {
      if (Object.keys(text).length) {
        await updateProject(card.project, text);
        written = true;
      }
      if (form.area) {
        field = "area";
        const areaId = await keptArea(form.area);
        field = null;
        await setProjectArea(card.project, areaId);
        written = true;
      } else if (form.clearArea) {
        await setProjectArea(card.project, null);
        written = true;
      }
      for (const producer of stores) {
        field = `store-${producer}`;
        await setProjectStore(card.project, producer, form.stores[producer]);
        written = true;
      }
      onSaved();
    } catch (error) {
      if (!error.problem) throw error;
      setRefusal({ problem: error.problem, field });
      if (written) onChanged();
    } finally {
      setSaving(false);
    }
  };
  const at = (name) => (refusal?.field === name ? refusal.problem : null);
  return html`<form class="pc-form" aria-labelledby=${`${id}-title`} onSubmit=${submit}>
    <h3 class="section-title" id=${`${id}-title`}>${L.edit.title}</h3>
    <${TextFields} id=${id} form=${form} onChange=${change} nameHint=${L.edit.name_hint} />
    <${AreaField} id=${id} file=${form.area} problem=${at("area")} layout=${card.layout}
      label=${card.area ? L.edit.area_new : L.form.area}
      onChange=${(area) => change({ area, clearArea: false })} />
    ${card.area
      ? html`<label class="check-field">
          <input type="checkbox" checked=${form.clearArea} disabled=${form.area !== null}
            onChange=${(event) => change({ clearArea: event.currentTarget.checked })} />
          <span>${t(L.edit.area_clear, projectFolders(card.layout))}</span>
        </label>`
      : null}
    ${producers.length
      ? html`<div class="pc-form-row">${producers.map(
          (producer) => html`<${StoreField} key=${producer} id=${`${id}-store-${producer}`}
            producer=${producer} value=${form.stores[producer] ?? ""} current=${current[producer] ?? null}
            problem=${at(`store-${producer}`)}
            onChange=${(value) => change({ stores: { ...form.stores, [producer]: value } })} />`,
        )}</div>`
      : null}
    ${refusal && refusal.field === null ? html`<${ProblemView} problem=${refusal.problem} compact />` : null}
    <div class="pc-form-actions">
      <button type="submit" class="btn sm primary" disabled=${!ready}>
        ${saving
          ? html`<span class="spinner" aria-hidden="true"></span>`
          : html`<${Icon} name="check" size=${14} />`}
        ${L.edit.submit}</button>
      <button type="button" class="btn sm ghost" disabled=${saving} onClick=${onClose}>
        ${L.edit.cancel}</button>
    </div>
  </form>`;
}

/**
 * The store of one producer's pins: a configured store with the producer's
 * directory; „—” only while the project names none that matches.
 */
function StoreField({ id, producer, value, current, problem, onChange }) {
  const { health } = useApp();
  const choices = (health?.stores ?? []).filter((item) => item.producers.includes(producer));
  return html`<div class=${`field${problem ? " invalid" : ""}`}>
    <label for=${id}>${t(L.edit.store, { producer })}</label>
    <select id=${id} value=${value} aria-invalid=${problem ? "true" : null}
      aria-describedby=${`${id}-note`} onChange=${(event) => onChange(event.currentTarget.value)}>
      ${current ? null : html`<option value="">${L.edit.store_none}</option>`}
      ${choices.map((item) => html`<option key=${item.store} value=${item.store}>${item.name}</option>`)}
    </select>
    ${problem
      ? html`<span class="field-error" id=${`${id}-note`} role="alert">${problem.detail}</span>`
      : html`<span class="field-hint" id=${`${id}-note`}>${L.edit.store_hint}</span>`}
  </div>`;
}

function ProjectCard({ id, onChanged, onDeleted }) {
  const cardId = useId();
  const resource = useResource((signal) => getProject(id, { pins: CARD_PINS, signal }), [id]);
  const [editing, setEditing] = useState(false);
  const [done, setDone] = useState(null);
  const [sharing, setSharing] = useState(false);
  const [removing, setRemoving] = useState(false);
  // Each change of the data folder on the sharing screen: „Dane własne” reads
  // the folder again and follows the scan the server started.
  const [folderRound, setFolderRound] = useState(0);
  // A change read again: the card and the project's waiting and running jobs.
  const changed = () => {
    resource.reload();
    jobs.reload();
    onChanged();
  };
  const jobs = useProjectJobs(id, changed);
  // A download may have pinned into the project, or no longer writes into a set.
  useDownloadEnd(changed);
  useProviderLines(resource.data);
  const { data: card, error } = resource;
  if (!card) {
    if (!error) return html`<${Spinner} />`;
    return error.status === 404
      ? html`<p class="hint warn">${t(L.not_found, { project: id })}</p>`
      : html`<${ProblemView} problem=${error.problem} />`;
  }
  const why = card.project_write ? null : reason("write");
  const whyId = `${cardId}-why`;
  const context = jobs.contextOf(card);
  const verify = projectJob("verify", context);
  const check = projectJob("check", context);
  const groupReasons = card.groups.flatMap((group) => [
    ...["check", "repin", "restore"].map((kind) => groupJobReason(kind, group, context)),
    ...(card.project_write && group.state === "open" ? closeReasons(group, context) : []),
  ]);
  return html`<article class="project-card" aria-labelledby="project-card-title">
    <h2 class="pc-title" id="project-card-title">
      <${Tech} value=${[["project", card.project], ["path", card.path.local]]}>${card.name}</${Tech}>
    </h2>
    ${card.description ? html`<p class="pc-description-text">${card.description}</p>` : null}
    <${StaleNote} stores=${card.stale_stores} />
    <${ProjectFacts} card=${card} />
    <div class="pc-actions" role="group" aria-label=${L.actions.label}>
      <${ActionButton} icon="settings" label=${L.edit.open} title=${L.edit.open_title}
        why=${why} off=${editing} base=${whyId}
        onClick=${() => {
          setDone(null);
          setEditing(true);
        }} />
      <${ActionButton} icon="users" label=${L.actions.share} title=${L.actions.share_title}
        why=${why} base=${whyId} onClick=${() => setSharing(true)} />
      <${ActionButton} icon="trash" label=${L.remove.open} title=${L.remove.open_title}
        why=${why} off=${removing} base=${whyId} onClick=${() => setRemoving(true)} />
      <${JobButton} icon="check" label=${JL.verify} title=${JL.verify_title} why=${verify.why}
        base=${whyId} onClick=${() => jobs.start("verify")} />
      <${JobButton} icon="search" label=${JL.check}
        title=${check.groups
          ? t(JL.check_some_title, { groups: check.groups.join(", ") })
          : JL.check_title}
        why=${check.why} base=${whyId} onClick=${() => jobs.start("check", check.groups)} />
    </div>
    <${ReasonList} base=${whyId} reasons=${[why, verify.why, check.why, ...groupReasons]} />
    ${jobs.job.kind === "project_export"
      ? null
      : html`<${JobStatus} job=${jobs.job}
          summary=${(events) => projectJobSummary(events, jobs.job.kind)} />`}
    ${jobs.askMany ? html`<${AskMany} onAsk=${jobs.askMany} />` : null}
    ${editing
      ? html`<${EditProject} card=${card} onClose=${() => setEditing(false)}
          onChanged=${changed}
          onSaved=${() => {
            setEditing(false);
            setDone(L.edit.saved);
            changed();
          }} />`
      : null}
    ${done
      ? html`<p class="pc-done" role="status"><${Icon} name="check" size=${15} /><span>${done}</span></p>`
      : null}
    ${card.problems.length
      ? html`<section class="det-sec">
          <h3 class="section-title">${count(problemCount(card), T.common.units.problems)}</h3>
          <${IssueList} issues=${card.problems} total=${problemCount(card)}
            currentProject=${card.project} />
        </section>`
      : null}
    <${Groups} card=${card} jobs=${jobs} context=${context} why=${why} base=${whyId}
      onChanged=${changed} />
    <${ProjectExports} card=${card} jobs=${jobs}>
      <${OwnData} key=${card.project} project=${card.project} round=${folderRound} />
      <${ProjectActivity} card=${card} />
    </${ProjectExports}>
    ${sharing
      ? html`<${SharingDialog} project=${card.project} name=${card.name} layout=${card.layout}
          onChanged=${(what) => {
            if (what === "folder") {
              setFolderRound((n) => n + 1);
            } else {
              changed();
            }
          }}
          onClose=${() => setSharing(false)} />`
      : null}
    ${removing
      ? html`<${RemoveProject} card=${card} onClose=${() => setRemoving(false)}
          onDeleted=${() => onDeleted(card.name)} />`
      : null}
  </article>`;
}

/** A project's problems: its own and every pin's, of which the card lists the first. */
function problemCount(card) {
  const own = card.problems.filter((item) => !PIN_PROBLEMS.has(item.code));
  return own.length + card.missing_pins;
}

/** The project's directory, stores, area, creation and reading of its file. */
function ProjectFacts({ card }) {
  const { first, server } = pathToCopy(card.path);
  return html`<dl class="kv">
    <dt>${L.card.path}</dt>
    <dd class="pc-path">
      <code class="path">${first}</code>
      <${CopyButton} text=${first} label=${L.card.copy_path} />
      <${ServerPath} path=${server} />
    </dd>
    <dt>${L.card.stores}</dt>
    <dd>${card.stores.length
      ? html`<${StoreLines} stores=${card.stores} />`
      : html`<span class="faint">${L.card.no_stores}</span>`}</dd>
    <dt>${L.card.area}</dt>
    <dd><${AreaValue} area=${card.area} /></dd>
    ${card.created_at
      ? html`<dt>${L.card.created}</dt>
          <dd>${t(L.card.created_value, { at: stamp(card.created_at), by: card.created_by ?? "–" })}</dd>`
      : null}
    <dt>${L.card.scanned_at}</dt><dd>${stamp(card.scanned_at)}</dd>
    ${card.missing_pins
      ? html`<dt>${L.card.missing_pins}</dt><dd class="bad-text tabular">${int(card.missing_pins)}</dd>`
      : null}
  </dl>`;
}

/** A project's area: its file's state, links and holdings in the store. */
function AreaValue({ area }) {
  if (!area) return html`<span class="faint">${L.card.no_area}</span>`;
  const state = area.state ?? "unread";
  return html`<span class="pc-area">
    <${Badge} level=${AREA_LEVEL[state] ?? "plain"}>
      <${Tech} value=${[["path", area.path], ["sha256", area.sha256], ["state", state]]}>
        ${L.card.area_states[state] ?? state}</${Tech}>
    </${Badge}>
    <code class="path">${area.path}</code>
    ${area.state === "ok" && area.area_id
      ? html`<${Link} class="btn ghost sm" view="map" params=${{ area_id: area.area_id }}
          title=${L.card.area_on_map_title}>
          <${Icon} name="map" size=${13} />${L.card.area_on_map}</${Link}>
          <${Link} class="btn ghost sm" view="catalog" params=${{ area_id: area.area_id }}>
            ${L.card.area_catalog}</${Link}>
          <${AreaHoldings} areaId=${area.area_id} />`
      : null}
  </span>`;
}

/**
 * Count all files intersecting the area, independently of the project's pins.
 * The numbers come after the card, whose buttons stand below: until then the
 * line has its words and height, so that no button moves under a press.
 */
function AreaHoldings({ areaId }) {
  const slots = useResource(
    (signal) => listSlots({ area_id: areaId, limit: 1 }, { signal }),
    [areaId],
  );
  if (slots.error) return html`<${ProblemView} problem=${slots.error.problem} compact />`;
  const groups = slots.data?.groups;
  const files = (n) => (groups ? count(n, T.common.units.files) : `… ${T.common.units.files[2]}`);
  return html`<span class="pc-area-holdings" aria-busy=${groups ? null : "true"}>${t(L.card.area_files, {
    footprint: files(groups?.footprint),
    country: files(groups?.country),
  })}</span>`;
}

/**
 * „Zmień…”, „Udostępnij…” or „Usuń projekt…”: disabled with its reason
 * (`why`, an entry of the card's list) or while its form is open (`off`).
 */
function ActionButton({ icon, label, title, why, off = false, base, onClick }) {
  return html`<button type="button" class="btn sm" disabled=${why !== null || off}
    title=${why ? why.text : title} aria-describedby=${why ? reasonId(base, why) : null}
    onClick=${onClick}>
    <${Icon} name=${icon} size=${14} />${label}</button>`;
}

/**
 * „Usuń projekt”: what goes (the project file, the area files, the exports)
 * and what stays (the own data, any other file, the versions in the store),
 * each folder by the project's own name (its `layout`), asked first; the
 * button waits for the project's name typed as it is. A refusal (a job of
 * the project, a newer file, a lock) shows in the dialog.
 *
 * @param {{card: import("../types.js").ProjectCard, onClose: () => void,
 *   onDeleted: () => void}} props
 */
function RemoveProject({ card, onClose, onDeleted }) {
  const id = useId();
  const action = useAction();
  const [typed, setTyped] = useState("");
  const ready = typed.trim() === card.name && !action.busy;
  const confirm = (event) => {
    event.preventDefault();
    if (!ready) return;
    action.run(() => deleteProject(card.project)).then((answer) => {
      if (answer) onDeleted();
    });
  };
  const title = t(L.remove.title, { name: card.name });
  const folders = projectFolders(card.layout);
  const lines = (texts) => texts.map((line) => t(line, folders));
  return html`<${Modal} label=${title} onClose=${onClose}>
    <form class="pc-remove" onSubmit=${confirm}>
      <h2>${title}</h2>
      <p>${t(L.remove.intro, { path: pathToCopy(card.path).first })}</p>
      <ul>${lines(L.remove.removed).map((line) => html`<li key=${line}>${line}</li>`)}</ul>
      <p>${L.remove.kept_intro}</p>
      <ul>${lines(L.remove.kept).map((line) => html`<li key=${line}>${line}</li>`)}</ul>
      <p class="hint">${L.remove.empty_dir} ${L.remove.access}</p>
      <div class="field">
        <label for=${`${id}-name`}>${t(L.remove.name, { name: card.name })}</label>
        <input id=${`${id}-name`} type="text" autocomplete="off" spellcheck="false"
          value=${typed} onInput=${(event) => setTyped(event.currentTarget.value)} />
      </div>
      ${action.problem ? html`<${ProblemView} problem=${action.problem} compact />` : null}
      <div class="modal-actions">
        <button type="button" class="btn" disabled=${action.busy} onClick=${onClose}>
          ${L.remove.cancel}</button>
        <button type="submit" class="btn danger" disabled=${!ready}>
          <${Icon} name="trash" size=${14} />${L.remove.submit}</button>
      </div>
    </form>
  </${Modal}>`;
}

/**
 * The groups of pinned versions („zestawy”) in the file's order (`Group`).
 * For a session that may change the project: „Zamknij zestaw” of an open
 * set (the server's refusal shows at the set), „Otwórz do edycji” of a
 * closed one, „Odepnij” at each pin and „Usuń polecenie” at each call of an
 * open set, and „Usuń zestaw”, each change but closing after a question;
 * „Nowy zestaw w budowie…” (disabled with `why` for another session) makes
 * an empty set in the making.
 */
function Groups({ card, jobs, context, why, base, onChanged }) {
  const [asking, setAsking] = useState(null);
  const [drafting, setDrafting] = useState(false);
  const [done, setDone] = useState(null);
  // „Zamknij zestaw”: the set it closes now or closed last, its refusal shown there.
  const closing = useAction();
  const [closed, setClosed] = useState(null);
  const write = card.project_write;
  const ask = (question) => {
    setDone(null);
    setAsking(question);
  };
  const finish = (text) => {
    setAsking(null);
    setDrafting(false);
    setClosed(null);
    setDone(text);
    onChanged();
  };
  const close = (group) => {
    setDone(null);
    setClosed(group.name);
    closing.run(() => closeGroup(card.project, group.name)).then((answer) => {
      // Refused: the card and the project's jobs are read again, the refusal stays.
      if (answer) finish(t(PIN.closed, { group: group.name }));
      else onChanged();
    });
  };
  return html`<section class="det-sec" aria-labelledby="pc-groups-title">
    <div class="pc-groups-head">
      <h3 class="section-title" id="pc-groups-title">${L.card.groups}</h3>
      ${card.state === "ok"
        ? html`<${ActionButton} icon="plus" label=${PIN.draft} title=${PIN.draft_title}
            why=${why} off=${drafting} base=${base}
            onClick=${() => {
              setDone(null);
              setDrafting(true);
            }} />`
        : null}
    </div>
    ${done
      ? html`<p class="pc-done" role="status"><${Icon} name="check" size=${15} />
          <span>${done}</span></p>`
      : null}
    ${card.groups.length
      ? html`<ul class="pc-groups">
          ${card.groups.map((group) => {
            const mine = closed === group.name;
            return html`<${Group} key=${group.name} group=${group} jobs=${jobs}
              context=${context} base=${base} write=${write} ask=${ask}
              closing=${mine && closing.busy} refused=${mine ? closing.problem : null}
              onCloseSet=${() => close(group)} />`;
          })}
        </ul>`
      : html`<p class="faint">${card.state === "ok" ? L.card.no_groups : L.card.groups_unread}</p>`}
    ${asking
      ? html`<${SetQuestion} project=${card.project} asking=${asking}
          onClose=${() => setAsking(null)} onDone=${finish} />`
      : null}
    ${drafting
      ? html`<${NewDraft} project=${card.project} onClose=${() => setDrafting(false)}
          onDone=${(group) => finish(t(PIN.drafted, { group }))} />`
      : null}
  </section>`;
}

/**
 * A set: its origin, state, pin count and a digest its pins no longer match;
 * its actions (`GroupActions`) with, while it is open, the advice to verify
 * before closing; the refusal of its closing (`refused`); its command lines,
 * the requests that chose versions from the store, and its pins with what
 * the last job found at each. „Odepnij” and „Usuń polecenie” only while it
 * is open, for a session that may change the project (`write`).
 *
 * @param {{group: import("../types.js").ProjectGroup, write: boolean,
 *   ask: (question: Object<string, *>) => void, closing: boolean,
 *   refused: import("../types.js").Problem|null, onCloseSet: () => void}} props
 */
function Group({ group, jobs, context, base, write, ask, closing, refused, onCloseSet }) {
  const open = group.state === "open";
  const change = write && open;
  const { name, origin } = group;
  // An empty set in the making has no origin to tell yet.
  const { total } = group.counts;
  const told = total > 0 || origin.kind === "plan" || origin.selections?.length;
  const remove = () => ask({ kind: "remove", group: name, count: total });
  return html`<li class="pc-group">
    <div class="pc-group-head">
      <b>${name}</b>
      ${told ? html`<${Origin} origin=${origin} />` : null}
      <${SetState} group=${group} />
      <span class="faint">${count(total, L.card.pin_count)}</span>
    </div>
    ${group.digest_state === "mismatch"
      ? html`<p class="hint warn pc-set-warn" role="note"><${Icon} name="alert" size=${14} />
          <span>${L.card.digest_mismatch}</span></p>`
      : null}
    <${GroupActions} group=${group} jobs=${jobs} context=${context} base=${base}
      closing=${closing} onCloseSet=${change ? onCloseSet : null}
      onReopen=${write && !open ? () => ask({ kind: "reopen", group: name }) : null}
      onRemove=${write ? remove : null} />
    ${change && total
      ? html`<p class="faint pc-set-advice">${PIN.close_advice}</p>`
      : null}
    ${refused ? html`<${ProblemView} problem=${refused} compact />` : null}
    ${origin.kind === "plan"
      ? html`<${PlanCalls} producer=${origin.producer} calls=${origin.calls ?? []} group=${name}
          onUncall=${change ? (call) => ask(uncalling(group, call)) : null} />`
      : null}
    <${Selections} selections=${origin.selections ?? []} />
    <${PinList} project=${context.card.project} group=${group} plan=${origin.kind === "plan"}
      marks=${jobs.marks}
      onUnpin=${change ? (pin) => ask({ kind: "unpin", group: name, pin }) : null} />
  </li>`;
}

/**
 * „Usuń polecenie” of a set's call, to ask: the pins only that call pinned
 * go (`count` of them, `pins` those the card gives); `pins` is null when the set holds a pin written before the sets had
 * states, which belongs to all its calls (the server refuses, saying why).
 */
function uncalling(group, call) {
  const gone = group.counts.only_call?.[call] ?? null;
  const pins = gone === null
    ? null
    : group.pins.filter((pin) => pin.calls.length === 1 && pin.calls[0] === call);
  return { kind: "uncall", group: group.name, call, pins, count: gone };
}

/**
 * A change of a set asked first — „Odepnij” of a pin, „Usuń polecenie” with
 * the pins that go, „Usuń zestaw”, „Otwórz do edycji” — its refusal shown
 * in the question.
 */
function SetQuestion({ project, asking, onClose, onDone }) {
  const action = useAction();
  const asked = question(project, asking);
  const confirm = () =>
    action.run(asked.change).then((answer) => {
      if (answer) onDone(asked.done);
    });
  return html`<${Modal} label=${asked.yes} onClose=${onClose}>
    <h2>${asked.yes}</h2>
    <p>${asked.text}</p>
    ${asking.kind === "uncall" ? html`<${UncallPins} pins=${asking.pins} total=${asking.count} />` : null}
    ${action.problem ? html`<${ProblemView} problem=${action.problem} compact />` : null}
    <div class="modal-actions">
      <button type="button" class="btn" disabled=${action.busy} onClick=${onClose}>
        ${PIN.confirm_cancel}</button>
      <button type="button" class=${asked.danger ? "btn danger" : "btn primary"}
        disabled=${action.busy} onClick=${confirm}>
        <${Icon} name=${asked.icon} size=${14} />${asked.yes}</button>
    </div>
  </${Modal}>`;
}

/**
 * What a question of a set asks (`text`), the change it confirms (`change`),
 * its button and what the card says once it is done.
 */
function question(project, asking) {
  const { kind, group } = asking;
  if (kind === "unpin") {
    const { pin } = asking;
    const version = pin.label ?? pin.version;
    const pins = [{ producer: pin.producer, version: pin.version }];
    return {
      yes: PIN.unpin,
      icon: "trash",
      danger: true,
      text: t(PIN.unpin_question, { version, group }),
      change: () => unpinGroupPins(project, group, pins),
      done: t(PIN.unpinned, { version, group }),
    };
  }
  if (kind === "uncall") {
    const place = int(asking.call + 1);
    return {
      yes: PIN.uncall,
      icon: "trash",
      danger: true,
      text: t(PIN.uncall_question, { place, group }),
      change: () => removeGroupCall(project, group, asking.call),
      done: t(PIN.uncalled, { place, group }),
    };
  }
  if (kind === "reopen") {
    return {
      yes: PIN.reopen,
      icon: "unlock",
      danger: false,
      text: t(PIN.reopen_question, { group }),
      change: () => reopenGroup(project, group),
      done: t(PIN.reopened, { group }),
    };
  }
  return {
    yes: PIN.remove_group,
    icon: "trash",
    danger: true,
    text: t(PIN.remove_group_question, { group, count: int(asking.count) }),
    change: () => removeProjectGroup(project, group),
    done: t(PIN.removed, { group }),
  };
}

/** The pins „Usuń polecenie” unpins (`null`: the server decides); the files stay. */
function UncallPins({ pins, total }) {
  const kept = html`<p class="hint">${PIN.uncall_kept}</p>`;
  if (pins === null) return kept;
  if (!total) return html`<p>${PIN.uncall_no_pins}</p>${kept}`;
  const shown = pins.slice(0, SHOWN_PINS);
  const more = total - shown.length;
  return html`<p>${t(PIN.uncall_pins, { count: int(total) })}</p>
    <ul class="pc-uncall-pins">
      ${shown.map(
        (pin) => html`<li key=${`${pin.producer}/${pin.version}`} class="mono">${pin.version}</li>`,
      )}
    </ul>
    ${more > 0 ? html`<p class="faint">${t(PIN.uncall_more, { count: int(more) })}</p>` : null}
    ${kept}`;
}

/**
 * „Nowy zestaw w budowie…”: the name of an empty set in the making (`POST
 * …/groups` with `open`); a refusal of the name shows at its field.
 *
 * @param {{project: string, onClose: () => void, onDone: (group: string) => void}} props
 */
function NewDraft({ project, onClose, onDone }) {
  const id = useId();
  const [name, setName] = useState("");
  const [saving, setSaving] = useState(false);
  const [refusal, setRefusal] = useState(null);
  const ready = name.trim() !== "" && !saving;
  const submit = async (event) => {
    event.preventDefault();
    if (!ready) return;
    setSaving(true);
    setRefusal(null);
    let outcome;
    try {
      outcome = await addProjectGroup(project, { name: name.trim(), open: true });
    } catch (error) {
      if (!error.problem) throw error;
      setRefusal({ problem: error.problem, field: pinRefusalField(error) });
      setSaving(false);
      return;
    }
    onDone(outcome.group);
  };
  const problem = refusal?.field === "group" ? refusal.problem : null;
  return html`<${Modal} label=${PIN.draft_heading} onClose=${onClose}>
    <form class="pc-draft" onSubmit=${submit}>
      <h2>${PIN.draft_heading}</h2>
      <div class=${`field${problem ? " invalid" : ""}`}>
        <label for=${`${id}-name`}>${PIN.draft_name}</label>
        <input id=${`${id}-name`} value=${name} maxlength=${MAX_GROUP_NAME} autocomplete="off"
          aria-invalid=${problem ? "true" : null} aria-describedby=${`${id}-name-note`}
          onInput=${(event) => {
            setName(event.currentTarget.value);
            setRefusal(null);
          }} />
        <${FieldNote} id=${`${id}-name-note`} problem=${problem}>${PIN.name_hint}</${FieldNote}>
      </div>
      ${refusal && !problem ? html`<${ProblemView} problem=${refusal.problem} compact />` : null}
      <div class="modal-actions">
        <button type="button" class="btn" disabled=${saving} onClick=${onClose}>
          ${PIN.cancel}</button>
        <button type="submit" class="btn primary" disabled=${!ready}>
          ${saving
            ? html`<span class="spinner" aria-hidden="true"></span>`
            : html`<${Icon} name="plus" size=${14} />`}
          ${PIN.draft_submit}</button>
      </div>
    </form>
  </${Modal}>`;
}

/** Where a group's versions came from: a plan of a producer, or the store. */
function Origin({ origin }) {
  if (origin.kind === "plan") {
    return html`<${Badge} level="info">${t(L.card.origin_plan, { producer: origin.producer })}</${Badge}>`;
  }
  const sources = [...new Set((origin.selections ?? []).map((item) => item.source))];
  const named = sources.map((source) => L.card.sources[source] ?? source).join(", ");
  return html`<${Badge} level="plain">
    ${named ? t(L.card.origin_local_from, { sources: named }) : L.card.origin_local}</${Badge}>`;
}

/**
 * The state of a set: „w budowie”, or closed with when and by whom and the
 * first characters of its digest (all of it in the title and to copy); a set
 * closed before the sets had states says only „zamknięty”.
 */
function SetState({ group }) {
  if (group.state === "open") {
    return html`<${Badge} level="warn" title=${L.card.set_open_title}>
      ${L.card.set_open}</${Badge}>`;
  }
  if (!group.closed_at) {
    return html`<${Badge} level="plain" title=${L.card.set_closed_title}>
      ${L.card.set_closed}</${Badge}>`;
  }
  const digest = group.pins_sha256 ?? "";
  const by = actorName(group.closed_by ?? T.common.empty);
  return html`<span class="pc-set-closed">
    <${Badge} level="ok" title=${L.card.set_closed_title}>
      ${t(L.card.set_closed_at, { at: stamp(group.closed_at), by })}</${Badge}>
    <code class="pc-digest" title=${digest}>${digest.slice(0, DIGEST_SHOWN)}</code>
    <${CopyButton} text=${digest} label=${L.card.copy_digest} />
  </span>`;
}

/**
 * A set's jobs — „Sprawdź aktualizacje” starts the check, „Przepnij” and
 * „Przywróć brakujące” open the set's plan window (`ProjectPlan`) — „Zamknij
 * zestaw” (`onCloseSet`, disabled with every reason that holds, or while it
 * closes) or „Otwórz do edycji” (`onReopen`), and „Usuń zestaw” (`onRemove`);
 * each null: not offered.
 */
function GroupActions({ group, jobs, context, base, closing, onCloseSet, onReopen, onRemove }) {
  // The plan window open: the kind it confirms, or null.
  const [planning, setPlanning] = useState(null);
  const why = (kind) => groupJobReason(kind, group, context);
  const name = { group: group.name };
  return html`<div class="pc-actions pc-group-actions" role="group"
    aria-label=${t(JL.group_actions, name)}>
    <${JobButton} icon="search" label=${JL.check} ariaLabel=${t(JL.group_check_label, name)}
      title=${JL.group_check_title} why=${why("check")} base=${base}
      onClick=${() => jobs.start("check", [group.name])} />
    <${JobButton} icon="pin" label=${JL.repin} ariaLabel=${t(JL.repin_label, name)}
      title=${JL.repin_title} why=${why("repin")} base=${base}
      onClick=${() => setPlanning("repin")} />
    <${JobButton} icon="download" label=${JL.restore} ariaLabel=${t(JL.restore_label, name)}
      title=${JL.restore_title} why=${why("restore")} base=${base}
      onClick=${() => setPlanning("restore")} />
    ${onCloseSet
      ? html`<${CloseButton} group=${group} reasons=${closeReasons(group, context)}
          busy=${closing} base=${base} onClick=${onCloseSet} />`
      : null}
    ${onReopen
      ? html`<button type="button" class="btn sm" aria-label=${t(PIN.reopen_label, name)}
          title=${PIN.reopen_title} onClick=${onReopen}>
          <${Icon} name="unlock" size=${14} />${PIN.reopen}</button>`
      : null}
    ${onRemove
      ? html`<button type="button" class="btn ghost sm pc-group-remove"
          aria-label=${t(PIN.remove_group_label, name)} onClick=${onRemove}>
          <${Icon} name="trash" size=${13} />${PIN.remove_group}</button>`
      : null}
    ${planning
      ? html`<${ProjectPlan} key=${planning} kind=${planning} group=${group} jobs=${jobs}
          context=${context} onClose=${() => setPlanning(null)} />`
      : null}
  </div>`;
}

/**
 * „Zamknij zestaw”: disabled with every reason that holds, each an entry of
 * the card's list (`base`), or while it closes.
 */
function CloseButton({ group, reasons, busy, base, onClick }) {
  const off = reasons.length > 0;
  return html`<button type="button" class="btn sm" disabled=${off || busy}
    aria-label=${t(PIN.close_label, { group: group.name })}
    title=${off ? reasons.map((why) => why.text).join(" ") : PIN.close_title}
    aria-describedby=${off ? reasons.map((why) => reasonId(base, why)).join(" ") : null}
    onClick=${onClick}>
    ${busy
      ? html`<span class="spinner" aria-hidden="true"></span>`
      : html`<${Icon} name="lock" size=${14} />`}
    ${PIN.close}</button>`;
}

/**
 * A plan group's command lines: the first three, the others on „i N
 * więcej”; at each „Usuń polecenie” (`onUncall` with its place, null: not
 * offered).
 */
function PlanCalls({ producer, calls, group, onUncall }) {
  const [all, setAll] = useState(false);
  const shown = all ? calls : calls.slice(0, SHOWN_CALLS);
  const more = calls.length - shown.length;
  return html`<div class="pc-calls">
    ${shown.map(
      (call, index) => html`<div key=${index} class="pc-call">
        <${Command} producer=${producer} call=${call} />
        ${onUncall
          ? html`<button type="button" class="btn ghost sm pc-uncall"
              aria-label=${t(PIN.uncall_label, { place: int(index + 1), group })}
              onClick=${() => onUncall(index)}>
              <${Icon} name="x" size=${12} />${PIN.uncall}</button>`
          : null}
      </div>`,
    )}
    ${more > 0
      ? html`<button type="button" class="btn ghost sm" onClick=${() => setAll(true)}>
          ${t(L.card.more_calls, { count: int(more) })}</button>`
      : null}
  </div>`;
}

/**
 * A call of a plan group as the producer's command line (`POST
 * /commands/format`), its command and options when the producer refuses it.
 * Until the answer the line is written from the options, as long as the
 * producer's, so that the sets below do not move under a press.
 */
function Command({ producer, call }) {
  const formatted = useResource(
    (signal) =>
      formatCommand({ producer, command: call.command, options: call.options }, { signal }),
    [producer, JSON.stringify(call)],
  );
  const line = formatted.data?.line ?? null;
  const options = Object.entries(call.options);
  const awaited = !line && !formatted.error;
  return html`<div class="cmd pc-cmd">
    ${line || awaited
      ? html`<code aria-busy=${awaited ? "true" : null}>${line ?? draftLine(producer, call)}</code>`
      : html`<code>
          <span class="pc-cmd-name">${producer} ${call.command}</span>
          ${options.map(
            ([name, value]) => html`<span key=${name} class="pc-opt">
              <span class="pc-opt-name">${name}</span>=${typeof value === "string" ? value : JSON.stringify(value)}
            </span>`,
          )}
        </code>`}
    <${CopyButton} text=${line ?? JSON.stringify({ command: call.command, options: call.options })}
      label=${L.card.copy_command} />
  </div>`;
}

/** A call's line as its producer's most likely is, until `POST /commands/format` answers. */
function draftLine(producer, call) {
  const flags = Object.entries(call.options).map(([name, value]) => {
    const flag = `--${name.replaceAll("_", "-")}`;
    return value === true ? flag : `${flag} ${value}`;
  });
  return [producer, call.command, ...flags].join(" ");
}

/** The requests that chose a set's versions from the store, in words. */
function Selections({ selections }) {
  const productName = useProductNames();
  if (!selections.length) return null;
  return html`<ul class="pc-selections" aria-label=${L.card.selections}>
    ${selections.map((selection, index) => {
      const source = L.card.sources[selection.source] ?? selection.source;
      const query = Object.entries(selection.query ?? {})
        .filter(([, value]) => value !== null && value !== "")
        .map(([name, value]) => {
          const shown = name === "product" ? productName(value) : Array.isArray(value) ? value.join(", ") : value;
          return `${L.card.query[name] ?? name}: ${shown}`;
        });
      const text = query.length ? `${source} · ${query.join(" · ")}` : source;
      return html`<li key=${index}>${text}</li>`;
    })}
  </ul>`;
}

/**
 * A set's pins, the first of a large one (`useGroupPins`); in a set of the plan window those added by hand are marked.
 * „Odepnij” at each (`onUnpin`, null: not offered).
 */
function PinList({ project, group: set, plan, marks, onUnpin }) {
  const { pins, search, more } = useGroupPins(project, set);
  const group = set.name;
  if (!set.counts.total) return html`<p class="faint pc-no-pins">${L.card.no_pins}</p>`;
  return html`${search}<ul class="pc-pins" aria-label=${L.card.pins}>
    ${pins.map(
      (pin) => html`<li key=${`${pin.producer}/${pin.version}`} class="pc-pin"
        data-version=${pin.version}>
        ${pin.slot && pin.store
          ? html`<${FileLink} store=${pin.store} slot=${pin.slot} version=${pin.version}
              title=${L.card.pin_open}>
              <${Icon} name="file" size=${13} /><span class="mono">${pin.label ?? pin.version}</span>
            </${FileLink}>
            ${search && pin.unit ? html`<span class="mono faint">${pin.unit}</span>` : null}`
          : html`<code class="path">${pin.version}</code>`}
        ${pin.state === "ok"
          ? html`<${Badge} level=${pin.is_current ? "info" : "plain"}>
              ${pin.is_current ? L.card.pin_current : L.card.pin_older}</${Badge}>`
          : null}
        ${plan && pin.calls?.length === 0
          ? html`<${Badge} level="plain" title=${L.card.pin_by_hand_title}>
              ${L.card.pin_by_hand}</${Badge}>`
          : null}
        <${Badge} level=${pin.state === "ok" ? "ok" : "bad"}>
          <${Tech} value=${[
            ["state", pin.state],
            ["producer", pin.producer],
            ["version", pin.version],
            ["sha256", pin.sha256],
            ["pinned_at", pin.pinned_at],
            ["pinned_by", pin.pinned_by],
            ["command", pin.command],
          ]}>
            ${pinStateName(pin.state)}
          </${Tech}>
        </${Badge}>
        <span class="faint tabular">${size(pin.size_bytes)}</span>
        <${PinMark} marks=${marks} group=${group} pin=${pin} />
        <${PinCommand} pin=${pin} />
        ${onUnpin
          ? html`<button type="button" class="btn ghost sm pc-unpin"
              aria-label=${t(PIN.unpin_label, { version: pin.label ?? pin.version, group })}
              onClick=${() => onUnpin(pin)}><${Icon} name="x" size=${12} />${PIN.unpin}</button>`
          : null}
      </li>`,
    )}
  </ul>${more}`;
}

/**
 * „Dane własne” of a project: its data folder and files, „Odśwież” with the
 * scan's progress and the project's map. A new `round` (the sharing screen
 * changed the folder) reads the folder again and follows the scan the
 * server started for it.
 */
function OwnData({ project, round }) {
  const list = useResource((signal) => listOwnFiles(project, { limit: OWN_PAGE }, { signal }), [project]);
  const [extra, setExtra] = useState({ items: [], cursor: null, loading: false, problem: null });
  const job = useJob({ onEnd: list.reload });
  const busy = job.starting || job.running;
  const page = list.data;
  useEffect(() => setExtra({ items: [], cursor: page?.next_cursor ?? null, loading: false, problem: null }), [page]);
  useEffect(() => {
    if (!round) return;
    list.reload();
    job.run(async () => (await listJobs({ kind: "own_scan", project, limit: 1 })).items[0], "own_scan");
  }, [round]);
  const refresh = () => job.run(() => startProjectScan(project), "own_scan");
  const more = async () => {
    setExtra((current) => ({ ...current, loading: true, problem: null }));
    try {
      const next = await listOwnFiles(project, { limit: OWN_PAGE, cursor: extra.cursor });
      setExtra((current) => ({ items: [...current.items, ...next.items], cursor: next.next_cursor, loading: false, problem: null }));
    } catch (error) {
      if (!error.problem) throw error;
      setExtra((current) => ({ ...current, loading: false, problem: error.problem }));
    }
  };
  const folder = page?.folder ?? null;
  const items = page ? [...page.items, ...extra.items] : [];
  return html`<section class="det-sec own-group" aria-labelledby="own-group-title">
    <div class="own-group-head">
      <h3 class="section-title" id="own-group-title">${L.own.title}</h3>
      <button type="button" class="btn sm" disabled=${busy} title=${L.own.refresh_title} onClick=${refresh}>
        ${busy ? html`<span class="spinner" aria-hidden="true"></span>` : html`<${Icon} name="rotate" size=${14} />`}
        ${L.own.refresh}
      </button>
      <${Link} class="btn sm" view="map" params=${{ [PROJECT_PARAM]: project, versions: "pinned" }}
        title=${L.own.on_map_title}><${Icon} name="map" size=${14} />${L.own.on_map}</${Link}>
    </div>
    ${list.error ? html`<${ProblemView} problem=${list.error.problem} compact />` : null}
    ${!page && !list.error ? html`<${Spinner} />` : null}
    ${folder ? html`<${OwnFolder} folder=${folder} />` : null}
    ${folder?.problems.length
      ? html`<${IssueList} issues=${folder.problems} currentProject=${project} empty=${false} />`
      : null}
    <${JobStatus} job=${job} />
    ${folder && folder.scanned_at === null ? html`<p class="hint">${L.own.not_scanned_hint}</p>` : null}
    ${folder && folder.scanned_at !== null && !items.length ? html`<p class="faint">${L.own.empty}</p>` : null}
    ${items.length
      ? html`<ul class="own-files" aria-label=${L.own.list}>
          ${items.map((item) => html`<${OwnFileRow} key=${item.file_id} project=${project} item=${item} />`)}
        </ul>`
      : null}
    ${extra.cursor
      ? html`<p class="faint">${t(L.own.shown, { shown: int(items.length), total: int(folder?.files ?? items.length) })}</p>
          <button type="button" class="btn sm" disabled=${extra.loading} onClick=${more}>${L.own.more}</button>`
      : null}
    ${extra.problem ? html`<${ProblemView} problem=${extra.problem} compact />` : null}
  </section>`;
}

/**
 * The project's data folder: the person's own path first (`pathToCopy`), its
 * state and counts; the default one by its own name (`data/`, or `dane/` in a
 * project in 0.5.0's names), the last part of its path.
 */
function OwnFolder({ folder }) {
  const { first, server } = pathToCopy(folder.path);
  return html`<dl class="kv own-folder">
    <dt>${L.own.folder}</dt>
    <dd class="own-folder-path">
      <code class="path">${first}</code>
      <${CopyButton} text=${first} label=${L.own.copy_folder} />
      <span class="faint">${t(L.own.source[folder.source] ?? folder.source,
        { folder: lastPart(folder.path.local) })}</span>
      <${ServerPath} path=${server} />
    </dd>
    <dt>${L.own.state}</dt>
    <dd><${Badge} level=${FOLDER_LEVEL[folder.state] ?? "plain"}>
      <${Tech} value=${[["state", folder.state]]}>${L.own.states[folder.state] ?? folder.state}</${Tech}>
    </${Badge}></dd>
    <dt>${L.own.files}</dt>
    <dd class="tabular">${t(L.own.files_value, { count: count(folder.files, T.common.units.files), size: size(folder.size_bytes) })}</dd>
    <dt>${L.own.snapshots}</dt>
    <dd class="tabular">${size(folder.snapshots_bytes)}</dd>
    <dt>${L.own.scanned_at}</dt>
    <dd>${folder.scanned_at ? stamp(folder.scanned_at) : html`<span class="warn-text">${L.own.not_scanned}</span>`}</dd>
  </dl>`;
}

/** The last part of a server path: the folder's own name. */
function lastPart(path) {
  return path.replace(/[\\/]+$/, "").split(/[\\/]/).pop();
}

function OwnFileRow({ project, item }) {
  const slash = item.path.lastIndexOf("/");
  const meta = [
    slash > 0 ? `${item.path.slice(0, slash)}/` : null,
    item.format ?? P.kind[item.kind] ?? item.kind,
    size(item.size_bytes),
    item.snapshots ? count(item.snapshots, L.own.file_snapshots) : null,
  ].filter(Boolean);
  return html`<li class="own-file">
    <${OwnCardLink} project=${project} fileId=${item.file_id} class="own-file-name" title=${item.path}>
      <${Icon} name="file" size=${13} /><span>${ownName(item.path)}</span>
    </${OwnCardLink}>
    <span class="own-file-marks"><${StateBadge} file=${item} /><${ChangeBadge} file=${item} /></span>
    <span class="own-file-meta">${meta.join(" · ")}</span>
  </li>`;
}
