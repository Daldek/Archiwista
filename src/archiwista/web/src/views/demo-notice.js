/**
 * The notice of a demo (A-ADR-074): what the deployment's file says, shown at every
 * visit before anything else of the page loads, and again from the top bar.
 *
 * The server gives the text as blocks (`GET /session`, `demo.notice`), never as markup:
 * each part is put in as text, so nothing in the file can add an element, and a link
 * goes only to `http`, `https` or `mailto`. Nothing about the visit is kept.
 *
 * Both screens are a `div`, as every first screen: Preact takes over the page's
 * loading placeholder (`.boot`) only as the same element, and would leave it otherwise.
 */

import { demo as L } from "../labels/demo.js";
import { T } from "../labels/index.js";
import { html, Icon, Logo, Modal, ProblemView, useEffect, useRef, useState } from "../ui.js";
import { demoSite } from "../demo.js";

const TARGET = /^(https?:\/\/|mailto:)/;

/**
 * The page a visit opens with: the notice and the way on.
 *
 * @param {{onContinue: () => void}} props
 */
export function DemoNotice({ onContinue }) {
  const heading = useRef(null);
  useEffect(() => heading.current.focus(), []);
  return html`<div class="session-screen demo-screen">
    <section class="session-card demo-notice" aria-label=${L.notice.label} tabindex="-1" ref=${heading}>
      <div class="brand"><${Logo} /><span>${T.shell.brand}</span></div>
      <${Notice} />
      <div class="demo-notice-actions">
        <button type="button" class="btn primary" onClick=${onContinue}>${L.notice.enter}</button>
      </div>
    </section>
  </div>`;
}

/** The page of a demo that cannot show its notice, or anything else. */
export function DemoClosed({ problem }) {
  return html`<div class="session-screen demo-screen">
    <section class="session-card">
      <div class="brand"><${Logo} /><span>${T.shell.brand}</span></div>
      <${ProblemView} problem=${problem} compact />
      <button type="button" class="btn primary" onClick=${() => location.reload()}>
        <${Icon} name="rotate" />${T.common.actions.retry}</button>
    </section>
  </div>`;
}

/** „Wersja demonstracyjna” of the top bar: the notice again. */
export function DemoButton() {
  const [open, setOpen] = useState(false);
  const button = useRef(null);
  const close = () => {
    setOpen(false);
    button.current.focus();
  };
  return html`<button type="button" ref=${button} class="btn sm demo-chip" aria-haspopup="dialog"
      title=${L.chip_title} aria-label=${L.chip} onClick=${() => setOpen(true)}>
      <${Icon} name="info" size=${15} /><span class="demo-chip-text">${L.chip}</span>
    </button>
    ${open
      ? html`<${Modal} label=${L.notice.label} onClose=${close}>
          <div class="demo-notice"><${Notice} /></div>
          <div class="modal-actions">
            <button type="button" class="btn primary" onClick=${close}>${T.common.actions.close}</button>
          </div>
        </${Modal}>`
      : null}`;
}

function Notice() {
  return demoSite().notice.map((block, index) => html`<${Block} key=${index} block=${block} />`);
}

function Block({ block }) {
  if (block.kind === "heading") {
    const tag = `h${block.level}`;
    return html`<${tag}><${Spans} spans=${block.spans} /></${tag}>`;
  }
  if (block.kind === "list") {
    return html`<ul>${block.items.map((spans, index) => html`<li key=${index}><${Spans} spans=${spans} /></li>`)}</ul>`;
  }
  const text = html`<p><${Spans} spans=${block.spans} /></p>`;
  return block.kind === "quote" ? html`<blockquote>${text}</blockquote>` : text;
}

function Spans({ spans }) {
  return spans.map(({ text, href }) =>
    href !== null && TARGET.test(href)
      ? html`<a href=${href} target="_blank" rel="noopener noreferrer">${text}</a>`
      : text,
  );
}
