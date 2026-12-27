/**
 * „Harmonogram” of „Zadania” (A-ADR-065): the
 * download schedule, the tables `[[schedule]]` of the server's `config.toml`,
 * the one place it lives (`GET /schedule`), read again every 2 s while a run
 * of an entry waits or runs and every 15 s otherwise, while the page is
 * visible.
 *
 * Each entry shows its name, the producer's command line, when it runs in
 * words (the expression a click away), its last run with its state, its next
 * run, and its state with why a run would be refused now, the run the
 * scheduler could not start or the entry it waits for; „Szczegóły” of the
 * last run follows that job. An administrator (`schedule.manage`) adds an
 * entry („Nowy wpis”), changes one („Edytuj”), pauses and resumes it
 * („Wstrzymaj”, „Wznów”: `PUT` with `enabled`), runs it now („Uruchom
 * teraz”, which writes the store and so needs „zapis do magazynu” too),
 * checks what a run would download now („Sprawdź”, a `check` job) and removes
 * it („Usuń”, after a question); the job started, or the refusal, shows under
 * the entry. Everyone else sees the table only.
 *
 * The form of an entry takes the producer's command from its catalog (`GET
 * /commands`: the commands that work on a store and have a plan) with its
 * options as fields (views/store-commands.js), or reads a pasted command line
 * (`POST /commands/parse`); `when` comes from a pattern with its zone or is
 * typed as an expression, whose words and next runs the form previews (`POST
 * /schedule/when`). A refused change shows each problem at its field.
 */

import {
  addScheduleEntry,
  checkScheduleEntry,
  deleteScheduleEntry,
  listCommands,
  listSchedule,
  parseCommand,
  readWhen,
  replaceScheduleEntry,
  runScheduleEntry,
} from "../api.js";
import { useApp } from "../context.js";
import { int, size, stamp } from "../format.js";
import { useAction, usePolled, useResource } from "../hooks.js";
import { T, t } from "../labels/index.js";
import { schedule as L } from "../labels/schedule.js";
import {
  html,
  Icon,
  loadStylesheet,
  Modal,
  ProblemView,
  Spinner,
  Tech,
  useEffect,
  useId,
  useState,
} from "../ui.js";
import {
  actorName,
  Badge,
  downloadSummary,
  JOB_LEVELS,
  JobStatus,
  storeName,
  useJob,
} from "./cards.js";
import { callOptions, OptionField } from "./store-commands.js";

await loadStylesheet(new URL("./schedule.css", import.meta.url));

const F = L.form;
const NEW = Symbol("new entry");
/** States of an entry while a run of it waits or runs: the schedule is read every 2 s. */
const BUSY = new Set(["queued", "running", "waiting"]);
/** States of an entry beside whose run „Uruchom teraz” starts none. */
const ACTIVE = new Set(["queued", "running"]);
/** The badge of each state of an entry. */
const LEVELS = {
  paused: "plain",
  queued: "plain",
  running: "info",
  invalid: "bad",
  waiting: "warn",
  ended: "plain",
  scheduled: "ok",
};
/** The fields of an entry: the body of `POST /schedule` and `PUT /schedule/{entry}`. */
const ENTRY_FIELDS = [
  "id",
  "name",
  "producer",
  "command",
  "options",
  "store",
  "when",
  "after",
  "catch_up",
  "enabled",
];
const NO_ERRORS = { fields: {}, general: [] };
/** What another producer or command of the form starts with. */
const NO_CALL = { command: "", options: {}, values: null };
/** The patterns of `when`, in the order offered; `custom` is an expression typed. */
const PATTERNS = ["daily", "weekly", "monthly", "hourly", "custom"];
/** The patterns written at a time of the day. */
const AT_TIME = new Set(["daily", "weekly", "monthly"]);
/** systemd's days of the week, Monday first. */
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
/** The zones a pattern offers: Polish time and UTC. */
const ZONES = ["Europe/Warsaw", "UTC"];
/** The pattern of a new entry: every day at 06:00, Polish time. */
const FIRST_RULE = {
  pattern: "daily",
  time: "06:00",
  weekday: "Mon",
  day: 1,
  minute: 0,
  zone: ZONES[0],
};
// The expressions the patterns write, also in systemd's normalized form
// (`when_normalized`) and with the date left out where systemd allows it.
const ANY_DATE = String.raw`\*-\*-\*`;
const CLOCK = String.raw`(\d{1,2}):(\d{2})(?::00)?`;
const ZONE = `(${ZONES.join("|")})`;
const DAILY = new RegExp(`^(?:${ANY_DATE} )?${CLOCK} ${ZONE}$`);
const WEEKLY = new RegExp(`^(${WEEKDAYS.join("|")})(?: ${ANY_DATE})? ${CLOCK} ${ZONE}$`);
const MONTHLY = new RegExp(String.raw`^\*-\*-(\d{1,2}) ${CLOCK} ${ZONE}$`);
const HOURLY = new RegExp(String.raw`^(?:${ANY_DATE} )?\*:(\d{2})(?::00)? ${ZONE}$`);
/** The pause after a change of `when` before its preview is asked for. */
const PREVIEW_MS = 300;

