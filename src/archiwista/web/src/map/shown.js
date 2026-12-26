/**
 * What the map shows of the store: nothing until a person chooses (docs/SPEC.md 6.3).
 *
 * The map opens without outlines and stations. „Produkt i filtry” switches one product on
 * and off (`product`) or „Pokaż wszystko” (`show=all`); a search, a unit or a project of the
 * address names files, so it shows them too. The other filters only narrow what is chosen.
 * The browser keeps the choice, as it does the panels' widths, and a map opened without one
 * starts with it.
 */

const STORAGE = "archiwista:map-shown";
/** Address parameter of „Pokaż wszystko”, with the value `SHOW_ALL`. */
export const SHOW_PARAM = "show";
export const SHOW_ALL = "all";
/** The filters that name files by themselves. */
const NAMING = ["product", "unit", "q", "project"];

/**
 * A choice of what the map shows: a product, `show` for everything, neither for nothing.
 *
 * @typedef {{product?: string, show?: string}} Shown
 */

/**
 * Whether an address draws the outlines of files.
 *
 * @param {Object<string, string>} params
 * @returns {boolean}
 */
export function isShown(params) {
  return showsAll(params) || NAMING.some((name) => params[name]);
}

/**
 * Whether an address shows every product.
 *
 * @param {Object<string, string>} params
 * @returns {boolean}
 */
export function showsAll(params) {
  return params[SHOW_PARAM] === SHOW_ALL && !params.product;
}

/**
 * Keep a person's choice for the next map.
 *
 * @param {Shown} choice
 */
export function rememberShown(choice) {
  try {
    if (choice.product || choice.show) localStorage.setItem(STORAGE, JSON.stringify(choice));
    else localStorage.removeItem(STORAGE);
  } catch {
    // Private mode: the choice lasts for this page only.
  }
}

/**
 * The choice kept.
 *
 * @returns {Shown}
 */
export function rememberedShown() {
  try {
    const kept = JSON.parse(localStorage.getItem(STORAGE));
    if (typeof kept?.product === "string") return { product: kept.product };
    return kept?.show === SHOW_ALL ? { show: SHOW_ALL } : {};
  } catch {
    return {};
  }
}
