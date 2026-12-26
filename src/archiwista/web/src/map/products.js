/**
 * Products of the index for people (docs/SPEC.md 6.3, SPEC 13 criterion 6): their names
 * come from the API, from one table for every view (`product_name`, `name`); a product of
 * a producer without names has that of its main segment. Nothing is guessed: a product exists only
 * when the index has a file of it.
 */

import { map as L } from "../labels/map.js";

/**
 * The name of a product (`name`: „Stacje hydrologiczne”, „Numeryczny model terenu”),
 * else its biggest segment's name up to the variant details (` · PL-1992 · EVRF2007`).
 *
 * @param {import("../types.js").Product} product
 * @returns {string}
 */
export function productTitle(product) {
  if (!product.product) return L.product.unknown;
  if (product.name) return product.name;
  const main = [...product.segments].sort((a, b) => b.slots - a.slots)[0];
  return (main?.segment.label ?? product.product).split(" · ")[0];
}

/**
 * Names of products by key, for chips, tooltips and the local state.
 *
 * @param {import("../types.js").Product[]} products
 * @returns {Map<string, string>}
 */
export function productNames(products) {
  return new Map(
    products.filter((product) => product.product).map((product) => [product.product, productTitle(product)]),
  );
}

/**
 * Stores holding a product, in the order of the settings.
 *
 * @param {import("../types.js").Product} product
 * @param {string[]} stores - Store ids of the settings.
 * @returns {string[]}
 */
export function productStores(product, stores) {
  const holding = new Set(product.segments.map((segment) => segment.store));
  return stores.filter((store) => holding.has(store));
}

/**
 * The name of a file's product and what its segment adds to it: the words of its variant
 * („zawartość iłu · 0–5 cm · średnia”), else the name of its dataset („Dane hydrologiczne
 * dobowe”).
 *
 * @param {import("../types.js").Segment} segment
 * @returns {{name: string, detail: string|null}}
 */
export function segmentTitle(segment) {
  if (!segment.product_name) return { name: segment.label, detail: null };
  const [dataset, ...words] = segment.label.split(" · ");
  return { name: segment.product_name, detail: words.join(" · ") || dataset };
}