/**
 * „Harmonogram” (`tab=schedule` of the route `jobs`): the entries of the
 * schedule and, for an administrator, its changes.
 */
export function ScheduleTab() {
  const { session, settings, settingsError } = useApp();
  const admin = session.roles.includes("admin");
  const schedule = usePolled(
    (signal) => listSchedule({ signal }),
    (list) => list.items.some((item) => BUSY.has(item.state)),
    [],
  );
  const [editing, setEditing] = useState(null);
  const [removing, setRemoving] = useState(null);
  const [done, setDone] = useState(null);
  // The settings add a line above the table: its buttons wait for them.
  const data = settings || settingsError ? schedule.data : null;
  const items = data?.items ?? [];
  const open = (set, value) => {
    setDone(null);
    set(value);
  };
  const changed = (text, name) => {
    setDone(t(text, { name }));
    schedule.refresh();
  };
  let list;
  if (!data) list = schedule.problem ? null : html`<${Spinner} />`;
  else if (items.length) {
    list = html`<${ScheduleTable} items=${items} admin=${admin} refresh=${schedule.refresh}
      onEdit=${(item) => open(setEditing, item)} onRemove=${(item) => open(setRemoving, item)} />`;
  } else list = html`<p class="hint">${L.empty}</p>`;
  return html`<div class="schedule-head">
      <p class="hint">${L.intro}</p>
      ${admin
        ? html`<button type="button" class="btn primary sm" title=${L.add_title}
            onClick=${() => open(setEditing, NEW)}>
            <${Icon} name="plus" size=${14} />${L.add}</button>`
        : null}
    </div>
    ${admin ? null : html`<p class="hint">${L.read_only}</p>`}
    ${admin && (!session.store_write || settings?.offline)
      ? html`<p class="hint">${L.run_needs}</p>`
      : null}
    ${data && !data.running ? html`<p class="hint warn">${L.not_running}</p>` : null}
    ${data?.alerts ? html`<p class="hint">${L.alerts}</p>` : null}
    ${done ? html`<p class="hint" role="status">${done}</p>` : null}
    ${schedule.problem ? html`<${ProblemView} problem=${schedule.problem} />` : null}
    ${list}
    ${editing
      ? html`<${EntryForm} entry=${editing === NEW ? null : editing} items=${items}
          onClose=${() => setEditing(null)}
          onSaved=${(item) => {
            setEditing(null);
            changed(editing === NEW ? L.done.added : L.done.saved, item.name);
          }} />`
      : null}
    ${removing
      ? html`<${RemoveEntry} item=${removing} onClose=${() => setRemoving(null)}
          onRemoved=${() => {
            setRemoving(null);
            changed(L.done.removed, removing.name);
          }} />`
      : null}`;
}

/**
 * The entries in the order of `config.toml`, with a column of actions for an
 * administrator.
 *
 * @param {{items: import("../types.js").ScheduleItem[], admin: boolean,
 *   refresh: () => void, onEdit: (item: import("../types.js").ScheduleItem) => void,
 *   onRemove: (item: import("../types.js").ScheduleItem) => void}} props
 */
function ScheduleTable({ items, admin, refresh, onEdit, onRemove }) {
  const columns = L.columns;
  return html`<p class="hint schedule-scroll">${L.scroll}</p>
  <div class="table-wrap schedule-wrap">
    <table class="schedule-table" aria-label=${L.table}>
      <thead><tr>
        <th scope="col">${columns.name}</th>
        <th scope="col">${columns.command}</th>
        <th scope="col">${columns.when}</th>
        <th scope="col">${columns.last}</th>
        <th scope="col">${columns.next}</th>
        <th scope="col">${columns.state}</th>
        ${admin ? html`<th scope="col" class="schedule-actions-head">${columns.actions}</th>` : null}
      </tr></thead>
      <tbody>${items.map(
        (item) => html`<${EntryRow} key=${item.id} item=${item} items=${items} admin=${admin}
          refresh=${refresh} onEdit=${onEdit} onRemove=${onRemove} />`,
      )}</tbody>
    </table>
  </div>`;
}

/**
 * An entry's row and, below it, the job it started or follows, or the refusal
 * of its pause or resumption.
 *
 * @param {{item: import("../types.js").ScheduleItem,
 *   items: import("../types.js").ScheduleItem[], admin: boolean, refresh: () => void,
 *   onEdit: (item: import("../types.js").ScheduleItem) => void,
 *   onRemove: (item: import("../types.js").ScheduleItem) => void}} props
 */
