// The review page's script, injected into a capture served by serve.py. It rebuilds the text
// stream, paints what the prototype reads with custom highlights, turns the owner's clicks into
// corrections, and saves the result as the article's verdict.

import { type Item, type Role, ROLES, readOrder } from "./order";
import { buildStream, collapse, hash, rangeOf } from "./page/stream";

interface Piece {
  start: number;
  end: number;
  role: Role;
  text: string;
  rule?: string;
  code?: boolean;
  hidden?: boolean;
}
interface Claim {
  kind: "author" | "date" | "title" | "site";
  value: string;
  source: string;
  line: string | null;
  readAs: Role | null;
}
interface Data {
  id: string;
  title: string;
  url: string;
  flags: string[];
  result: {
    stream: { length: number; hash: string };
    noArticle: string | null;
    pieces: Piece[];
    unplaced: Item[];
    lines: [number, number][];
    misses: string[];
    ruleCounts: Record<string, number>;
    metadata: {
      readability: Record<string, string | null | undefined>;
      jsonLd: { headline: string[]; author: string[]; date: string[]; publisher: string[] };
      tags: { source: string; value: string }[];
      claims: Claim[];
    };
    headline: { text: string; agreesWithTitle: boolean; isSiteName: boolean };
    boxes: { tag: string; names: string; position: string; width: number; height: number; readWords: number; text: string }[];
    dialogs: { names: string; readWords: number }[];
    sidebar: { outsideWords: number; pieces: number; sample: string[] };
  };
  verdict: { article: boolean; read: Item[]; notes: string } | null;
}

type State = "read" | "dropped" | "skipped" | "restored";
interface Added {
  start: number;
  end: number;
  role: Role;
}

const data = (window as unknown as { __reviewData: Data }).__reviewData;
const result = data.result;
const stream = buildStream(document.body);
const streamOk = stream.text.length === result.stream.length && hash(stream.text) === result.stream.hash;

const pieces = result.pieces.filter((p) => !p.hidden);
const states: State[] = pieces.map((p) => (p.rule === undefined ? "read" : "skipped"));
const roles: Role[] = pieces.map((p) => p.role);
let added: Added[] = [];
// A headline, byline or date that is only in the page's metadata isn't read: the owner's
// direction, so every such item starts unticked.
let unplacedOn: boolean[] = result.unplaced.map(() => false);
let article = result.noArticle === null;
let addingAs: Role = "body";
let dirty = false;

/** Puts the saved verdict back on the page: each item it holds is read, with its role, and
 * each piece it doesn't hold is dropped. */
function loadVerdict(): void {
  const verdict = data.verdict;
  if (verdict === null) return;
  article = verdict.article;
  const placed = new Map<string, Item>();
  for (const item of verdict.read) if (item.at !== undefined) placed.set(`${item.at[0]}:${item.at[1]}`, item);
  pieces.forEach((p, i) => {
    const item = placed.get(`${p.start}:${p.end}`);
    if (item !== undefined) {
      states[i] = p.rule === undefined ? "read" : "restored";
      roles[i] = item.role;
      placed.delete(`${p.start}:${p.end}`);
    } else {
      states[i] = p.rule === undefined ? "dropped" : "skipped";
    }
  });
  added = [...placed.values()].map((item) => ({ start: item.at![0], end: item.at![1], role: item.role }));
  unplacedOn = result.unplaced.map((u) =>
    verdict.read.some((item) => item.at === undefined && item.role === u.role && item.text === u.text),
  );
}
loadVerdict();

// --- Painting. One Highlight per kind, registered once and refilled: Safari doesn't repaint a
// highlight whose registry entry is replaced. ----------------------------------------------

const KINDS = ["lr-header", "lr-body", "lr-code", "lr-skipped", "lr-dropped", "lr-added", "lr-hover"] as const;
const highlights = Object.fromEntries(KINDS.map((k) => [k, new Highlight()])) as Record<(typeof KINDS)[number], Highlight>;
for (const k of KINDS) CSS.highlights.set(k, highlights[k]);
const sheet = new CSSStyleSheet();
sheet.replaceSync(`
  ::highlight(lr-header) { background-color: rgba(255, 196, 0, 0.55); color: black; }
  ::highlight(lr-body) { background-color: rgba(70, 150, 255, 0.22); }
  ::highlight(lr-code) { background-color: rgba(170, 90, 255, 0.28); }
  ::highlight(lr-skipped) { background-color: rgba(255, 40, 40, 0.14); text-decoration: line-through rgba(220, 0, 0, 0.8); }
  ::highlight(lr-dropped) { background-color: rgba(120, 120, 120, 0.25); text-decoration: line-through rgba(60, 60, 60, 0.9); }
  ::highlight(lr-added) { background-color: rgba(0, 200, 110, 0.38); }
  ::highlight(lr-hover) { background-color: rgba(255, 120, 0, 0.35); }
`);
document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];

