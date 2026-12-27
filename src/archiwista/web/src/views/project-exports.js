/**
 * A project's exports on its card (A-ADR-049, docs/SPEC.md 8.4), the
 * section „Eksport”: „Eksportuj…” asks the export's name, its sets (the
 * project's groups) and „Utwórz też plik ZIP”, and writes `exports/<name>/`
 * (`eksport/<name>/` in a project in 0.5.0's names; the texts name the
 * card's own folder): the pinned versions' data copied into one folder per
 * category (`NMT`, `BDOT`, `ORTO`…) and `README.txt`, with `<name>.zip`
 * beside it when asked, by a job followed here (`project_export`): a large
 * set copies for minutes. Its summary tells the versions copied and the pins
 * left out. The list shows each export of the project with its directory to
 * copy, „Pobierz ZIP” when it has a ZIP file, when it was written and, when
 * the project file changed after it, „projekt zmieniony po eksporcie —
 * wygeneruj ponownie” with the form opened on its name. Writing is the
 * owner's or an administrator's (`project_write`); otherwise „Eksportuj…” is
 * disabled with the reason.
 */

import { exportZipAddress, listProjectExports, startProjectJob } from "../api.js";
import { size, stamp } from "../format.js";
import { answered, useReady, useResource } from "../hooks.js";
import { exports as L } from "../labels/exports.js";
import { t } from "../labels/index.js";
import { projectJobs } from "../labels/project-jobs.js";
import { projectFolders } from "../project-folders.js";
import { CopyButton, html, Icon, ProblemView, Spinner, useId, useState } from "../ui.js";
import { FINAL_STATES, JobStatus, pathToCopy, ServerPath } from "./cards.js";
import { projectJobSummary } from "./project-jobs.js";

// Data to copy above which the form warns of the time and the disk space.
const LARGE_BYTES = 5e9;

/**
 * The exports of a project and „Eksportuj…”.
 *
 * @param {{card: import("../types.js").ProjectCard,
 *   jobs: ReturnType<typeof import("./project-jobs.js").useProjectJobs>, children: *}}
 *   props - The project's card and its jobs, one at a time: an export is one. The list
 *   is read again when the index read the project again and when an export ends.
 *   `children` stand below the list and wait for it, so that it does not move their
 *   buttons.
 */
export function ProjectExports({ card, jobs, children }) {
  const id = useId();
  const { job } = jobs;
  const exporting = job.kind === "project_export";
  const ended = exporting && FINAL_STATES.has(job.events?.state) ? job.id : null;
  const list = useResource(
    (signal) => listProjectExports(card.project, { signal }),
    [card.project, card.scanned_at, ended],
  );
  const ready = useReady(answered(list));
  const [form, setForm] = useState(null);
  let why = null;
  if (!card.project_write) why = L.why_write;
  else if (jobs.busy) why = projectJobs.why.running;
  const folders = projectFolders(card.layout);
  const open = (name = "") => setForm({ name });
  const items = list.data?.items ?? [];
  return html`<section class="det-sec" aria-labelledby=${`${id}-title`}>
    <div class="own-group-head">
      <h3 class="section-title" id=${`${id}-title`}>${L.title}</h3>
      <button type="button" class="btn sm" disabled=${why !== null || form !== null}
        title=${why ?? t(L.open_title, folders)} aria-describedby=${why ? `${id}-why` : null}
        onClick=${() => open()}>
        <${Icon} name="download" size=${14} />${L.open}</button>
    </div>
    <p class="hint">${t(L.intro, folders)}</p>
    ${why ? html`<p class="hint" id=${`${id}-why`}>${why}</p>` : null}
    ${form
      ? html`<${ExportForm} key=${form.name} card=${card} name=${form.name}
          onClose=${() => setForm(null)}
          onStarted=${(started) => {
            setForm(null);
            job.follow(started.id, started.kind);
          }} />`
      : null}
    ${exporting
      ? html`<${JobStatus} job=${job} summary=${(events) => projectJobSummary(events, job.kind)} />`
      : null}
    ${list.error ? html`<${ProblemView} problem=${list.error.problem} compact />` : null}
    ${list.data === undefined && !list.error ? html`<p class="faint"><${Spinner} /></p>` : null}
    ${list.data && !items.length ? html`<p class="faint">${L.empty}</p>` : null}
    ${items.length
      ? html`<ul class="pc-exports" aria-label=${L.list}>
          ${items.map(
            (item) => html`<${ExportRow} key=${item.name} project=${card.project} item=${item}
              onAgain=${why === null ? () => open(item.name) : null} />`,
          )}
        </ul>`
      : null}
  </section>
  ${ready ? children : null}`;
}

/**
 * The form of „Eksportuj…”: the export's name, the sets (groups) whose pins
 * it copies (all of them at first; all checked sends none, so every group)
 * and „Utwórz też plik ZIP”.
 */