function EntryRow({ item, items, admin, refresh, onEdit, onRemove }) {
  const { health } = useApp();
  const job = useJob({ onEnd: refresh });
  const flip = useAction();
  const [following, setFollowing] = useState(false);
  const last = item.last_run;
  const shown = following && (job.events !== null || job.problem !== null);
  const lastShown = shown && job.id === last?.job;
  const start = (call, kind) => {
    setFollowing(true);
    job.run(call, kind).then(refresh);
  };
  const toggleLast = () => {
    if (!lastShown) job.follow(last.job, "download");
    setFollowing(!lastShown);
  };
  const pause = () =>
    flip
      .run(() => replaceScheduleEntry(item.id, { ...entryOf(item), enabled: !item.enabled }))
      .then((answer) => answer && refresh());
  const summary = job.kind === "check" ? checkSummary : downloadSummary;
  return html`<tr data-entry=${item.id} data-state=${item.state}>
      <td><${Tech} value=${[["id", item.id]]}><b>${item.name}</b></${Tech}></td>
      <td>
        <div class="schedule-cell">
          ${item.line
            ? html`<code class="schedule-line">${item.line}</code>`
            : t(L.command_value, { producer: item.producer, command: item.command })}
          ${item.store
            ? html`<span class="schedule-sub">
                ${t(L.store, { store: storeName(health, item.store) })}</span>`
            : null}
        </div>
      </td>
      <td>
        <div class="schedule-cell">
          <span title=${t(L.when_title, { when: item.when })}>
            <${Tech} value=${[["when", item.when]]}>${item.when_text}</${Tech}></span>
          ${item.after
            ? html`<span class="schedule-sub">
                ${t(L.after, { entry: entryName(items, item.after) })}</span>`
            : null}
        </div>
      </td>
      <td><${LastRun} run=${last} open=${lastShown} onToggle=${toggleLast} /></td>
      <td class="tabular">${item.next_run ? stamp(item.next_run) : T.common.empty}</td>
      <td><${EntryState} item=${item} items=${items} /></td>
      ${admin
        ? html`<td>
            <${EntryActions} item=${item} busy=${job.starting || flip.busy}
              onRun=${() => start(() => runScheduleEntry(item.id), "download")}
              onPause=${pause} onEdit=${() => onEdit(item)}
              onCheck=${() => start(() => checkScheduleEntry(item.id), "check")}
              onRemove=${() => onRemove(item)} />
          </td>`
        : null}
    </tr>
    ${shown || flip.problem
      ? html`<tr class="schedule-more" data-more=${item.id}>
          <td colspan=${admin ? 7 : 6}>
            ${flip.problem ? html`<${ProblemView} problem=${flip.problem} compact />` : null}
            ${shown ? html`<${JobStatus} job=${job} summary=${summary} />` : null}
          </td>
        </tr>`
      : null}`;
}

/**
 * An entry's newest run, the scheduler's or a person's: when, its state, the
 * person who started it, why it failed, and „Szczegóły” following its job.
 *
 * @param {{run: import("../types.js").ScheduleRun|null, open: boolean,
 *   onToggle: () => void}} props
 */
function LastRun({ run, open, onToggle }) {
  const { session } = useApp();
  if (!run) return html`<span class="faint">${L.never}</span>`;
  const who = run.actor === session.actor ? L.you : actorName(run.actor);
  return html`<div class="schedule-cell">
    <span class="schedule-run">
      <span class="tabular">${stamp(run.finished_at ?? run.started_at ?? run.created_at)}</span>
      <${Badge} level=${JOB_LEVELS[run.state] ?? "plain"}>
        ${T.common.job_state[run.state] ?? run.state}</${Badge}>
    </span>
    ${run.actor_kind === "scheduler"
      ? null
      : html`<span class="schedule-sub">${t(L.by_person, { who })}</span>`}
    ${run.error ? html`<span class="schedule-sub bad">${run.error.detail}</span>` : null}
    <button type="button" class="btn ghost sm" aria-expanded=${open ? "true" : "false"}
      onClick=${onToggle}>
      <${Icon} name="info" size=${13} />${open ? L.details_hide : L.details}</button>
  </div>`;
}

/**
 * An entry's state for people: why a run would be refused now, the run the
 * scheduler could not start, the entry it waits for.
 *
 * @param {{item: import("../types.js").ScheduleItem,
 *   items: import("../types.js").ScheduleItem[]}} props
 */
function EntryState({ item, items }) {
  return html`<div class="schedule-cell">
    <${Badge} level=${LEVELS[item.state] ?? "plain"}>
      ${L.states[item.state] ?? item.state}</${Badge}>
    ${item.problems.map(
      (problem) => html`<span class="schedule-sub bad" key=${`${problem.field} ${problem.code}`}>
        ${withHint(problem)}</span>`,
    )}
    ${item.refusal
      ? html`<span class="schedule-sub warn">
          ${t(L.refusal, { time: stamp(item.refusal.due), detail: item.refusal.detail })}</span>`
      : null}
    ${item.waiting_since
      ? html`<span class="schedule-sub">${t(L.waiting, {
          time: stamp(item.waiting_since),
          entry: entryName(items, item.after),
        })}</span>`
      : null}
  </div>`;
}

/**
 * An administrator's actions on an entry. „Uruchom teraz” is disabled with
 * its reason while the session may not write the stores or a run of the
 * entry waits or runs: the server would refuse it too.
 *
 * @param {{item: import("../types.js").ScheduleItem, busy: boolean,
 *   onRun: () => void, onPause: () => void, onEdit: () => void,
 *   onCheck: () => void, onRemove: () => void}} props
 */
