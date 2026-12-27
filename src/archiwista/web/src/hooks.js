/**
 * Hooks shared by views: data from the API, data read again while the page is
 * visible, a call of one control, media queries and element sizes.
 */

import { useEffect, useLayoutEffect, useRef, useState } from "../vendor/preact/hooks.mjs";

/** Phone layout below this width: panels as bottom sheets, navigation at the bottom. */
export const NARROW = "(max-width: 860px)";
/** How soon `usePolled` reads again while something waits or runs, and otherwise. */
const BUSY_MS = 2000;
const IDLE_MS = 15000;

/**
 * Load data for a component; reload when `deps` change or on demand.
 *
 * @template R
 * @param {(signal: AbortSignal) => Promise<R>} load - Reads the data, usually one
 *   `api.js` call given the signal.
 * @param {Array<*>} deps - Values the data depends on.
 * @returns {{data: R|undefined, error: import("./api.js").ApiError|undefined,
 *   loading: boolean, reload: () => void}} The last data stays while reloading
 *   and after a failed reload.
 */
export function useResource(load, deps) {
  const [state, setState] = useState({ data: undefined, error: undefined, loading: true });
  const [round, setRound] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setState((previous) => ({ ...previous, loading: true }));
    load(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setState({ data, error: undefined, loading: false });
      },
      (error) => {
        if (!controller.signal.aborted) {
          setState((previous) => ({ data: previous.data, error, loading: false }));
        }
      },
    );
    return () => controller.abort();
  }, [...deps, round]);
  return { ...state, reload: () => setRound((n) => n + 1) };
}

/**
 * Whether a resource of `useResource` was answered once: its data or its error is known.
 *
 * @param {{data?: *, error?: *}} resource
 */
export function answered(resource) {
  return resource.data !== undefined || resource.error !== undefined;
}

/**
 * Whether controls may be shown: from the first time `known` holds on. An answer that adds
 * a field above them would move them from under a press, so they wait for the first ones;
 * a later reading keeps what is shown.
 *
 * @param {boolean} known
 * @returns {boolean}
 */
export function useReady(known) {
  const ready = useRef(false);
  if (known) ready.current = true;
  return ready.current;
}

/**
 * A call of one control: `busy` while it runs, then its answer (`done`,
 * `value`) or its refusal (`problem`, the API's problem).
 *
 * @returns {{busy: boolean, done: boolean, value: *, problem: object|null,
 *   run: (call: () => Promise<*>) => Promise<{value: *}|null>}} `run`
 *   resolves to `{value}`, or `null` when the API refused; other errors are
 *   thrown.
 */
export function useAction() {
  const [state, setState] = useState({ busy: false, done: false, value: null, problem: null });
  const run = async (call) => {
    setState({ busy: true, done: false, value: null, problem: null });
    try {
      const value = await call();
      setState({ busy: false, done: true, value, problem: null });
      return { value };
    } catch (error) {
      if (!error.problem) throw error;
      setState({ busy: false, done: false, value: null, problem: error.problem });
      return null;
    }
  };
  return { ...state, run };
}

/**
 * Data of the API read again while the page is visible: every 2 s while
 * `busy` finds that something waits or runs, else every 15 s, and at once
 * when the page shows again; `refresh` reads it at once (after a change).
 *
 * @template R
 * @param {(signal: AbortSignal) => Promise<R>} read - Reads the data, usually one
 *   `api.js` call given the signal.
 * @param {(data: R) => boolean} busy - Whether the data will change soon.
 * @param {Array<*>} deps - Values `read` depends on: a change reads at once.
 * @returns {{data: R|null, problem: import("./types.js").Problem|null,
 *   refresh: () => void}} The last data stays after a failed read, beside its
 *   problem.
 */
export function usePolled(read, busy, deps) {
  const [state, setState] = useState({ data: null, problem: null });
  const [round, setRound] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let stopped = false;
    let reading = false;
    let timer = null;
    const look = async () => {
      clearTimeout(timer);
      timer = null;
      if (stopped || reading || document.visibilityState !== "visible") return;
      reading = true;
      let data = null;
      try {
        data = await read(controller.signal);
        if (!stopped) setState({ data, problem: null });
      } catch (error) {
        if (stopped) return;
        if (!error.problem) throw error;
        setState((now) => ({ ...now, problem: error.problem }));
      } finally {
        reading = false;
      }
      if (stopped) return;
      timer = setTimeout(look, data !== null && busy(data) ? BUSY_MS : IDLE_MS);
    };
    look();
    document.addEventListener("visibilitychange", look);
    return () => {
      stopped = true;
      clearTimeout(timer);
      controller.abort();
      document.removeEventListener("visibilitychange", look);
    };
  }, [...deps, round]);
  return { ...state, refresh: () => setRound((n) => n + 1) };
}

/**
 * Whether a media query matches, following its changes.
 *
 * @param {string} query - E.g. `NARROW`.
 * @returns {boolean}
 */
export function useMedia(query) {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const list = window.matchMedia(query);
    const change = () => setMatches(list.matches);
    change();
    list.addEventListener("change", change);
    return () => list.removeEventListener("change", change);
  }, [query]);
  return matches;
}

/**
 * The size of an element, following its changes (`ResizeObserver`).
 *
 * @param {Element|null} element - Given by a callback ref, e.g.
 *   `const [box, setBox] = useState(null)` and `ref=${setBox}`.
 * @returns {{width: number, height: number}} Its client size in px; zero
 *   until the element is laid out.
 */
export function useSize(element) {
  const [size, setSize] = useState({ width: 0, height: 0 });
  useLayoutEffect(() => {
    if (!element) return undefined;
    const measure = () => {
      const width = element.clientWidth;
      const height = element.clientHeight;
      setSize((previous) => (previous.width === width && previous.height === height ? previous : { width, height }));
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [element]);
  return size;
}