function ExportForm({ card, name, onClose, onStarted }) {
  const id = useId();
  const groups = card.groups.map((group) => group.name);
  const [value, setValue] = useState(name);
  const [chosen, setChosen] = useState(groups);
  const [writing, setWriting] = useState(false);
  const [zip, setZip] = useState(false);
  const [refusal, setRefusal] = useState(null);
  const trimmed = value.trim();
  const ready = trimmed !== "" && (!groups.length || chosen.length > 0) && !writing;
  const bytes = card.groups.reduce(
    (sum, group) => sum + (chosen.includes(group.name) ? group.counts.size_bytes : 0), 0);
  const toggle = (group, on) => {
    setChosen((now) => (on ? groups.filter((item) => item === group || now.includes(item))
      : now.filter((item) => item !== group)));
    setRefusal(null);
  };
  const submit = async (event) => {
    event.preventDefault();
    if (!ready) return;
    setWriting(true);
    setRefusal(null);
    try {
      const body = { kind: "export", name: trimmed };
      if (chosen.length < groups.length) body.groups = chosen;
      if (zip) body.zip = true;
      onStarted(await startProjectJob(card.project, body));
    } catch (error) {
      if (!error.problem) throw error;
      setRefusal(error.problem);
    } finally {
      setWriting(false);
    }
  };
  return html`<form class="pc-form" aria-labelledby=${`${id}-title`} onSubmit=${submit}>
    <h3 class="section-title" id=${`${id}-title`}>${L.form_title}</h3>
    <div class="field">
      <label for=${`${id}-name`}>${L.name}</label>
      <input id=${`${id}-name`} value=${value} autocomplete="off" maxlength="64"
        aria-describedby=${`${id}-name-note`}
        onInput=${(event) => {
          setValue(event.currentTarget.value);
          setRefusal(null);
        }} />
      <span class="field-hint" id=${`${id}-name-note`}>${L.name_hint}</span>
    </div>
    <fieldset class="field" aria-describedby=${`${id}-groups-note`}>
      <legend>${L.groups}</legend>
      ${groups.map(
        (group) => html`<label key=${group} class="check-field">
          <input type="checkbox" checked=${chosen.includes(group)}
            onChange=${(event) => toggle(group, event.currentTarget.checked)} />
          <span>${group}</span>
        </label>`,
      )}
      <span class="field-hint" id=${`${id}-groups-note`}>
        ${groups.length ? L.groups_hint : L.no_groups}</span>
    </fieldset>
    <div class="field">
      <label class="check-field">
        <input type="checkbox" checked=${zip} aria-describedby=${`${id}-zip-note`}
          onChange=${(event) => setZip(event.currentTarget.checked)} />
        <span>${L.zip}</span>
      </label>
      <span class="field-hint" id=${`${id}-zip-note`}>
        ${t(L.zip_hint, projectFolders(card.layout))}</span>
    </div>
    ${bytes
      ? html`<p class=${bytes > LARGE_BYTES ? "hint warn" : "hint"}>
          ${t(zip ? L.bytes_zip : L.bytes, { size: size(bytes) })}
          ${bytes > LARGE_BYTES ? ` ${L.large}` : ""}</p>`
      : null}
    ${refusal ? html`<${ProblemView} problem=${refusal} compact />` : null}
    <div class="pc-form-actions">
      <button type="submit" class="btn sm primary" disabled=${!ready}>
        ${writing
          ? html`<span class="spinner" aria-hidden="true"></span>`
          : html`<${Icon} name="check" size=${14} />`}
        ${L.submit}</button>
      <button type="button" class="btn sm ghost" disabled=${writing} onClick=${onClose}>
        ${L.cancel}</button>
    </div>
  </form>`;
}

/**
 * An export of the list: its folders and files at the top (`NMT`, `BDOT`,
 * `README.txt`), its directory, „Pobierz ZIP” when it has a ZIP file, when
 * it was written, and whether to redo it.
 */
function ExportRow({ project, item, onAgain }) {
  const { first, server } = pathToCopy(item.path);
  const top = [...new Set(item.files.map((file) => file.split("/")[0]))];
  return html`<li class="pc-export">
    <div>
      <b>${item.name}</b>
      <span class="faint">${t(L.written_at, { at: stamp(item.written_at) })}</span>
      <span class="faint">${top.join(", ")}</span>
    </div>
    <div class="pc-path">
      <code class="path">${first}</code>
      <${CopyButton} text=${first} label=${L.copy_path} />
      <${ServerPath} path=${server} />
      ${item.zip
        ? html`<a class="btn sm" href=${exportZipAddress(project, item.name)} download
            title=${t(L.download_zip_title, { name: item.name })}>
            <${Icon} name="download" size=${13} />${L.download_zip}</a>`
        : null}
    </div>
    ${item.changed_since
      ? html`<p class="hint warn">
          <${Icon} name="alert" size=${14} /><span>${L.changed}</span>
          ${onAgain
            ? html`<button type="button" class="btn sm" title=${L.again_title} onClick=${onAgain}>
                <${Icon} name="rotate" size=${14} />${L.again}</button>`
            : null}
        </p>`
      : null}
  </li>`;
}
