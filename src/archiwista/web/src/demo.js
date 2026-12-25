/**
 * The demo mode (A-ADR-073): one closed set for anyone, read only.
 *
 * The server says so in the session it gives every visitor (`GET /session`, `demo`),
 * before the shell is drawn, and a page never changes its mode; so `inDemo()` may be
 * asked anywhere, also before a component's hooks. The page then leaves out what the
 * server refuses there: every action, the accounts, the jobs and the views of the store.
 */

import { session } from "./api.js";

/**
 * Whether this page shows a demo.
 *
 * @returns {boolean}
 */
export function inDemo() {
  return Boolean(session()?.demo);
}

/**
 * The project, the set and the notice of the demo, `null` outside it.
 *
 * @returns {{project: string, set: string, notice: import("./types.js").NoticeBlock[]}|null}
 */
export function demoSite() {
  return session()?.demo ?? null;
}