function EntryActions({ item, busy, onRun, onPause, onEdit, onCheck, onRemove }) {
  const { session } = useApp();
  const reasonId = useId();
  const A = L.actions;
  let reason = null;
  if (!session.store_write) reason = A.run_no_store_write;
  else if (ACTIVE.has(item.state)) reason = A.run_active;
  return html`<div class="schedule-actions" role="group"
    aria-label=${t(A.label, { name: item.name })}>
    <button type="button" class="btn sm" disabled=${busy || reason !== null}
      title=${reason ?? A.run_title} aria-describedby=${reason ? reasonId : null}
      onClick=${onRun}>
      <${Icon} name="download" size=${13} />${A.run}</button>
    ${reason ? html`<span class="visually-hidden" id=${reasonId}>${reason}</span>` : null}
    <button type="button" class="btn sm" disabled=${busy}
      title=${item.enabled ? A.pause_title : A.resume_title} onClick=${onPause}>
      ${item.enabled ? A.pause : A.resume}</button>
    <button type="button" class="btn ghost sm" onClick=${onEdit}>${A.edit}</button>
    <button type="button" class="btn ghost sm" disabled=${busy} title=${A.check_title}
      onClick=${onCheck}>
      <${Icon} name="search" size=${13} />${A.check}</button>
    <button type="button" class="btn ghost sm" onClick=${onRemove}>
      <${Icon} name="trash" size=${13} />${A.remove}</button>
  </div>`;
}

/**
 * The plan of „Sprawdź”: what a run would download now, from the summary of
 * its `check` job.
 *
 * @param {import("./cards.js").JobEvents} events
 */
function checkSummary(events) {
  const result = events.result;
  if (!result) return null;
  const todo = (result.calls ?? []).reduce((sum, call) => sum + (call.todo ?? 0), 0);
  if (!todo) return html`<p class="job-summary">${L.check.nothing}</p>`;
  let amount = L.check.size_unknown;
  if (result.size_bytes !== null && result.size_bytes !== undefined) {
    const text = result.size_complete ? L.check.size : L.check.size_partial;
    amount = t(text, { size: size(result.size_bytes) });
  }
  return html`<p class="job-summary">${t(L.check.todo, {
    todo: int(todo),
    positions: int(result.positions),
    size: amount,
  })}</p>`;
}

/**
 * „Usuń”: the removal of an entry, after what goes and what stays is said.
 *
 * @param {{item: import("../types.js").ScheduleItem, onRemoved: () => void,
 *   onClose: () => void}} props
 */
function RemoveEntry({ item, onRemoved, onClose }) {
  const action = useAction();
  const title = t(L.remove.title, { name: item.name });
  const remove = () =>
    action.run(() => deleteScheduleEntry(item.id)).then((answer) => answer && onRemoved());
  return html`<${Modal} label=${title} onClose=${onClose}>
    <h2>${title}</h2>
    <p>${L.remove.text}</p>
    ${action.problem ? html`<${ProblemView} problem=${action.problem} compact />` : null}
    <div class="modal-actions">
      <button type="button" class="btn" disabled=${action.busy} onClick=${onClose}>
        ${L.remove.cancel}</button>
      <button type="button" class="btn danger" disabled=${action.busy} onClick=${remove}>
        <${Icon} name="trash" size=${14} />${L.remove.yes}</button>
    </div>
  </${Modal}>`;
}

/**
 * The form of a new entry (`entry` null) or of one to change, in a modal
 * window: its name, its call, when it runs, and whether it is enabled.
 *
 * @param {{entry: import("../types.js").ScheduleItem|null,
 *   items: import("../types.js").ScheduleItem[],
 *   onSaved: (item: import("../types.js").ScheduleItem) => void,
 *   onClose: () => void}} props
 */
