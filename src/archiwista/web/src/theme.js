/**
 * The page's theme (Nogat design/README.md, Theme; A-ADR-068): the system's, light or dark.
 * Nogat's tokens.css follows `prefers-color-scheme` unless `<html>` carries `data-theme`;
 * „Motyw” of the top bar keeps the choice in this browser only, under the kit's key
 * `nogat-theme` (`auto`, `light`, `dark`), and `theme-init.js` sets it again before the first
 * paint of the next page. A change, made here, in another tab of the origin or by the system
 * while it is followed, reaches the listeners of `onThemeChange`: a map then repaints what CSS
 * cannot, its base map and its data layers, in the colours `themeColors` reads from the
 * variables of styles.css.
 */

/** The browser's key of the choice: the kit's, as in Obserwator's and Hydrograf's GUIs. */
export const THEME_KEY = "nogat-theme";
/** The choices, in the order „Motyw” cycles through them. */
export const THEMES = ["auto", "light", "dark"];

const root = document.documentElement;
const system = matchMedia("(prefers-color-scheme: dark)");
const listeners = new Set();
let probe = null;

/**
 * The choice shown: `data-theme` of `<html>`, which theme-init.js set from this browser's.
 *
 * @returns {"auto"|"light"|"dark"} `auto` follows the system.
 */
export function shownTheme() {
  const theme = root.dataset.theme;
  return theme === "light" || theme === "dark" ? theme : "auto";
}

/**
 * The choice after `choice` in „Motyw”'s cycle.
 *
 * @param {string} choice
 * @returns {"auto"|"light"|"dark"}
 */
export function nextTheme(choice) {
  return THEMES[(THEMES.indexOf(choice) + 1) % THEMES.length];
}

/**
 * Show a theme at once and keep the choice in this browser.
 *
 * @param {"auto"|"light"|"dark"} choice - `auto` follows the system.
 */
export function setTheme(choice) {
  show(choice);
  try {
    localStorage.setItem(THEME_KEY, choice);
  } catch {
    // Storage blocked: the choice lasts as long as the page.
  }
  changed();
}

/**
 * Call `listener` after every change of the theme shown.
 *
 * @param {() => void} listener
 * @returns {() => void} Stops the calls.
 */
export function onThemeChange(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/**
 * Colours as the theme shows them now, each computed to sRGB: what a canvas or MapLibre takes,
 * which knows neither `var()` nor `light-dark()`.
 *
 * @param {Object<string, string>} colors - CSS colours by name, e.g.
 *   `{footprint: "var(--map-footprint)"}`.
 * @returns {Object<string, string>} The same names with their computed colours.
 */
export function themeColors(colors) {
  if (!probe) {
    // Rendered, not `display: none`, so `light-dark()` meets the page's color-scheme.
    probe = document.createElement("span");
    probe.className = "visually-hidden";
    probe.setAttribute("aria-hidden", "true");
    document.body.append(probe);
  }
  const computed = {};
  for (const [name, value] of Object.entries(colors)) {
    probe.style.color = "";
    probe.style.color = value;
    computed[name] = getComputedStyle(probe).color;
  }
  probe.style.color = "";
  return computed;
}

function show(choice) {
  if (choice === "light" || choice === "dark") root.dataset.theme = choice;
  else delete root.dataset.theme;
}

/** The choice kept in this browser, as theme-init.js reads it. */
function storedTheme() {
  try {
    return localStorage.getItem(THEME_KEY);
  } catch {
    return null;
  }
}

function changed() {
  for (const listener of [...listeners]) listener();
}

// The system's theme matters only while no choice overrides it.
system.addEventListener("change", () => {
  if (!root.dataset.theme) changed();
});
addEventListener("storage", (event) => {
  if (event.key !== THEME_KEY && event.key !== null) return;
  show(storedTheme());
  changed();
});
