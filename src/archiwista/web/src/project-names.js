/**
 * Names of the projects the session sees, for „Zadania” and „Dziennik”, whose answers
 * name a project by an id.
 */

import { listProjects } from "./api.js";
import { useResource } from "./hooks.js";
import { useMemo } from "./ui.js";

/**
 * The name of a project by each of its ids; `null` of a project deleted, not seen or not
 * read yet.
 *
 * `byAddress` takes the `project` of its address (a job's `params`), made of its name, so
 * an account or a group may have the same id. `byId` takes the stable one of its file,
 * which the `target` of the action log names among accounts, groups and jobs.
 *
 * @returns {{byAddress: (project: string) => string|null, byId: (id: string) => string|null}}
 */
export function useProjectNames() {
  const { data } = useResource((signal) => listProjects({}, { signal }), []);
  return useMemo(() => {
    const items = data?.items ?? [];
    const addresses = new Map(items.map((item) => [item.project, item.name]));
    const ids = new Map(items.map((item) => [item.id, item.name]));
    return {
      byAddress: (project) => addresses.get(project) ?? null,
      byId: (id) => ids.get(id) ?? null,
    };
  }, [data]);
}
