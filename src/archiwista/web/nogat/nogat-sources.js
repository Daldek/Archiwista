// Nogat GUI kit: the providers' lines on screen (DEV-20.5, DEV-20.7, ECO-064, ECO-068).
// <nogat-sources attribution='[…]' terms-notice='[…]'> once per
// view: a compact strip with the lines the providers require on the product (S, P, PS,
// PP) and the short forms CK, WK, GK, SK and ZK of C, W, G, SG and Z (GK and ZK also of GO
// and ZO, the lines of files as published), each once in the
// order of DEV-20.4, and the button „Źródła i warunki”, which opens a dialog with every
// line. `attribution` and `terms-notice` hold JSON arrays, the API's
// `attribution` and `terms_notice`; the properties `attribution` and `termsNotice` take the
// arrays themselves.
// `screen-lines` (a JSON array; the property `screenLines` takes the array) declares more
// lines for the strip (DEV-20.5, ECO-087), such as the line of a provider the element does
// not know: `{text, short, links}` each, shown after the element's own lines in the order
// declared when `attribution` carries `text` byte for byte, as `short` where given, its
// `links` ([word, address] pairs) linking words of it, else with its addresses linked.
// On a phone (up to 860 px, ECO-080) the strip is one line, its lines cut with an
// ellipsis, and the button „więcej” unfolds it in place while they do not fit; the
// property `expanded` (attribute `expanded`) is that state, `clipped` marks a cut line.
// `fillSources(container, {attribution, termsNotice})` writes the same full
// content into a welcome window of the GUI's own.
// No shadow DOM: the page's stylesheet nogat-sources.css styles it with the tokens.
// Archiwista's own code (A-ADR-069): change it here.

/** The lines of DEV §20 the element recognises, byte for byte; `<name>` stands for a value. */
export const LINES = {
  S: "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy",
  P: "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone",
  PS: "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy, dane pochodzą ze strony https://klimat.imgw.pl/opady-maksymalne",
  PP: "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego pochodzące ze strony https://klimat.imgw.pl/opady-maksymalne zostały przetworzone",
  C: "Źródło danych: Český hydrometeorologický ústav (ČHMÚ), https://opendata.chmi.cz, licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)",
  CK: "Źródło: ČHMÚ, CC BY 4.0",
  CP: "Dane ČHMÚ zostały przetworzone",
  W: "Źródło danych: Państwowy Instytut Geologiczny – Państwowy Instytut Badawczy (PIG-PIB), Monitoring Wód Podziemnych państwowej służby geologicznej (wytworzono `<period>`, pozyskano `<date>`), licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)",
  WK: "Źródło: PIG-PIB, CC BY 4.0",
  WP: "Dane PIG-PIB zostały przetworzone",
  GO: "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, `<products>` (wytworzono `<period>`, pozyskano `<date>`); pliki w postaci opublikowanej przez GUGiK, bez zmian",
  G: "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, `<products>` (wytworzono `<period>`, pozyskano `<date>`); dane przetworzone",
  GK: "Źródło: GUGiK (`<products>`)",
  SG: "Źródło: ISRIC – World Soil Information, SoilGrids, licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); dane przetworzone",
  SK: "Źródło: ISRIC SoilGrids, CC BY 4.0",
  ZO: "Źródło: Český úřad zeměměřický a katastrální (ČÚZK), `<products>` (pozyskano `<date>`), licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); pliki w postaci opublikowanej przez ČÚZK, bez zmian",
  Z: "Źródło: Český úřad zeměměřický a katastrální (ČÚZK), `<products>` (pozyskano `<date>`), licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); dane przetworzone",
  ZK: "Źródło: ČÚZK, CC BY 4.0",
};

/** The full lines shown on screen, in the order of DEV-20.4, and the line each is shown as. */
const SCREEN = { S: "S", P: "P", PS: "PS", PP: "PP", C: "CK", W: "WK", GO: "GK", G: "GK", SG: "SK", ZO: "ZK", Z: "ZK" };

