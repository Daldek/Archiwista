/**
 * The names of a project's folders by its card's `layout` (`ProjectCard`,
 * `ProjectItem`), as archiwista/project_layout.py names them: `en` for a
 * project created or migrated by Archiwista 0.5.1 (`areas/`, `exports/`,
 * `data/`, `.versions/` with `snapshot.json`), `pl` for one still in the names
 * of 0.5.0 (`obszary/`, `eksport/`, `dane/`, `.wersje/` with `migawka.json`).
 * The texts that name a folder take these as placeholders, so each project's
 * dialogs name its own folders.
 */

const FOLDERS = {
  en: {
    areas: "areas",
    exports: "exports",
    data: "data",
    snapshots: ".versions",
    snapshot_file: "snapshot.json",
  },
  pl: {
    areas: "obszary",
    exports: "eksport",
    data: "dane",
    snapshots: ".wersje",
    snapshot_file: "migawka.json",
  },
};

/**
 * The folder names of a project in a layout, as label placeholders.
 *
 * @param {"en"|"pl"} layout - The card's `layout`.
 * @returns {{areas: string, exports: string, data: string, snapshots: string,
 *   snapshot_file: string}}
 */
export function projectFolders(layout) {
  return FOLDERS[layout];
}
