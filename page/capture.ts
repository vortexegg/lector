// Captures the page as HTML that replays offline with the same text showing. The page's own
// style sheets and scripts won't load in a replay, so the copy records each element's computed
// display, visibility and fixed or sticky position as attributes, re-applied by style rules, and
// leaves out scripts and event-handler attributes. It keeps the page's JSON-LD, which is data
// that Readability reads, not code. It reads the live page and changes nothing in it. The build
// calls `capture()` and makes its answer, as JSON, the script's completion value.

const HIDDEN = "data-lector-hidden";
const SHOWN = "data-lector-shown";
const DISPLAY = "data-lector-display";
const POSITION = "data-lector-position";
const RULES =
  `[${HIDDEN}=display] { display: none !important; }` +
  ` [${HIDDEN}=visibility] { visibility: hidden !important; }` +
  ` [${SHOWN}] { visibility: visible !important; }` +
  ` [${POSITION}=fixed] { position: fixed !important; }` +
  ` [${POSITION}=sticky] { position: sticky !important; }`;

/** The page as HTML, and where that HTML, read back, first differs from the page (null when
 * it doesn't). A script can arrange elements in ways HTML can't express, such as a box
 * inside a paragraph, which reading the HTML undoes by ending the paragraph at the box. */
export function capture(): { html: string; differsAt: string | null } {
  const copy = document.documentElement.cloneNode(true) as Element;
  const live = document.documentElement.querySelectorAll("*");
  const copies = copy.querySelectorAll("*");
  if (live.length !== copies.length) throw new Error("the copy of the page differs from it");
  // The `display` values the page's elements computed to, each re-applied by a rule below.
  const displays = new Set<string>();
  live.forEach((element, index) => {
    // What the cascade computed, not whether the element has boxes: a `display: contents`
    // wrapper has none, yet its children show. Nothing in the head renders.
    if (element.closest("head") !== null) return;
    const style = getComputedStyle(element);
    if (style.display === "none") {
      copies[index].setAttribute(HIDDEN, "display");
      return;
    }
    // A rule the page's own style sheets or scripts gave, which a replay without them
    // lacks, can show what a rule in the copy hides, so each shown element says how it shows.
    if (/^[a-z-]+$/.test(style.display)) {
      copies[index].setAttribute(DISPLAY, style.display);
      displays.add(style.display);
    }
    if (style.visibility === "hidden") copies[index].setAttribute(HIDDEN, "visibility");
    else if (style.visibility === "visible") copies[index].setAttribute(SHOWN, "");
    // A box fixed over the page, or stuck to an edge as it scrolls, such as a pop-up.
    if (style.position === "fixed" || style.position === "sticky") {
      copies[index].setAttribute(POSITION, style.position);
    }
  });
  for (const script of copy.querySelectorAll("script:not([type='application/ld+json'])")) {
    script.remove();
  }
  // Event handlers such as `onerror` would run the page's code in a replay.
  for (const element of copy.querySelectorAll("*")) {
    for (const name of element.getAttributeNames()) {
      if (name.startsWith("on")) element.removeAttribute(name);
    }
  }
  const head = copy.querySelector("head") ?? copy;
  const rules = document.createElement("style");
  rules.textContent =
    RULES + [...displays].map((d) => ` [${DISPLAY}=${d}] { display: ${d} !important; }`).join("");
  head.append(rules);
  // The capture is kept as UTF-8, whatever the page was sent as, and must say so itself:
  // a replay's response header doesn't reach WebKit's decoder.
  for (const meta of copy.querySelectorAll("meta[charset], meta[http-equiv='content-type' i]")) {
    meta.remove();
  }
  const charset = document.createElement("meta");
  charset.setAttribute("charset", "utf-8");
  head.prepend(charset);
  const doctype =
    document.doctype === null ? "" : new XMLSerializer().serializeToString(document.doctype);
  const html = doctype + copy.outerHTML;
  return { html, differsAt: firstDifference(copy, html) };
}

// Elements whose text is never read.
const SILENT = new Set(["script", "style", "noscript", "template"]);

/** Each element that holds text, in document order, with its depth and name. An element
 * holding none can be moved by reading the HTML back (a script's iframe in the head goes to
 * the body) without changing what's read. Nor can anything the live page didn't display. A
 * noscript's contents count as none too: the live page holds them as text, but HTML read
 * back without scripting, as a DOMParser reads it, holds them as elements. */
function outline(root: Element): { element: Element; key: string }[] {
  const entries: { element: Element; key: string }[] = [];
  // Adds the element and what it holds, and answers whether it holds any text.
  const visit = (element: Element, depth: number): boolean => {
    if (SILENT.has(element.localName) || element.getAttribute(HIDDEN) === "display") return false;
    const at = entries.length;
    entries.push({ element, key: `${depth} ${element.localName}` });
    let holdsText = false;
    for (const child of element.childNodes) {
      if (child.nodeType === Node.ELEMENT_NODE) {
        if (visit(child as Element, depth + 1)) holdsText = true;
      } else if (child.nodeType === Node.TEXT_NODE && (child.textContent ?? "").trim() !== "") {
        holdsText = true;
      }
    }
    // With no text, neither the element nor anything in it is listed.
    if (!holdsText) entries.length = at;
    return holdsText;
  };
  visit(root, 0);
  return entries;
}

/** The path to the first element of the copy holding text that the HTML, read back, doesn't
 * have in the same place, or null when every such element is where it was. */
function firstDifference(copy: Element, html: string): string | null {
  const before = outline(copy);
  const after = outline(new DOMParser().parseFromString(html, "text/html").documentElement);
  const at = before.findIndex((entry, index) => entry.key !== after[index]?.key);
  if (at === -1) return before.length === after.length ? null : "the end of the page";
  const names: string[] = [];
  for (let element: Element | null = before[at].element; element !== null; ) {
    names.unshift(element.localName);
    element = element.parentElement;
  }
  return names.join(" > ");
}