const LICENCE = "https://creativecommons.org/licenses/by/4.0/";

/** Links of the short forms: their words and the addresses they open. */
const SHORT_LINKS = {
  CK: [
    ["ČHMÚ", "https://opendata.chmi.cz"],
    ["CC BY 4.0", LICENCE],
  ],
  WK: [
    ["PIG-PIB", "https://www.pgi.gov.pl/psh"],
    ["CC BY 4.0", LICENCE],
  ],
  SK: [["CC BY 4.0", LICENCE]],
  ZK: [["CC BY 4.0", LICENCE]],
};

/** A value in a line of LINES, as DEV §20 writes it. */
const VALUE = /`<([a-z]+)>`/g;

/**
 * The pattern of a line of LINES: its text byte for byte, each value any text.
 *
 * @param {string} line a line of LINES
 * @returns {RegExp} the pattern, with a named group for each value
 */
function pattern(line) {
  const parts = line
    .split(VALUE)
    .map((part, i) => (i % 2 ? `(?<${part}>.+?)` : part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  return new RegExp(`^${parts.join("")}$`);
}

const PATTERNS = Object.fromEntries(
  Object.keys(SCREEN).map((mark) => [mark, pattern(LINES[mark])]),
);

/** The element's own texts, in Polish. */
export const SOURCES_TEXTS = {
  strip: "Źródła danych",
  button: "Źródła i warunki",
  title: "Źródła danych i warunki korzystania",
  intro:
    "Dane i wyniki pokazane w aplikacji pochodzą od dostawców wymienionych poniżej. Pliki, eksporty i obrazy z aplikacji zawierają te informacje w pełnym brzmieniu.",
  attribution: "Źródła danych",
  termsNotice: "Warunki korzystania z danych",
  unfold: "więcej",
  fold: "zwiń",
  close: "Zamknij",
};

const URL_IN_TEXT = /https?:\/\/[^\s()]+[^\s().,;:]/g;

let counter = 0;

/**
 * An array, or the array the JSON text of one gives; anything else gives null.
 *
 * @param {unknown} value an array or the JSON text of one
 * @returns {unknown[]|null} the array
 */
function array(value) {
  if (typeof value !== "string") return Array.isArray(value) ? value : null;
  try {
    const list = JSON.parse(value);
    return Array.isArray(list) ? list : null;
  } catch {
    return null;
  }
}

/**
 * Strings of a JSON array, each once in their order; old CP lines count as the
 * canonical CP (DEV-20.4). Anything other than an array gives none.
 *
 * @param {unknown} value an array or the JSON text of one
 * @returns {string[]} the lines
 */
export function lines(value) {
  return [...new Set(
    (array(value) ?? [])
      .filter((line) => typeof line === "string" && line.trim() !== "")
      .map((line) => (/^Dane ČHMÚ zostały przetworzone \(.*\)$/.test(line) ? LINES.CP : line)),
  )];
}

/**
 * The lines a GUI declares for its strip (`screen-lines`), each text once in their order:
 * `{text, short, links}` with a non-empty `text`, `short` a non-empty text or null, and
 * `links` the pairs of a non-empty word and its http(s) address resolved against the page.
 * An item without a text, and anything other than an array, gives none.
 *
 * @param {unknown} value an array or the JSON text of one
 * @returns {{text: string, short: string|null, links: string[][]}[]} the declared lines
 */
function declared(value) {
  const found = new Map();
  for (const item of array(value) ?? []) {
    const text = item?.text;
    if (typeof text !== "string" || text.trim() === "" || found.has(text)) continue;
    const form = typeof item.short === "string" && item.short.trim() !== "" ? item.short : null;
    const links = (Array.isArray(item.links) ? item.links : [])
      .filter((pair) => Array.isArray(pair) && typeof pair[0] === "string" && pair[0] !== "")
      .map(([word, address]) => [word, web(address)])
      .filter(([, href]) => href !== null);
    found.set(text, { text, short: form, links });
  }
  return [...found.values()];
}

/**
 * The lines of the strip found among the full lines, in the order of DEV-20.4: the mark of
 * each full line shown and the text it is shown as, C, W, GO, G, SG, ZO and Z in their short
 * forms. The lines of one short form give it once, its values joining theirs with „, ”, each
 * once, so every GO and G of the view gives one GK naming all their products.
 *
 * @param {string[]} attribution the full lines a product carries
 * @returns {{mark: string, shown: string, text: string}[]} the lines of the strip
 */
function onScreen(attribution) {
  const found = new Map();
  for (const [mark, shown] of Object.entries(SCREEN)) {
    const matches = attribution.map((line) => PATTERNS[mark].exec(line)).filter(Boolean);
    if (!matches.length) continue;
    const same = found.get(shown);
    if (same) same.matches.push(...matches);
    else found.set(shown, { mark, matches });
  }
  return [...found].map(([shown, { mark, matches }]) => {
    const text = LINES[shown].replace(VALUE, (_, name) =>
      [...new Set(matches.flatMap((match) => match.groups[name].split(", ")))].join(", "),
    );
    return { mark, shown, text };
  });
}

/**
 * The marks of the full lines shown on screen, in the order of DEV-20.4; a line other than
 * S, P, PS, PP, C, W, GO, G, SG, ZO and Z (M, CP, WP, another provider's) stays in the dialog
 * unless the GUI declares it for the strip (`screen-lines`), which this function does not
 * read.
 *
 * @param {string[]} attribution the full lines a product carries
 * @returns {string[]} the marks, C, W, GO, G, SG, ZO and Z standing for their short forms, one
 *   mark for each
 */
export function screenMarks(attribution) {
  return onScreen(attribution).map(({ mark }) => mark);
}

/**
 * The declared lines the strip shows: those whose text the full lines carry byte for byte
 * and that the element does not show itself, in the order declared (DEV-20.5).
 *
 * @param {string[]} attribution the full lines a product carries
 * @param {{text: string}[]} declarations the lines the GUI declares for its strip
 * @returns {{text: string, short: string|null, links: string[][]}[]} the lines shown
 */
function declaredOnScreen(attribution, declarations) {
  const own = Object.values(PATTERNS);
  return declarations.filter(
    ({ text }) => attribution.includes(text) && !own.some((pattern) => pattern.test(text)),
  );
}

/**
 * An address resolved against the page, or null unless it is http or https.
 *
 * @param {unknown} address an absolute address or a path
 * @returns {string|null} the resolved address
 */
export function web(address) {
  let url;
  try {
    url = new URL(String(address), globalThis.location?.href);
  } catch {
    return null;
  }
  return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
}

function link(text, href) {
  const a = document.createElement("a");
  a.href = href;
  a.textContent = text;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

/** The nodes of a line, its http(s) addresses as links; the text stays byte for byte. */
function linked(text) {
  const nodes = [];
  let at = 0;
  for (const match of text.matchAll(URL_IN_TEXT)) {
    if (match.index > at) nodes.push(document.createTextNode(text.slice(at, match.index)));
    nodes.push(link(match[0], match[0]));
    at = match.index + match[0].length;
  }
  if (at < text.length) nodes.push(document.createTextNode(text.slice(at)));
  return nodes;
}

/**
 * The nodes of a short form, its words linked to their addresses, each at its next
 * occurrence; a word the rest of the text lacks stays unlinked.
 */
function short(text, words) {
  const nodes = [];
  let rest = text;
  for (const [word, href] of words) {
    const at = rest.indexOf(word);
    if (at < 0) continue;
    nodes.push(document.createTextNode(rest.slice(0, at)), link(word, href));
    rest = rest.slice(at + word.length);
  }
  if (rest) nodes.push(document.createTextNode(rest));
  return nodes;
}

/** A line of the strip: its `words` linked where given, else its http(s) addresses. */
function stripLine(text, words) {
  const line = document.createElement("span");
  line.className = "nogat-sources-line";
  line.append(...(words?.length ? short(text, words) : linked(text)));
  return line;
}

function section(heading, items, headingId) {
  const part = document.createElement("section");
  const title = document.createElement("h3");
  title.textContent = heading;
  if (headingId) title.id = headingId;
  const list = document.createElement("ul");
  for (const text of items) {
    const item = document.createElement("li");
    item.append(...linked(text));
    list.append(item);
  }
  part.append(title, list);
  return part;
}

/**
 * Fill a container with every line: the dialog's content, for a GUI's own
 * welcome window. The container's children are replaced.
 *
 * @param {Element} container where the content goes
 * @param {{attribution?: unknown, termsNotice?: unknown}} sources
 *   the full lines and the terms lines
 * @returns {Element} the container
 */
export function fillSources(container, { attribution, termsNotice } = {}) {
  const full = lines(attribution);
  const notice = lines(termsNotice);
  const intro = document.createElement("p");
  intro.className = "nogat-sources-intro";
  intro.textContent = SOURCES_TEXTS.intro;
  const parts = [intro];
  if (full.length) parts.push(section(SOURCES_TEXTS.attribution, full));
  if (notice.length) parts.push(section(SOURCES_TEXTS.termsNotice, notice));
  container.classList.add("nogat-sources-content");
  container.replaceChildren(...parts);
  return container;
}

/** The custom element `<nogat-sources>`. */
export class NogatSources extends HTMLElement {
  static observedAttributes = ["attribution", "terms-notice", "screen-lines"];

  constructor() {
    super();
    this._attribution = null;
    this._termsNotice = null;
    this._screenLines = null;
    this._id = `nogat-sources-${++counter}`;
  }

  /** @returns {string[]} the full lines */
  get attribution() {
    return lines(this._attribution ?? this.getAttribute("attribution"));
  }

  /** @param {string[]|null} value the full lines, as the API's `attribution` */
  set attribution(value) {
    this._attribution = value;
    if (this.isConnected) this.render();
  }

  /** @returns {string[]} the terms lines */
  get termsNotice() {
    return lines(this._termsNotice ?? this.getAttribute("terms-notice"));
  }

  /** @param {string[]|null} value the terms lines, as the API's `terms_notice` */
  set termsNotice(value) {
    this._termsNotice = value;
    if (this.isConnected) this.render();
  }

  /** @returns {{text: string, short: string|null, links: string[][]}[]} the declared lines */
  get screenLines() {
    return declared(this._screenLines ?? this.getAttribute("screen-lines"));
  }

  /** @param {object[]|null} value the lines declared for the strip, as `screen-lines` */
  set screenLines(value) {
    this._screenLines = value;
    if (this.isConnected) this.render();
  }

  /** @returns {boolean} whether the dialog is shown */
  get isOpen() {
    return Boolean(this.querySelector("dialog")?.open);
  }

  /** @returns {boolean} whether the strip is unfolded on a phone */
  get expanded() {
    return this.hasAttribute("expanded");
  }

  /** @param {boolean} value unfold (true) or fold (false) the strip on a phone */
  set expanded(value) {
    this.toggleAttribute("expanded", Boolean(value));
    const toggle = this.querySelector(".nogat-sources-toggle");
    if (toggle) {
      toggle.textContent = value ? SOURCES_TEXTS.fold : SOURCES_TEXTS.unfold;
      toggle.setAttribute("aria-expanded", String(Boolean(value)));
    }
    this._measure();
  }

  connectedCallback() {
    this._resized ??= new ResizeObserver(() => this._measure());
    // a dialog moved with the element counts as open, but is no longer modal
    this.replaceChildren();
    this.render();
  }

  disconnectedCallback() {
    this._resized?.disconnect();
  }

  /** Mark the strip `clipped` while its folded line cuts the lines. */
  _measure() {
    const shown = this.querySelector(".nogat-sources-lines");
    if (!shown || this.expanded) return;
    this.toggleAttribute("clipped", shown.scrollWidth > shown.clientWidth);
  }

  attributeChangedCallback() {
    if (this.isConnected) this.render();
  }

  /** Open the dialog; fires `nogat-sources-open`. */
  open() {
    const dialog = this.querySelector("dialog");
    if (!dialog || dialog.open) return;
    dialog.showModal();
    dialog.querySelector(".nogat-sources-close")?.focus();
    this.dispatchEvent(new CustomEvent("nogat-sources-open", { bubbles: true }));
  }

  /** Close the dialog; focus returns to the button. */
  close() {
    this.querySelector("dialog")?.close();
  }

  /** Draw the strip and the dialog from the lines; an open dialog stays open. */
  render() {
    const full = this.attribution;
    const notice = this.termsNotice;
    this._resized?.disconnect();
    this.removeAttribute("clipped");
    this.hidden = full.length === 0 && notice.length === 0;
    if (this.hidden) {
      this.replaceChildren();
      return;
    }

    const strip = document.createElement("p");
    strip.className = "nogat-sources-strip";
    strip.setAttribute("aria-label", SOURCES_TEXTS.strip);
    const shown = document.createElement("span");
    shown.className = "nogat-sources-lines";
    shown.id = `${this._id}-lines`;
    for (const { shown: mark, text } of onScreen(full)) {
      shown.append(stripLine(text, SHORT_LINKS[mark]), " ");
    }
    for (const line of declaredOnScreen(full, this.screenLines)) {
      shown.append(stripLine(line.short ?? line.text, line.links), " ");
    }
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "nogat-sources-toggle";
    toggle.textContent = this.expanded ? SOURCES_TEXTS.fold : SOURCES_TEXTS.unfold;
    toggle.setAttribute("aria-expanded", String(this.expanded));
    toggle.setAttribute("aria-controls", shown.id);
    toggle.addEventListener("click", () => {
      this.expanded = !this.expanded;
    });
    const button = document.createElement("button");
    button.type = "button";
    button.className = "nogat-sources-more";
    button.textContent = SOURCES_TEXTS.button;
    button.setAttribute("aria-haspopup", "dialog");
    button.setAttribute("aria-controls", this._id);
    button.addEventListener("click", () => this.open());
    strip.append(shown, toggle, " ", button);

    const open = this.querySelector("dialog[open]");
    if (open) {
      this.querySelector(".nogat-sources-strip").replaceWith(strip);
      fillSources(open.querySelector(".nogat-sources-content"), { attribution: full, termsNotice: notice });
      // a focused link of the former lines is gone
      if (!open.contains(document.activeElement)) open.querySelector(".nogat-sources-close").focus();
    } else {
      this.replaceChildren(strip, this._dialog(full, notice));
    }
    this._resized?.observe(shown);
    this._measure();
  }

  _dialog(full, notice) {
    const dialog = document.createElement("dialog");
    dialog.className = "nogat-sources-dialog";
    dialog.id = this._id;
    dialog.setAttribute("aria-labelledby", `${this._id}-title`);
    const head = document.createElement("header");
    const title = document.createElement("h2");
    title.id = `${this._id}-title`;
    title.textContent = SOURCES_TEXTS.title;
    const close = document.createElement("button");
    close.type = "button";
    close.className = "nogat-sources-close";
    close.textContent = SOURCES_TEXTS.close;
    close.addEventListener("click", () => this.close());
    head.append(title, close);
    const body = document.createElement("div");
    fillSources(body, { attribution: full, termsNotice: notice });
    dialog.append(head, body);

    dialog.addEventListener("keydown", (event) => {
      if (event.key !== "Tab") return;
      const stops = [...dialog.querySelectorAll("a[href], button")];
      const first = stops[0];
      const last = stops[stops.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    });
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) this.close();
    });
    dialog.addEventListener("close", () => {
      this.querySelector(".nogat-sources-more")?.focus();
      this.dispatchEvent(new CustomEvent("nogat-sources-close", { bubbles: true }));
    });
    return dialog;
  }
}

if (!customElements.get("nogat-sources")) customElements.define("nogat-sources", NogatSources);
