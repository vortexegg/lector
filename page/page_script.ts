// The page script Lector injects into the Safari tab it reads. It finds the article in the
// live DOM, splits it into sentences, highlights the one being read, and queues the ⌥-key
// commands for the app's next tick. It changes nothing in the page's DOM, and `destroy`
// removes everything it added. Everything sits inside one function so that
// `window.__lector` is its only global, and the function's result, "ok", is the script's
// completion value, which tells the app it loaded.

(() => {
  // A page injected twice keeps only the newest script.
  window.__lector?.destroy();

  // The blocks text is read from, and what disqualifies one (by ancestor, or by an
  // ancestor's class or id).
  const BLOCKS = "h1, h2, h3, h4, h5, h6, p, li, blockquote, dd";
  const SKIPPED =
    "nav, aside, footer, form, button, figure, script, style, noscript, [aria-hidden=true], [hidden]";
  const SKIPPED_NAMES =
    /(comment|related|share|social|newsletter|promo|subscribe|cookie|consent|banner|advert|sidebar|byline-share|paywall)/i;
  // Text inside these is never read: footnote markers, button labels, scripts and styles.
  const UNREAD = "script, style, noscript, sup, button";
  // A root with less paragraph text than this loses to the densest parent of paragraphs.
  const MIN_ROOT_TEXT = 500;
  // Titles that come before a name, so a sentence break just after one is a false break.
  const TITLE = /\b(?:Mr|Mrs|Ms|Mx|Dr|Prof|Rev|Gen|Col|Capt|Lt|Sgt|Gov|Sen|Rep)\.$/;
  // Line breaks, which the segmenter takes as sentence ends even mid-sentence.
  const LINE_BREAKS = /[\n\r\v\f\u0085\u2028\u2029]/g;
  // A sentence must have a letter or a digit to be read.
  const READABLE = /[\p{L}\p{N}]/u;

  /** A block's text, and where each of its text nodes starts in it. */
  interface Block {
    text: string;
    nodes: { node: Text; start: number }[];
  }

  /** A sentence and where it is: its block, and its offsets in the block's text. */
  interface Located {
    text: string;
    block: number;
    start: number;
    end: number;
  }

  const segmenter = new Intl.Segmenter("en", { granularity: "sentence" });

  // The current sentence is drawn through the CSS Custom Highlight API, styled from an
  // adopted style sheet, so neither touches the page's DOM. It's one Highlight for the
  // script's life, emptied and refilled: Safari repaints a highlight when its ranges change,
  // but not when its registry entry is replaced or deleted.
  const HIGHLIGHT = "lector-sentence";
  const style = new CSSStyleSheet();
  style.replaceSync(`::highlight(${HIGHLIGHT}) { background-color: rgba(255, 214, 10, 0.3); }`);
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, style];
  const current = new Highlight();
  CSS.highlights.set(HIGHLIGHT, current);

  function paragraphText(element: Element): number {
    let total = 0;
    for (const p of element.querySelectorAll("p")) total += (p.textContent ?? "").trim().length;
    return total;
  }

  /** The element holding the article: the article or main element with the most paragraph
   * text, or failing that the element that directly holds the most paragraph text. */
  function findRoot(): Element {
    let best: Element | null = null;
    let bestText = 0;
    for (const candidate of document.querySelectorAll("article, [role=main], main")) {
      const text = paragraphText(candidate);
      if (text > bestText) {
        best = candidate;
        bestText = text;
      }
    }
    if (best !== null && bestText >= MIN_ROOT_TEXT) return best;
    const byParent = new Map<Element, number>();
    for (const p of document.querySelectorAll("p")) {
      const parent = p.parentElement;
      if (parent !== null) {
        byParent.set(parent, (byParent.get(parent) ?? 0) + (p.textContent ?? "").trim().length);
      }
    }
    let dense: Element | null = null;
    let denseText = 0;
    for (const [element, text] of byParent) {
      if (text > denseText) {
        dense = element;
        denseText = text;
      }
    }
    return dense ?? document.body;
  }

  function visible(element: Element): boolean {
    if (element.getClientRects().length === 0) return false;
    const style = getComputedStyle(element);
    return style.visibility !== "hidden" && style.display !== "none";
  }

  function skipped(element: Element, root: Element): boolean {
    for (
      let at: Element | null = element;
      at !== null && at !== root.parentElement;
      at = at.parentElement
    ) {
      if (at.matches(SKIPPED)) return true;
      const names = `${typeof at.className === "string" ? at.className : ""} ${at.id}`;
      if (at !== root && SKIPPED_NAMES.test(names)) return true;
    }
    return false;
  }

  function readBlock(element: Element): Block {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT, {
      acceptNode: (node) =>
        node.parentElement === null || node.parentElement.closest(UNREAD) !== null
          ? NodeFilter.FILTER_REJECT
          : NodeFilter.FILTER_ACCEPT,
    });
    const nodes: Block["nodes"] = [];
    let text = "";
    for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
      nodes.push({ node: node as Text, start: text.length });
      text += (node as Text).data;
    }
    return { text, nodes };
  }

  /** The blocks to read, in page order: visible leaf blocks under the root, outside
   * anything skipped, led by the page's first visible h1 when the root has none. */
  function findBlocks(): Element[] {
    const root = findRoot();
    const blocks = [...root.querySelectorAll(BLOCKS)].filter(
      (element) =>
        element.querySelector(BLOCKS) === null &&
        visible(element) &&
        !skipped(element, root) &&
        (element.textContent ?? "").trim().length > 1,
    );
    if (!blocks.some((element) => element.tagName === "H1")) {
      const heading = [...document.querySelectorAll("h1")].find(visible);
      if (heading !== undefined && !root.contains(heading)) blocks.unshift(heading);
    }
    return blocks;
  }

  /** Where each sentence in the text starts and ends. Line breaks are segmented as spaces,
   * one character for one so the offsets hold, and a break just after a title is joined. */
  function sentenceSpans(text: string): [number, number][] {
    const spans: [number, number][] = [];
    let joinNext = false;
    for (const { segment, index } of segmenter.segment(text.replace(LINE_BREAKS, " "))) {
      const last = spans.at(-1);
      if (joinNext && last !== undefined) last[1] = index + segment.length;
      else spans.push([index, index + segment.length]);
      joinNext = TITLE.test(segment.trimEnd());
    }
    return spans;
  }

  function locateSentences(blocks: Block[]): Located[] {
    const sentences: Located[] = [];
    blocks.forEach((block, index) => {
      for (const [from, to] of sentenceSpans(block.text)) {
        const raw = block.text.slice(from, to);
        const text = raw.trim();
        if (!READABLE.test(text)) continue;
        const start = from + raw.length - raw.trimStart().length;
        sentences.push({ text, block: index, start, end: start + text.length });
      }
    });
    return sentences;
  }

  // The ⌥-keys, by physical key, since ⌥ changes the character a key types on a Mac.
  const KEY_COMMANDS = new Map<string, Command>([
    ["Space", { cmd: "toggle" }],
    ["ArrowRight", { cmd: "next" }],
    ["ArrowLeft", { cmd: "prev" }],
    ["ArrowDown", { cmd: "nextPara" }],
    ["ArrowUp", { cmd: "prevPara" }],
    ["Equal", { cmd: "speed", delta: 0.05 }],
    ["Minus", { cmd: "speed", delta: -0.05 }],
  ]);
  // Where the ⌥-keys keep their usual meaning, such as moving by word.
  const TEXT_FIELDS = "input, textarea, select";

  // Commands given since the last tick.
  let queued: Command[] = [];

  function inTextField(event: KeyboardEvent): boolean {
    // The element the key went to, even inside a shadow root.
    const target = event.composedPath()[0];
    return (
      target instanceof HTMLElement &&
      (target.isContentEditable || target.closest(TEXT_FIELDS) !== null)
    );
  }

  /** Queues the command for an ⌥-key, unless another modifier is held, the key is
   * repeating, or it was typed into a text field. Safari's own action for the key is
   * prevented; the page's listeners still see it. */
  function onKeyDown(event: KeyboardEvent): void {
    if (!event.altKey || event.metaKey || event.ctrlKey || event.shiftKey || event.repeat) return;
    const command = KEY_COMMANDS.get(event.code);
    if (command === undefined || inTextField(event)) return;
    event.preventDefault();
    queued.push(command);
  }

  document.addEventListener("keydown", onKeyDown, true);

  // The article as `init` found it, and the sentence highlighted now (-1 for none).
  let blocks: Block[] = [];
  let sentences: Located[] = [];
  let highlighted = -1;

  /** The text node and offset where a block's text offset falls. An end offset that falls
   * where one node meets the next stays in the earlier node, so a range ends where its text
   * does rather than at the start of whatever follows. */
  function position(block: Block, offset: number, isEnd: boolean): [Text, number] {
    for (let index = block.nodes.length - 1; index >= 0; index--) {
      const { node, start } = block.nodes[index];
      if (isEnd ? start < offset : start <= offset) {
        return [node, Math.min(offset - start, node.data.length)];
      }
    }
    return [block.nodes[0].node, 0];
  }

  function rangeOf(sentence: Located): Range {
    const block = blocks[sentence.block];
    const range = document.createRange();
    range.setStart(...position(block, sentence.start, false));
    range.setEnd(...position(block, sentence.end, true));
    return range;
  }

  function highlight(index: number): void {
    if (index === highlighted) return;
    highlighted = index;
    current.clear();
    const sentence = sentences[index];
    if (sentence !== undefined) current.add(rangeOf(sentence));
  }

  const lector: LectorPage = {
    token: null,
    init(request) {
      lector.token = request.token;
      blocks = findBlocks().map(readBlock);
      sentences = locateSentences(blocks);
      highlighted = -1;
      return { sentences: sentences.map((sentence) => ({ t: sentence.text, p: sentence.block })) };
    },
    tick(state) {
      highlight(state.cur);
      const given = queued;
      queued = [];
      return given;
    },
    destroy() {
      document.removeEventListener("keydown", onKeyDown, true);
      // Emptied first, so Safari repaints the sentence it last showed.
      current.clear();
      CSS.highlights.delete(HIGHLIGHT);
      document.adoptedStyleSheets = document.adoptedStyleSheets.filter((sheet) => sheet !== style);
      delete window.__lector;
    },
  };
  window.__lector = lector;
  return "ok";
})();
