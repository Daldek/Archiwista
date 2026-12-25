/**
 * Names of the projects the session sees, for „Zadania” and „Dziennik”, whose answers
 * name a project by an id.
 */

import { listProjects } from "./api.js";
import { useResource } from "./hooks.js";
import { useMemo } from "./ui.js";

/**
 * The name of a project by either id: `project` of its address (a job's `params`) or the
 * stable one of its file (`target` of the action log).
 *
 * @returns {(id: string) => string|null} `null`: a project deleted, not seen or not
 *   read yet.
 */
export function useProjectNames() {
  const { data } = useResource((signal) => listProjects({}, { signal }), []);
  const names = useMemo(
    () =>
      new Map(
        (data?.items ?? []).flatMap((item) => [
          [item.project, item.name],
          [item.id, item.name],
        ]),
      ),
    [data],
  );
  return (id) => names.get(id) ?? null;
}
