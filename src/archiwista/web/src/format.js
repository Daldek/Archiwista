/**
 * Polish formatting of values for people (docs/SPEC.md 6.1, A-ADR-016): dates
 * `RRRR.MM.DD` in the interface while the API and files keep ISO, numbers
 * `12 345`, sizes in B, kB, MB, GB and TB, plural forms of counted words.
 * Version labels such as `2025-04-26_82710` are identifiers and are never
 * reformatted.
 */

const INT = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 0 });
const ONE = new Intl.NumberFormat("pl-PL", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});
const CLOCK = new Intl.DateTimeFormat("en-GB", {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;
const UTC_HOUR = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?Z$/;
const EMPTY = "–";
/** Units as people write them. */
const UNITS = { "m3/s": "m³/s", degC: "°C" };

function parts(date) {
  return Object.fromEntries(CLOCK.formatToParts(date).map((p) => [p.type, p.value]));
}

/**
 * A date as `RRRR.MM.DD`.
 *
 * @param {string|null|undefined} iso - `2026-10-18`, or a timestamp shown as
 *   the local date of this computer.
 * @returns {string} The date, or a dash when there is none.
 */
export function day(iso) {
  if (!iso) return EMPTY;
  if (DATE_ONLY.test(iso)) return iso.replaceAll("-", ".");
  const p = parts(new Date(iso));
  return `${p.year}.${p.month}.${p.day}`;
}

/**
 * A unit of a station series: a date as `RRRR.MM.DD`, an hour of an hourly
 * series (a UTC time, `2026-09-15T06:00:00Z`) as `RRRR.MM.DD GG:MM UTC`.
 *
 * @param {string|null|undefined} iso - A date or a UTC time from the API.
 * @returns {string} The unit, or a dash when there is none.
 */
export function unitTime(iso) {
  if (!iso || DATE_ONLY.test(iso)) return day(iso);
  const hour = UTC_HOUR.exec(iso);
  return hour ? `${hour[1]}.${hour[2]}.${hour[3]} ${hour[4]}:${hour[5]} UTC` : day(iso);
}

/**
 * A timestamp as `RRRR.MM.DD GG:MM` in this computer's time zone.
 *
 * @param {string|null|undefined} iso - ISO 8601 timestamp from the API.
 * @returns {string} The local time, or a dash when there is none.
 */
export function stamp(iso) {
  if (!iso) return EMPTY;
  const p = parts(new Date(iso));
  return `${p.year}.${p.month}.${p.day} ${p.hour}:${p.minute}`;
}

/**
 * A whole number with Polish digit grouping, e.g. `12 345`.
 *
 * @param {number|null|undefined} n
 * @returns {string}
 */
export function int(n) {
  return n === null || n === undefined ? EMPTY : INT.format(n);
}

/**
 * A size in decimal units, e.g. `640 B`, `5,4 kB`, `37,8 MB`.
 *
 * @param {number|null|undefined} bytes
 * @returns {string}
 */
export function size(bytes) {
  if (bytes === null || bytes === undefined) return EMPTY;
  if (bytes >= 1e12) return `${ONE.format(bytes / 1e12)} TB`;
  if (bytes >= 1e9) return `${ONE.format(bytes / 1e9)} GB`;
  if (bytes >= 1e6) return `${ONE.format(bytes / 1e6)} MB`;
  if (bytes >= 1000) return `${ONE.format(bytes / 1e3)} kB`;
  return `${int(bytes)} B`;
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
 * The Polish form of a word for a count.
 *
 * @param {number} n - Count.
 * @param {string[]} forms - `[one, few, many]`, e.g. `["kampania", "kampanie",
 *   "kampanii"]`.
 * @returns {string} The form only: `plural(5, forms)` is `"kampanii"`.
 */
export function plural(n, [one, few, many]) {
  if (n === 1) return one;
  const units = n % 10;
  const tens = n % 100;
  if (units >= 2 && units <= 4 && !(tens >= 12 && tens <= 14)) return few;
  return many;
}

/**
 * A count with its word, e.g. `count(2, forms)` is `"2 kampanie"`.
 *
 * @param {number} n
 * @param {string[]} forms - `[one, few, many]`.
 * @returns {string}
 */
export function count(n, forms) {
  return `${int(n)} ${plural(n, forms)}`;
}
