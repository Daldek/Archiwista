/**
 * The choice of one variable of a dataset by its name: "Kolor punktów" of the map,
 * "Wiersz stacji" of the Timeline, „Zmienna” of a chart and of a comparison.
 *
 * A few variables are chips or segments; the names of more would fill the screen
 * (half-year characteristics have 27), so they are a list to unfold.
 */

import { unitText } from "../format.js";
import { t, variableTitle } from "../labels/index.js";
import { html, Seg, useId } from "../ui.js";

/** The most variables shown side by side. */
const SIDE_BY_SIDE = 6;

/**
 * Chips of the variables, the chosen one pressed, or their list.
 *
 * @param {{label: string, title: string, className: string,
 *   variables: import("../types.js").DatasetVariable[], value: string|null,
 *   onChoose: (key: string) => void}} props - `title`: the text of a chip's title, with
 *   `{variable}` and `{unit}`.
 */
export function VariableChips({ label, title, className, variables, value, onChoose }) {
  if (variables.length > SIDE_BY_SIDE) {
    return html`<${VariableList} label=${label} variables=${variables} value=${value} onChoose=${onChoose} />`;
  }
  return html`<div class=${`chip-row ${className}`} role="group" aria-label=${label}>
    <span class="variable-label" aria-hidden="true">${label}:</span>
    ${variables.map((item) => {
      const on = item.key === value;
      return html`<button type="button" key=${item.key} class=${`chip${on ? " on" : ""}`}
        aria-pressed=${on ? "true" : "false"}
        title=${t(title, { variable: variableTitle(item), unit: unitText(item.unit) })}
        onClick=${() => onChoose(item.key)}>${item.name}</button>`;
    })}
  </div>`;
}

/**
 * Segments of the variables, or their list.
 *
 * @param {{label: string, variables: Array<{key: string, name: string}>, value: string,
 *   onChoose: (key: string) => void}} props
 */
export function VariableSeg({ label, variables, value, onChoose }) {
  if (variables.length > SIDE_BY_SIDE) {
    return html`<${VariableList} label=${label} variables=${variables} value=${value} onChoose=${onChoose} />`;
  }
  return html`<${Seg} small label=${label} value=${value} onChange=${onChoose}
    options=${variables.map((item) => ({ value: item.key, label: item.name }))} />`;
}

/** The variables as a list to unfold. */
function VariableList({ label, variables, value, onChoose }) {
  const id = useId();
  return html`<label class="variable-list" for=${id}>
    <span class="variable-label">${label}:</span>
    <select id=${id} value=${value} onChange=${(event) => onChoose(event.currentTarget.value)}>
      ${variables.map((item) => html`<option value=${item.key} key=${item.key}>${item.name}</option>`)}
    </select>
  </label>`;
}