function EntryForm({ entry, items, onSaved, onClose }) {
  const id = useId();
  const editing = entry !== null;
  const catalog = useResource((signal) => listCommands({ signal }), []);
  const action = useAction();
  const [draft, setDraft] = useState(() => draftOf(entry));
  const change = (patch) => setDraft((now) => ({ ...now, ...patch }));
  const call = callOf(catalog.data, draft);
  const errors = action.problem ? formErrors(action.problem, editing) : NO_ERRORS;
  const title = editing ? t(F.title_edit, { name: entry.name }) : F.title_new;
  const submit = (event) => {
    event.preventDefault();
    const body = {
      id: editing ? entry.id : draft.id.trim(),
      name: draft.name.trim(),
      producer: call.producer,
      command: call.name,
      options: call.options,
      store: draft.store || null,
      when: draft.when.trim(),
      after: draft.after || null,
      catch_up: draft.catch_up,
      enabled: draft.enabled,
    };
    const save = () => (editing ? replaceScheduleEntry(entry.id, body) : addScheduleEntry(body));
    action.run(save).then((answer) => answer && onSaved(answer.value));
  };
  return html`<${Modal} label=${title} onClose=${onClose}>
    <form class="schedule-form" onSubmit=${submit}>
      <h2>${title}</h2>
      ${editing
        ? null
        : html`<${Field} id=${`${id}-id`} label=${F.id} hint=${F.id_hint} error=${errors.fields.id}>
            <input id=${`${id}-id`} class="mono" required autocomplete="off" spellcheck="false"
              autocapitalize="none" value=${draft.id}
              ...${aria(`${id}-id`, F.id_hint, errors.fields.id)}
              onInput=${(event) => change({ id: event.currentTarget.value })} />
          </${Field}>`}
      <${Field} id=${`${id}-name`} label=${F.name} hint=${F.name_hint} error=${errors.fields.name}>
        <input id=${`${id}-name`} required autocomplete="off" value=${draft.name}
          ...${aria(`${id}-name`, F.name_hint, errors.fields.name)}
          onInput=${(event) => change({ name: event.currentTarget.value })} />
      </${Field}>
      <${CallFields} id=${id} catalog=${catalog} call=${call} draft=${draft} errors=${errors}
        change=${change} />
      <${WhenFields} id=${id} entry=${entry} items=${items} draft=${draft} errors=${errors}
        change=${change} />
      <${Check} id=${`${id}-enabled`} label=${F.enabled} hint=${F.enabled_hint}
        error=${errors.fields.enabled} checked=${draft.enabled}
        onChange=${(checked) => change({ enabled: checked })} />
      ${action.problem?.details?.problems?.length
        ? html`<div class="general-errors">
            <p class="hint warn">${F.invalid}</p>
            ${errors.general.length
              ? html`<ul>${errors.general.map((text) => html`<li>${text}</li>`)}</ul>`
              : null}
          </div>`
        : null}
      ${action.problem ? html`<${ProblemView} problem=${action.problem} compact />` : null}
      <div class="modal-actions">
        <button type="button" class="btn" disabled=${action.busy} onClick=${onClose}>
          ${F.cancel}</button>
        <button type="submit" class="btn primary" disabled=${action.busy}>
          ${editing ? F.save : F.add}</button>
      </div>
    </form>
  </${Modal}>`;
}

/**
 * The call of an entry: the producer, its command with the option fields, a
 * pasted command line read into them, and the store.
 */
function CallFields({ id, catalog, call, draft, errors, change }) {
  const { health } = useApp();
  const reading = useAction();
  const [line, setLine] = useState("");
  const [pasted, setPasted] = useState(null);
  const { offered, producers, producer, commands, command, fields, kept, values } = call;
  const listed = producers.includes(producer) || !producer ? producers : [...producers, producer];
  const none = catalog.data && producer && !commands.length ? F.command_none : null;
  const commandHint = command?.summary ?? none;
  const optionError = (option) => errors.fields[`options.${option.name}`];
  const stray = Object.entries(errors.fields)
    .filter(([field]) => field.startsWith("options.") && !call.names.has(field.slice(8)))
    .map(([, text]) => text);
  const stores = health?.stores ?? [];
  const read = () => {
    const text = line.trim();
    const first = text.split(/\s+/, 1)[0];
    const owner = producers.includes(first) ? first : producer;
    setPasted(null);
    reading.run(() => parseCommand(owner, text)).then((answer) => {
      if (!answer) return;
      const named = { producer: answer.value.producer, command: answer.value.command };
      const known = offered.some(
        (item) => item.producer === named.producer && item.command === named.command,
      );
      if (!known) {
        setPasted({ refused: true, text: t(F.paste_not_offered, named) });
        return;
      }
      change({ ...named, options: answer.value.options, values: null });
      setPasted({ refused: false, text: t(F.paste_done, named) });
    });
  };
  return html`<fieldset class="schedule-group">
    <legend>${F.call}</legend>
    ${catalog.error?.problem
      ? html`<${ProblemView} problem=${catalog.error.problem} compact />`
      : null}
    <div class="schedule-row">
      <${Field} id=${`${id}-producer`} label=${F.producer} error=${errors.fields.producer}>
        <select id=${`${id}-producer`} value=${producer}
          ...${aria(`${id}-producer`, null, errors.fields.producer)}
          onChange=${(event) => change({ producer: event.currentTarget.value, ...NO_CALL })}>
          ${listed.map(
            (name) => html`<option key=${name} value=${name}>${producers.includes(name)
              ? name
              : t(F.producer_missing, { producer: name })}</option>`,
          )}
        </select>
      </${Field}>
      <${Field} id=${`${id}-command`} label=${F.command} hint=${commandHint}
        error=${errors.fields.command}>
        <select id=${`${id}-command`} value=${call.name}
          ...${aria(`${id}-command`, commandHint, errors.fields.command)}
          onChange=${(event) => change({ ...NO_CALL, command: event.currentTarget.value })}>
          ${commands.map(
            (item) => html`<option key=${item.command} value=${item.command}>
              ${item.command}</option>`,
          )}
          ${call.name && !command
            ? html`<option value=${call.name}>
                ${t(F.command_missing, { command: call.name })}</option>`
            : null}
        </select>
      </${Field}>
    </div>
    <${Field} id=${`${id}-line`} label=${F.paste} hint=${F.paste_hint}>
      <textarea id=${`${id}-line`} class="mono" rows="2" value=${line} spellcheck="false"
        autocomplete="off" ...${aria(`${id}-line`, F.paste_hint, null)}
        onInput=${(event) => setLine(event.currentTarget.value)}></textarea>
    </${Field}>
    <div class="schedule-paste">
      <button type="button" class="btn sm" onClick=${read}
        disabled=${reading.busy || !line.trim() || !catalog.data}>${F.paste_read}</button>
      ${pasted
        ? html`<span class=${pasted.refused ? "field-error" : "field-hint"} role="status">
            ${pasted.text}</span>`
        : null}
    </div>
    ${reading.problem ? html`<${ProblemView} problem=${reading.problem} compact />` : null}
    <div class="schedule-options" role="group" aria-label=${F.options}>
      ${fields.map(
        (option) => html`<div class="schedule-option" key=${`${call.name} ${option.name}`}>
          <${OptionField} id=${`${id}-option-${option.name}`} option=${option}
            value=${values[option.name]} invalid=${Boolean(optionError(option))}
            onChange=${(value) => change({ values: { ...values, [option.name]: value } })} />
          ${optionError(option) ? html`<p class="field-error">${optionError(option)}</p>` : null}
        </div>`,
      )}
      ${command && !fields.length ? html`<p class="hint">${F.options_none}</p>` : null}
      ${Object.keys(kept).length
        ? html`<p class="hint">${t(F.options_kept, { options: JSON.stringify(kept) })}</p>`
        : null}
      ${[errors.fields.options, ...stray]
        .filter(Boolean)
        .map((text) => html`<p class="field-error">${text}</p>`)}
    </div>
    <${Field} id=${`${id}-store`} label=${F.store} hint=${F.store_hint}
      error=${errors.fields.store}>
      <select id=${`${id}-store`} value=${draft.store}
        ...${aria(`${id}-store`, F.store_hint, errors.fields.store)}
        onChange=${(event) => change({ store: event.currentTarget.value })}>
        <option value="">${F.store_default}</option>
        ${stores.map(
          (store) => html`<option key=${store.store} value=${store.store}>${store.name}</option>`,
        )}
        ${draft.store && !stores.some((store) => store.store === draft.store)
          ? html`<option value=${draft.store}>${draft.store}</option>`
          : null}
      </select>
    </${Field}>
  </fieldset>`;
}