function insideFixed(node: Node): boolean {
  for (let e = node.parentElement; e !== null && e !== document.body; e = e.parentElement) {
    if (getComputedStyle(e).position === "fixed") return true;
  }
  return false;
}

function paint(): void {
  for (const k of KINDS) if (k !== "lr-hover") highlights[k].clear();
  pieces.forEach((p, i) => {
    const range = rangeOf(stream, p.start, p.end);
    const state = states[i];
    // Text inside a fixed box isn't painted in any state: WebKit paints such a range over other
    // text on the page (a read mark, or a drop mark's strike-through over the whole article).
    // Hover still says what it is, and the panel counts the words read in each box.
    if (insideFixed(stream.nodes[p.start])) return;
    if (state === "skipped") highlights["lr-skipped"].add(range);
    else if (state === "dropped") highlights["lr-dropped"].add(range);
    else if (state === "restored") highlights["lr-added"].add(range);
    else if (roles[i] !== "body") highlights["lr-header"].add(range);
    else if (p.code) highlights["lr-code"].add(range);
    else highlights["lr-body"].add(range);
  });
  for (const a of added) highlights["lr-added"].add(rangeOf(stream, a.start, a.end));
  renderPanel();
}

// --- From a point on the screen to a stream index, and to what is there. -------------------

function indexAt(x: number, y: number): number | null {
  const caret = document.caretRangeFromPoint(x, y);
  if (caret === null || caret.startContainer.nodeType !== Node.TEXT_NODE) return null;
  const own = stream.indexes.get(caret.startContainer as Text);
  if (own === undefined || own.length === 0) return null;
  let offset = Math.min(caret.startOffset, own.length - 1);
  // A collapsed space has no index of its own; take the nearest character's.
  while (offset > 0 && own[offset] < 0) offset--;
  return own[offset] >= 0 ? own[offset] : null;
}

const pieceAt = (index: number) => pieces.findIndex((p) => p.start <= index && index < p.end);
const addedAt = (index: number) => added.findIndex((a) => a.start <= index && index < a.end);

/** The line around the index, narrowed to stay clear of any piece. */
function lineAround(index: number): [number, number] | null {
  const line = result.lines.find(([s, e]) => s <= index && index < e);
  if (line === undefined) return null;
  let [start, end] = line;
  for (const p of pieces) {
    if (p.end <= index && p.end > start) start = p.end;
    if (p.start > index && p.start < end) end = p.start;
  }
  while (start < end && stream.text[start] === " ") start++;
  while (end > start && stream.text[end - 1] === " ") end--;
  return start < end ? [start, end] : null;
}

function describe(index: number): string {
  const i = pieceAt(index);
  if (i >= 0) {
    const p = pieces[i];
    const what = p.code ? "code" : roles[i];
    if (states[i] === "skipped") return `skipped: ${p.rule}. Click to read it.`;
    if (states[i] === "dropped") return `${what}, dropped by you. Click to read it again.`;
    if (states[i] === "restored") return `skipped by ${p.rule}, read by you. Click to skip it again.`;
    return `read as ${what}. Click to drop; ⌥-click to change its role.`;
  }
  const a = addedAt(index);
  if (a >= 0) return `added by you as ${added[a].role}. Click to remove; ⌥-click to change its role.`;
  return `not read. Click to add this line as ${addingAs}.`;
}

const nextRole = (role: Role) => ROLES[(ROLES.indexOf(role) + 1) % ROLES.length];

