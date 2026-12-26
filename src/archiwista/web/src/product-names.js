/**
 * Names of products by key for the views whose answers name a product by its key alone:
 * „Zadania” and the requests of a project's set.
 */

import { listProducts, listSources } from "./api.js";
import { useResource } from "./hooks.js";
import { productNames } from "./map/products.js";
import { useMemo } from "./ui.js";

/**
 * The name of a product: of the index, or one whose availability a producer checks.
 *
 * @returns {(product: string) => string} The key itself while the names are read and for
 *   a product nobody names.
 */
export function useProductNames() {
  const products = useResource((signal) => listProducts({}, { signal }), []);
  const sources = useResource((signal) => listSources({ signal }), []);
  const names = useMemo(
    () =>
      new Map([
        ...(sources.data?.items ?? []).flatMap((item) => Object.entries(item.availability_names)),
        ...productNames(products.data?.items ?? []),
      ]),
    [products.data, sources.data],
  );
  return (product) => names.get(product) ?? product;
}