/**
 * When an entry runs: a pattern with its time and zone, which writes the
 * expression, or the expression typed, previewed in words with its next runs;
 * the entry to wait for, and whether a missed run is made up.
 */
function WhenFields({ id, entry, items, draft, errors, change }) {
  const [rule, setRule] = useState(() =>
    entry ? (ruleOf(entry.when) ?? { ...FIRST_RULE, pattern: "custom" }) : FIRST_RULE,
  );
  const preview = useWhenPreview(draft.when);
  const whenError = errors.fields.when ?? whenProblem(preview.problem);
  const others = items.filter((item) => item.id !== entry?.id);
  const choose = (patch) => {
    const next = { ...rule, ...patch };
    setRule(next);
    const when = next.pattern === "custom" ? null : whenOf(next);
    if (when !== null) change({ when });
  };
  const type = (value) => {
    change({ when: value });
    setRule(ruleOf(value) ?? { ...rule, pattern: "custom" });
  };
  const select = (name, label, options) => html`<${Field} id=${`${id}-${name}`} label=${label}>
    <select id=${`${id}-${name}`} value=${rule[name]}
      onChange=${(event) => choose({ [name]: event.currentTarget.value })}>
      ${options.map(
        ([option, text]) => html`<option key=${option} value=${option}>${text}</option>`,
      )}
    </select>
  </${Field}>`;
  const number = (name, label, lowest, highest, hint = null) => html`<${Field}
    id=${`${id}-${name}`} label=${label} hint=${hint}>
    <input id=${`${id}-${name}`} type="number" min=${lowest} max=${highest} step="1"
      value=${Number.isNaN(rule[name]) ? "" : rule[name]} ...${aria(`${id}-${name}`, hint, null)}
      onInput=${(event) => choose({ [name]: event.currentTarget.valueAsNumber })} />
  </${Field}>`;
  const patterns = PATTERNS.map((pattern) => [pattern, F.patterns[pattern]]);
  const weekdays = WEEKDAYS.map((day) => [day, F.weekdays[day]]);
  const zones = ZONES.map((zone) => [zone, F.zones[zone]]);
  return html`<fieldset class="schedule-group">
    <legend>${F.when}</legend>
    <div class="schedule-row">
      ${select("pattern", F.pattern, patterns)}
      ${rule.pattern === "weekly" ? select("weekday", F.weekday, weekdays) : null}
      ${rule.pattern === "monthly" ? number("day", F.day, 1, 28, F.day_hint) : null}
      ${AT_TIME.has(rule.pattern)
        ? html`<${Field} id=${`${id}-time`} label=${F.time}>
            <input id=${`${id}-time`} type="time" step="60" value=${rule.time}
              onInput=${(event) => choose({ time: event.currentTarget.value })} />
          </${Field}>`
        : null}
      ${rule.pattern === "hourly" ? number("minute", F.minute, 0, 59) : null}
      ${rule.pattern === "custom" ? null : select("zone", F.zone, zones)}
    </div>
    <${Field} id=${`${id}-when`} label=${F.expression} hint=${F.expression_hint}
      error=${whenError}>
      <input id=${`${id}-when`} class="mono" required autocomplete="off" spellcheck="false"
        value=${draft.when} ...${aria(`${id}-when`, F.expression_hint, whenError)}
        onInput=${(event) => type(event.currentTarget.value)} />
    </${Field}>
    <p class="schedule-preview" role="status">
      ${preview.answer
        ? html`<b>${preview.answer.text}</b>${" "}${preview.answer.next_runs.length
            ? t(F.next, { times: preview.answer.next_runs.map((time) => stamp(time)).join(", ") })
            : F.next_none}`
        : null}
    </p>
    <${Field} id=${`${id}-after`} label=${F.after} hint=${F.after_hint}
      error=${errors.fields.after}>
      <select id=${`${id}-after`} value=${draft.after}
        ...${aria(`${id}-after`, F.after_hint, errors.fields.after)}
        onChange=${(event) => change({ after: event.currentTarget.value })}>
        <option value="">${F.after_none}</option>
        ${others.map((item) => html`<option key=${item.id} value=${item.id}>${item.name}</option>`)}
        ${draft.after && !others.some((item) => item.id === draft.after)
          ? html`<option value=${draft.after}>${draft.after}</option>`
          : null}
      </select>
    </${Field}>
    <${Check} id=${`${id}-catch-up`} label=${F.catch_up} hint=${F.catch_up_hint}
      error=${errors.fields.catch_up} checked=${draft.catch_up}
      onChange=${(checked) => change({ catch_up: checked })} />
  </fieldset>`;
}