function onClick(event: MouseEvent): void {
  if (event.composedPath().includes(panelHost)) return;
  event.preventDefault();
  event.stopPropagation();
  const index = indexAt(event.clientX, event.clientY);
  if (index === null) return;
  const i = pieceAt(index);
  if (i >= 0) {
    if (event.altKey && (states[i] === "read" || states[i] === "restored")) roles[i] = nextRole(roles[i]);
    else
      states[i] = (
        { read: "dropped", dropped: "read", skipped: "restored", restored: "skipped" } as Record<State, State>
      )[states[i]];
  } else {
    const a = addedAt(index);
    if (a >= 0) {
      if (event.altKey) added[a].role = nextRole(added[a].role);
      else added.splice(a, 1);
    } else {
      const span = lineAround(index);
      if (span === null) return;
      added.push({ start: span[0], end: span[1], role: addingAs });
    }
  }
  dirty = true;
  paint();
  showTip(event.clientX, event.clientY, describe(index));
}

let hoverFrame = 0;
function onMove(event: MouseEvent): void {
  if (event.composedPath().includes(panelHost)) return;
  cancelAnimationFrame(hoverFrame);
  hoverFrame = requestAnimationFrame(() => {
    highlights["lr-hover"].clear();
    const index = indexAt(event.clientX, event.clientY);
    if (index === null) return hideTip();
    const i = pieceAt(index);
    const a = addedAt(index);
    const span = i >= 0 ? [pieces[i].start, pieces[i].end] : a >= 0 ? [added[a].start, added[a].end] : lineAround(index);
    if (span !== null) highlights["lr-hover"].add(rangeOf(stream, span[0], span[1]));
    showTip(event.clientX, event.clientY, describe(index));
  });
}

// --- The verdict. ------------------------------------------------------------------------

function verdictItems(): Item[] {
  const placed: Item[] = [];
  pieces.forEach((p, i) => {
    if (states[i] !== "read" && states[i] !== "restored") return;
    const item: Item = { role: roles[i], text: p.text, at: [p.start, p.end] };
    placed.push(item);
  });
  for (const a of added) {
    placed.push({ role: a.role, text: collapse(stream.text.slice(a.start, a.end)), at: [a.start, a.end] });
  }
  return readOrder(
    placed,
    result.unplaced.filter((_, i) => unplacedOn[i]),
  );
}

async function save(isArticle: boolean): Promise<void> {
  article = isArticle;
  const notes = (panel.querySelector("textarea") as HTMLTextAreaElement).value;
  const body = { article: isArticle, read: isArticle ? verdictItems() : [], notes };
  const response = await fetch(`${location.origin}/api/verdict/${data.id}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  status = response.ok ? `Saved: ${isArticle ? `${body.read.length} items read` : "not an article"}.` : `Not saved: ${response.status}`;
  if (response.ok) {
    dirty = false;
    data.verdict = { article: isArticle, read: body.read, notes };
    window.parent.postMessage({ saved: data.id }, "*");
  }
  renderPanel();
}

function reset(): void {
  pieces.forEach((p, i) => {
    states[i] = p.rule === undefined ? "read" : "skipped";
    roles[i] = p.role;
  });
  added = [];
  unplacedOn = result.unplaced.map(() => false);
  article = result.noArticle === null;
  dirty = true;
  status = "Reset to what the prototype reads (not saved).";
  paint();
}

// --- The panel and the tip, each in a shadow root so the page's styles leave them alone. ----
// Shown inside the review list, the panel goes in the list's slot, over the list, so the whole
// article stays in view; opened on its own, it sits over the article.

function panelSlot(): HTMLElement {
  try {
    const slot = window.parent === window ? null : window.parent.document.getElementById("panel-slot");
    if (slot !== null) return slot;
  } catch {
    // A parent from another origin: keep the panel here.
  }
  return document.documentElement;
}

const slot = panelSlot();
const panelHost = slot.ownerDocument.createElement("lector-review");
const panelShadow = panelHost.attachShadow({ mode: "open" });
panelShadow.innerHTML = `
<style>
  :host { all: initial; }
  .panel { position: fixed; left: 8px; bottom: 8px; width: 324px; box-sizing: border-box; max-height: calc(100vh - 100px);
    overflow: auto; z-index: 2147483647;
    font: 13px/1.4 -apple-system, system-ui, sans-serif; color: #111; background: #fffffff2; border: 1px solid #999;
    border-radius: 8px; box-shadow: 0 4px 18px #0004; padding: 10px 12px; }
  .panel.min .body { display: none; }
  h1 { font-size: 14px; margin: 0 0 4px; }
  .flags { color: #a40; margin: 4px 0; padding-left: 16px; }
  .legend span { display: inline-block; padding: 0 4px; margin: 2px 2px 0 0; border-radius: 3px; }
  button { font: inherit; margin: 4px 4px 0 0; }
  textarea { width: 100%; box-sizing: border-box; height: 48px; font: inherit; }
  .status { margin-top: 6px; color: #064; }
  .warn { color: #b00; font-weight: 600; }
  details { margin: 4px 0; }
  label { display: block; }
  ul.meta { margin: 2px 0; padding-left: 16px; }
  .dim { color: #777; } .ok { color: #070; } .bad { color: #b00; font-weight: 600; }
</style>
<div class="panel"></div>`;
const panel = panelShadow.querySelector(".panel") as HTMLDivElement;

const tipHost = document.createElement("lector-tip");
const tipShadow = tipHost.attachShadow({ mode: "open" });
tipShadow.innerHTML = `
<style>
  :host { all: initial; }
  .tip { position: fixed; z-index: 2147483647; pointer-events: none; font: 12px/1.3 -apple-system, system-ui, sans-serif;
    background: #222; color: #fff; padding: 3px 6px; border-radius: 4px; max-width: 320px; display: none; }
</style>
<div class="tip"></div>`;
const tip = tipShadow.querySelector(".tip") as HTMLDivElement;
let status = "";
let notesDraft = data.verdict?.notes ?? "";

function showTip(x: number, y: number, text: string): void {
  tip.textContent = text;
  tip.style.display = "block";
  tip.style.left = `${Math.min(x + 14, innerWidth - 330)}px`;
  tip.style.top = `${y + 16}px`;
}
function hideTip(): void {
  tip.style.display = "none";
}

const escapeHtml = (text: string) =>
  text.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c] ?? c);

/** What the page's metadata claims, against what the page shows and the script reads. */
function metadataHtml(): string {
  const claims = result.metadata.claims;
  const header: Role[] = ["byline", "date", "standfirst", "headline"];
  const mark = (c: Claim): string => {
    if (c.kind === "site") return '<span class="dim">·</span>';
    if (c.kind === "title") {
      return result.headline.agreesWithTitle
        ? '<span class="ok">✓ the headline read</span>'
        : '<span class="bad">≠ the headline read</span>';
    }
    if (c.line === null) return '<span class="dim">not on the page</span>';
    if (c.readAs !== null && header.includes(c.readAs)) return `<span class="ok">✓ on the page, read as ${c.readAs}</span>`;
    if (c.readAs === "body") return '<span class="dim">on the page, read as body</span>';
    return '<span class="bad">on the page, NOT read</span>';
  };
  const rows = claims
    .map(
      (c) =>
        `<li><b>${c.kind}</b> ${escapeHtml(c.value)} <span class="dim">(${escapeHtml(c.source)})</span><br>${mark(c)}${
          c.line !== null && c.kind !== "title" ? ` <span class="dim">«${escapeHtml(c.line.slice(0, 90))}»</span>` : ""
        }</li>`,
    )
    .join("");
  const boxes = result.boxes
    .map(
      (b) =>
        `<li>${b.position} ${b.tag}.${escapeHtml(b.names)} ${b.width}×${b.height}, ${b.readWords} words read` +
        `${b.text === "" ? "" : ` <span class="dim">«${escapeHtml(b.text)}»</span>`}</li>`,
    )
    .join("");
  const dialogs = result.dialogs.map((d) => `<li>dialog ${escapeHtml(d.names)}, ${d.readWords} words read</li>`).join("");
  const side = result.sidebar.outsideWords > 0
    ? `<div class="bad">${result.sidebar.outsideWords} words of body read outside the box holding most of it: ${result.sidebar.sample.map((s) => `«${escapeHtml(s)}»`).join(" ")}</div>`
    : "";
  return `<details open><summary>Metadata and boxes</summary>
    <div><b>headline read:</b> ${escapeHtml(result.headline.text) || "<i>none</i>"}${result.headline.isSiteName ? ' <span class="bad">(the site\'s name)</span>' : ""}</div>
    <ul class="meta">${rows || "<li class=\"dim\">none found</li>"}</ul>
    ${side}
    <div class="dim">${outlined} fixed or sticky boxes outlined in the page (dashed magenta)</div>
    <ul class="meta">${boxes}${dialogs}</ul></details>`;
}

function renderPanel(): void {
  const textarea = panel.querySelector("textarea");
  if (textarea !== null) notesDraft = textarea.value;
  const minimized = panel.classList.contains("min");
  const verdictState =
    data.verdict === null ? "No verdict yet." : data.verdict.article ? `Verdict saved (${data.verdict.read.length} items).` : "Verdict saved: not an article.";
  panel.innerHTML = `
    <h1>${escapeHtml(data.id)} <button data-act="min">${minimized ? "▴" : "▾"}</button>
      <a href="${escapeHtml(data.url)}" target="_blank" rel="noopener noreferrer">Open the original ↗</a></h1>
    <div class="body">
      ${streamOk ? "" : '<div class="warn">This page\'s text differs from the offline run: the marks are not trustworthy.</div>'}
      ${result.noArticle !== null ? `<div class="warn">Prototype: no article (${escapeHtml(result.noArticle)}).</div>` : ""}
      ${data.flags.length > 0 ? `<ul class="flags">${data.flags.map((f) => `<li>${escapeHtml(f)}</li>`).join("")}</ul>` : ""}
      <div class="legend">
        <span style="background:rgba(255,196,0,.55)">header</span><span style="background:rgba(70,150,255,.22)">body</span><span style="background:rgba(170,90,255,.28)">code</span><span style="background:rgba(255,40,40,.14);text-decoration:line-through">skipped by a rule</span><span style="background:rgba(120,120,120,.25);text-decoration:line-through">dropped by you</span><span style="background:rgba(0,200,110,.38)">added by you</span>
      </div>
      ${metadataHtml()}
      <label>Click untinted text to add it as
        <select data-act="role">${ROLES.map((r) => `<option${r === addingAs ? " selected" : ""}>${r}</option>`).join("")}</select></label>
      ${
        result.unplaced.length > 0
          ? `<details open><summary>Read without a highlight (not on the page)</summary>${result.unplaced
              .map(
                (u, i) =>
                  `<label><input type="checkbox" data-unplaced="${i}"${unplacedOn[i] ? " checked" : ""}> ${u.role}: ${escapeHtml(u.text)}</label>`,
              )
              .join("")}</details>`
          : ""
      }
      ${
        Object.keys(result.ruleCounts).length > 0
          ? `<div>Skipped by rules: ${Object.entries(result.ruleCounts)
              .map(([r, n]) => `${escapeHtml(r)} ${n}`)
              .join(", ")}</div>`
          : ""
      }
      ${
        result.misses.length > 0
          ? `<details><summary>${result.misses.length} Readability blocks not found on the page</summary><ul>${result.misses
              .map((m) => `<li>${escapeHtml(m)}</li>`)
              .join("")}</ul></details>`
          : ""
      }
      <textarea placeholder="Notes for this article">${escapeHtml(notesDraft)}</textarea>
      <div>
        <button data-act="save">Save: read as marked</button>
        <button data-act="not">Save: not an article</button>
        <button data-act="reset">Reset</button>
      </div>
      <div>${verdictState}${dirty ? ' <span class="warn">Unsaved changes.</span>' : ""}${article ? "" : " Marked as not an article."}</div>
      <div class="status">${escapeHtml(status)}</div>
    </div>`;
  if (minimized) panel.classList.add("min");
}

panel.addEventListener("click", (event) => {
  const target = event.target as HTMLElement;
  const act = target.getAttribute("data-act");
  if (act === "min") {
    panel.classList.toggle("min");
    renderPanel();
  } else if (act === "save") void save(true);
  else if (act === "not") void save(false);
  else if (act === "reset") reset();
  const unplaced = target.getAttribute("data-unplaced");
  if (unplaced !== null) {
    unplacedOn[Number(unplaced)] = (target as HTMLInputElement).checked;
    dirty = true;
    renderPanel();
  }
});
panel.addEventListener("change", (event) => {
  const target = event.target as HTMLElement;
  if (target.getAttribute("data-act") === "role") addingAs = (target as HTMLSelectElement).value as Role;
});

/** For the harness check: whether this page rebuilt the offline run's stream, and how many of
 * the offline run's visible lines this page, with the site's own styles loaded, hides. */
function verify(): { streamOk: boolean; lines: number; hiddenLines: number[] } {
  const hiddenLines: number[] = [];
  result.lines.forEach(([start], i) => {
    const parent = stream.nodes[start]?.parentElement ?? null;
    let at: Element | null = parent;
    while (at !== null && getComputedStyle(at).display === "contents") at = at.parentElement;
    if (at === null || !at.checkVisibility({ visibilityProperty: true })) hiddenLines.push(i);
  });
  return { streamOk, lines: result.lines.length, hiddenLines };
}

/** A captured page can keep the scroll lock and the full-window backdrop of a pop-up (a
 * paywall, a sign-in box), so the article can't be seen, scrolled or clicked. Scrolling is
 * unlocked, and a fixed layer covering most of the window is hidden when it holds none of the
 * text read, since the text it covers is; one that holds the article (a page laid out inside a
 * fixed box) only lets clicks through. */
function unfreeze(): void {
  const unlock = new CSSStyleSheet();
  // :not(#x) raises the rule's specificity past a site's own `.modal-open { overflow: hidden }`.
  unlock.replaceSync("html:not(#x), html:not(#x) body:not(#x) { overflow: auto !important; }");
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, unlock];
  // A site enables its buttons from a script, which the capture removed, and a disabled button
  // gets no clicks; the review's own click handler stops a button from doing anything.
  for (const button of document.querySelectorAll("button[disabled]")) button.removeAttribute("disabled");
  clearLayers();
  showFadedText();
  outlineBoxes();
  // This runs before the site's style sheets load, and a layer is only fixed once they have.
  if (document.readyState !== "complete") {
    addEventListener("load", () => {
      clearLayers();
      showFadedText();
      outlineBoxes();
    }, { once: true });
  }
}

/** How many boxes fixed over the page or stuck to an edge are outlined. */
let outlined = 0;

/** Outlines each box the page fixes or sticks, by the position the site's styles give it. */
function outlineBoxes(): void {
  outlined = 0;
  for (const el of document.body.querySelectorAll("*")) {
    if (!(el instanceof HTMLElement) || el === tipHost) continue;
    const position = getComputedStyle(el).position;
    if (position !== "fixed" && position !== "sticky") continue;
    const box = el.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) continue;
    el.style.setProperty("outline", "2px dashed #c0c", "important");
    el.style.setProperty("outline-offset", "-2px", "important");
    outlined++;
  }
  renderPanel();
}

/** A site fades its text in from a script (a scroll reveal sets opacity 0 until the script
 * runs), and the capture has no script, so the page would look empty. Text the harness read
 * is shown by lifting the opacity of the elements around it. */
function showFadedText(): void {
  for (const piece of pieces) {
    for (let e = stream.nodes[piece.start].parentElement; e !== null && e !== document.documentElement; e = e.parentElement) {
      if (e instanceof HTMLElement && getComputedStyle(e).opacity === "0") e.style.setProperty("opacity", "1", "important");
    }
  }
}

function clearLayers(): void {
  const area = innerWidth * innerHeight;
  for (const el of document.body.querySelectorAll("*")) {
    if (!(el instanceof HTMLElement) || el === tipHost) continue;
    if (getComputedStyle(el).position !== "fixed") continue;
    const box = el.getBoundingClientRect();
    if (box.width * box.height < 0.5 * area) continue;
    const holdsRead = pieces.some((p) => p.rule === undefined && el.contains(stream.nodes[p.start]));
    // A layer's own children can set their own visibility or pointer events, so a hidden layer
    // is removed from the layout and one holding read text lets every click through.
    if (!holdsRead) {
      el.style.setProperty("display", "none", "important");
      continue;
    }
    el.style.setProperty("pointer-events", "none", "important");
    for (const child of el.querySelectorAll("*")) {
      if (child instanceof HTMLElement) child.style.setProperty("pointer-events", "none", "important");
    }
  }
}

(window as unknown as { __review: object }).__review = { verify };
if (slot === document.documentElement) slot.append(panelHost);
else slot.replaceChildren(panelHost);
document.documentElement.append(tipHost);
// The panel lives in the list's document, so it would outlast this page without this.
addEventListener("pagehide", () => panelHost.remove());
document.addEventListener("click", onClick, true);
document.addEventListener("submit", (event) => event.preventDefault(), true);
document.addEventListener("mousemove", onMove, true);
unfreeze();
paint();