/** A field: its label, its control, its problem and its hint. */
function Field({ id, label, hint, error, children }) {
  return html`<div class=${error ? "field invalid" : "field"}>
    <label for=${id}>${label}</label>
    ${children}
    ${error ? html`<span class="field-error" id=${`${id}-error`}>${error}</span>` : null}
    ${hint ? html`<span class="field-hint" id=${`${id}-hint`}>${hint}</span>` : null}
  </div>`;
}

/** A checkbox with its label, its problem and its hint. */
function Check({ id, label, hint, error, checked, onChange }) {
  return html`<div class=${error ? "schedule-check invalid" : "schedule-check"}>
    <div class="check-field">
      <input type="checkbox" id=${id} checked=${checked} ...${aria(id, hint, error)}
        onChange=${(event) => onChange(event.currentTarget.checked)} />
      <label for=${id}>${label}</label>
    </div>
    ${error ? html`<span class="field-error" id=${`${id}-error`}>${error}</span>` : null}
    ${hint ? html`<span class="field-hint" id=${`${id}-hint`}>${hint}</span>` : null}
  </div>`;
}

/** The `aria-` attributes of a field's control: its hint and its problem. */
function aria(id, hint, error) {
  const described = [hint ? `${id}-hint` : null, error ? `${id}-error` : null].filter(Boolean);
  return {
    "aria-describedby": described.length ? described.join(" ") : null,
    "aria-invalid": error ? "true" : null,
  };
}

/**
 * The words and next runs of an expression of `when`, asked for a moment
 * after it last changed (`POST /schedule/when`), or its problem.
 *
 * @param {string} when
 * @returns {{answer: import("../types.js").WhenAnswer|null,
 *   problem: import("../types.js").Problem|null}}
 */
function useWhenPreview(when) {
  const [preview, setPreview] = useState({ answer: null, problem: null });
  useEffect(() => {
    const text = when.trim();
    if (!text) {
      setPreview({ answer: null, problem: null });
      return undefined;
    }
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const answer = await readWhen(text, { signal: controller.signal });
        if (!controller.signal.aborted) setPreview({ answer, problem: null });
      } catch (error) {
        if (controller.signal.aborted) return;
        if (!error.problem) throw error;
        setPreview({ answer: null, problem: error.problem });
      }
    }, PREVIEW_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [when]);
  return preview;
}

/** What the preview says is wrong with an expression, or `null`. */
function whenProblem(problem) {
  if (!problem) return null;
  return problem.details?.problems?.[0]?.message ?? problem.detail;
}

/**
 * The problems of a refused change by the field of the form they concern
 * (`fields`, also `options.<name>`) and the others (`general`): each message
 * followed by its fix when the server gave one, as the settings show theirs.
 *
 * @param {import("../types.js").Problem} problem
 * @param {boolean} editing - The form has no field `id`.
 * @returns {{fields: Object<string, string>, general: string[]}}
 */
function formErrors(problem, editing) {
  const fields = {};
  const general = [];
  const add = (field, text) => {
    fields[field] = fields[field] ? `${fields[field]} ${text}` : text;
  };
  for (const item of problem.details?.problems ?? []) {
    const field = item.field ?? "";
    const known = ENTRY_FIELDS.includes(field) || field.startsWith("options.");
    if (known && !(editing && field === "id")) add(field, withHint(item));
    else general.push(withHint(item));
  }
  if (problem.details?.reason === "schedule_entry_exists") add("id", problem.detail);
  return { fields, general };
}

/** A problem's message, followed by its fix when the server gave one. */
function withHint(problem) {
  if (!problem.hint) return problem.message;
  return t(L.problem, { message: problem.message, hint: problem.hint });
}

/** The form's draft of an entry; the values of the option fields come later. */
function draftOf(entry) {
  return {
    id: entry?.id ?? "",
    name: entry?.name ?? "",
    producer: entry?.producer ?? "",
    command: entry?.command ?? "",
    options: entry?.options ?? {},
    values: null,
    store: entry?.store ?? "",
    when: entry?.when ?? whenOf(FIRST_RULE),
    after: entry?.after ?? "",
    catch_up: entry?.catch_up ?? false,
    enabled: entry?.enabled ?? true,
  };
}

/**
 * The call of the form: the commands offered (those of the producers' catalogs
 * that work on a store and have a plan), the chosen producer and command
 * (`name`; `command` its catalog entry, null when the catalog has none), its
 * option fields with their values, the options without a field (`kept`: a
 * file path, an object), which go back as they came, and the options sent.
 *
 * @param {{items: Array<object>}|undefined} catalog - `GET /commands`.
 * @param {ReturnType<typeof draftOf>} draft
 */
function callOf(catalog, draft) {
  const offered = (catalog?.items ?? []).filter((item) => item.store && item.check);
  const producers = [...new Set(offered.map((item) => item.producer))];
  const producer = draft.producer || producers[0] || "";
  const commands = offered.filter((item) => item.producer === producer);
  const name = draft.command || commands[0]?.command || "";
  const command = commands.find((item) => item.command === name) ?? null;
  const fields = command
    ? command.options.filter((option) => !option.path_role && option.type !== "object")
    : [];
  const names = new Set(fields.map((option) => option.name));
  const kept = command
    ? Object.fromEntries(Object.entries(draft.options).filter(([option]) => !names.has(option)))
    : draft.options;
  const values = draft.values ?? shownValues(fields, draft.options);
  const options = command ? { ...kept, ...callOptions(fields, values) } : draft.options;
  return {
    offered,
    producers,
    producer,
    commands,
    name,
    command,
    fields,
    names,
    kept,
    values,
    options,
  };
}

/**
 * The values of the option fields from a call's options (`OptionField`): a list
 * without choices as the text typed, e.g. `2025, 2026`.
 */
function shownValues(fields, options) {
  const values = {};
  for (const option of fields) {
    const value = options[option.name];
    if (value === undefined) continue;
    const typed = option.type === "array" && !option.choices.length;
    values[option.name] = typed && Array.isArray(value) ? value.join(", ") : value;
  }
  return values;
}

/**
 * The pattern of an expression one of the patterns writes, else `null`.
 *
 * @param {string} when
 * @returns {typeof FIRST_RULE|null}
 */
function ruleOf(when) {
  const text = when.trim().split(/\s+/).join(" ");
  let found = DAILY.exec(text);
  if (found) return timed({ ...FIRST_RULE, zone: found[3] }, found[1], found[2]);
  found = WEEKLY.exec(text);
  if (found) {
    const rule = { ...FIRST_RULE, pattern: "weekly", weekday: found[1], zone: found[4] };
    return timed(rule, found[2], found[3]);
  }
  found = MONTHLY.exec(text);
  const day = found ? Number(found[1]) : 0;
  if (found && day >= 1 && day <= 28) {
    return timed({ ...FIRST_RULE, pattern: "monthly", day, zone: found[4] }, found[2], found[3]);
  }
  found = HOURLY.exec(text);
  if (found && Number(found[1]) < 60) {
    return { ...FIRST_RULE, pattern: "hourly", minute: Number(found[1]), zone: found[2] };
  }
  return null;
}

/** A pattern at `hour`:`minute`, or `null` for a time no day has. */
function timed(rule, hour, minute) {
  if (Number(hour) > 23 || Number(minute) > 59) return null;
  return { ...rule, time: `${hour.padStart(2, "0")}:${minute}` };
}

/**
 * The expression a pattern writes, in systemd's normalized form; `null` while
 * one of its fields is empty or out of range.
 *
 * @param {typeof FIRST_RULE} rule
 * @returns {string|null}
 */
function whenOf(rule) {
  if (rule.pattern === "hourly") {
    if (!within(rule.minute, 0, 59)) return null;
    return `*-*-* *:${twoDigits(rule.minute)}:00 ${rule.zone}`;
  }
  if (!/^\d{2}:\d{2}$/.test(rule.time)) return null;
  const clock = `${rule.time}:00 ${rule.zone}`;
  if (rule.pattern === "weekly") return `${rule.weekday} *-*-* ${clock}`;
  if (rule.pattern === "monthly") {
    return within(rule.day, 1, 28) ? `*-*-${twoDigits(rule.day)} ${clock}` : null;
  }
  return `*-*-* ${clock}`;
}

function within(value, lowest, highest) {
  return Number.isInteger(value) && value >= lowest && value <= highest;
}

function twoDigits(value) {
  return String(value).padStart(2, "0");
}

/** An entry's fields as `PUT /schedule/{entry}` takes them. */
function entryOf(item) {
  return Object.fromEntries(ENTRY_FIELDS.map((field) => [field, item[field]]));
}

/** The name of the entry `id`, or the id of an entry the schedule no longer has. */
function entryName(items, id) {
  return items.find((item) => item.id === id)?.name ?? id;
}
