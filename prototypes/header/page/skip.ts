// The skip rules: what Readability keeps, or the body's other steps find, that isn't read.
// Each rule has a name, which a skipped piece carries. A rule looks at the live elements from
// the one a piece's text starts in up to the element holding the whole body, so a class on
// the article itself doesn't skip all of it.

import { isProse, names, type Piece, RELATED, words } from "./pieces";
import { collapse } from "./stream";

const CAPTION = /caption|credit/i;
// Not "subscriber" or a bare "paywall": sites put those on the article's own paragraphs.
const CALL_TO_ACTION =
  /newsletter|subscribe(?!r)|sign-?up|promo|(^|[-_ ])cta([-_ ]|$)|paywall-?(overlay|prompt|modal|banner|message)|donat|membership/i;
const SHARE = /(^|[-_ ])(share|sharing|social)/i;
const REFERENCE_LIST =
  /(^|[-_ ])(references?|bibliography|ref-?list|reflist|citation-?list)([-_ ]|$)/i;
// Text that opens like a call to action.
const CALL_TO_ACTION_TEXT =
  /^(subscribe|sign up|sign in|log in|join|support (us|our)|donate|get (our|the) newsletter|already a subscriber|become a (member|subscriber)|follow us)/i;
const BOILERPLATE =
  "nav, footer, aside, [role=navigation], [role=contentinfo], [role=complementary]";

// Headings that open a section after the article.
const REFERENCES_HEADING =
  /^(references|bibliography|works cited|literature cited|cited works|reference list|endnotes)$/i;
// A journal's back matter and how to cite it. Acknowledgements and data availability are read.
const BACK_MATTER_HEADING =
  /^(funding( information)?|ethics declarations|competing interests|conflicts? of interest|additional information|rights and permissions|reprints and permissions|about this article|publisher'?s note|supplementary (information|materials?)|author contributions|(article )?citation|cite this article|how to cite( this article)?)$/i;
const RELATED_HEADING =
  /^(related (content|articles?|posts?|reading|stories)|see also|further reading)$/i;
const AUTHOR_HEADING =
  /^(about the authors?|authors?|author information|author bio(graphy)?|biographies|contributors?)$/i;
const COMMENTS_HEADING = /^(\d+ )?(comments?|responses?|leave a (reply|comment))$/i;
// An author section is read when this share of its words are prose: a bio, not names and
// addresses.
const PROSE_SHARE = 0.6;

/** What a rule looks at: the live element a piece's text starts in, its ancestors up to the
 * element holding the whole body, the element the text came from, and the text. */
interface Context {
  live: Element;
  chain: Element[];
  source: Element;
  text: string;
}

interface Rule {
  name: string;
  skips: (context: Context) => boolean;
}

/** A table of contents: at least four links, nearly all of them jumping within the page, with
 * little text besides. */
function isContents(element: Element): boolean {
  const links = [...element.querySelectorAll("a[href]")];
  const inPage = links.filter((a) => /^#./.test(a.getAttribute("href") ?? ""));
  const all = words(collapse(element.textContent ?? ""));
  const linked = inPage.reduce((sum, a) => sum + words(collapse(a.textContent ?? "")), 0);
  return inPage.length >= 4 && inPage.length >= 0.8 * links.length && linked >= 0.8 * all;
}

const named = (context: Context, pattern: RegExp) =>
  context.chain.some((element) => pattern.test(names(element)));

function rules(): Rule[] {
  const contents = new Map<Element, boolean>();
  const inContents = (element: Element) => {
    let known = contents.get(element);
    if (known === undefined) {
      known = isContents(element);
      contents.set(element, known);
    }
    return known;
  };
  return [
    {
      name: "caption",
      skips: (c) =>
        c.source.closest("figure, figcaption") !== null ||
        c.live.closest("figure, figcaption") !== null ||
        named(c, CAPTION),
    },
    { name: "related", skips: (c) => named(c, RELATED) },
    // A table of facts beside an encyclopedia article. Only a table: ModDB names its
    // description box "infobox".
    {
      name: "infobox",
      skips: (c) =>
        c.chain.some((e) => e.localName === "table" && /(^|[-_ ])infobox([-_ ]|$)/i.test(names(e))),
    },
    {
      name: "call to action",
      skips: (c) =>
        named(c, CALL_TO_ACTION) ||
        (c.text.length < 300 && CALL_TO_ACTION_TEXT.test(c.text)) ||
        // A short paragraph whose link is a sign-up: "Want the best of VICE News…? Sign up here."
        (c.text.length < 200 &&
          [...(c.live.closest("p, li") ?? c.live).querySelectorAll("a")].some((a) =>
            CALL_TO_ACTION_TEXT.test(collapse(a.textContent ?? "")),
          )),
    },
    // A pop-up, a sticky banner or a player: a box fixed to the window or stuck to an edge. The
    // chain stops below the element holding the body, so a body in such a box is still read.
    {
      name: "pop-up",
      skips: (c) =>
        c.chain.some((e) => {
          const position = getComputedStyle(e).position;
          return position === "fixed" || position === "sticky";
        }),
    },
    { name: "share", skips: (c) => named(c, SHARE) },
    { name: "contents", skips: (c) => c.chain.some(inContents) },
    {
      name: "breadcrumbs",
      skips: (c) =>
        c.chain.some(
          (e) =>
            /breadcrumb/i.test(`${names(e)} ${e.getAttribute("aria-label") ?? ""}`) ||
            e.matches('[itemtype*="BreadcrumbList"]'),
        ),
    },
    {
      name: "boilerplate",
      skips: (c) =>
        c.chain.some((e) => e.matches(BOILERPLATE)) ||
        /^From Wikipedia, the free encyclopedia$/.test(c.text),
    },
  ];
}

/** The level of the heading a piece's text is in, or 0: h1 to h6, or 7 for a paragraph that is
 * all bold text, which stands in for a heading on some sites. */
function headingLevel(live: Element): number {
  const heading = live.closest("h1, h2, h3, h4, h5, h6");
  if (heading !== null) return Number(heading.localName[1]);
  const block = live.closest("p");
  if (block === null || block.querySelector("strong, b") === null) return 0;
  const bold = [...block.querySelectorAll("strong, b")].map((b) => b.textContent ?? "").join(" ");
  return collapse(block.textContent ?? "") === collapse(bold) ? 7 : 0;
}

/** Sections after the article: from a heading such as "References" or "Comments" up to the
 * next heading of the same or a higher level, or the end of the element around the heading.
 * A heading is an h1 to h6, a paragraph of bold text, or a piece that is one of these names and
 * opens its block. An author section is skipped only when it isn't prose, and a section of
 * related links ends where prose starts again. Anything inside an element named as a reference
 * list is skipped too. */
function skipSections(pieces: Piece[], lives: Element[], container: Element | null): void {
  const kinds = [
    { heading: REFERENCES_HEADING, rule: "references" },
    { heading: BACK_MATTER_HEADING, rule: "back matter" },
    { heading: RELATED_HEADING, rule: "back matter", endsAtProse: true },
    { heading: AUTHOR_HEADING, rule: "back matter", unlessProse: true },
    { heading: COMMENTS_HEADING, rule: "comments" },
  ];
  interface Open {
    level: number;
    scope: Element;
    rule: string;
    unlessProse?: boolean;
    endsAtProse?: boolean;
    members: Piece[];
  }
  let open: Open | null = null;
  const close = (section: Open) => {
    const [, ...rest] = section.members;
    const total = rest.reduce((n, p) => n + words(p.text), 0);
    const prose = rest.filter((p) => isProse(p.text)).reduce((n, p) => n + words(p.text), 0);
    if (!(section.unlessProse && total > 0 && prose >= PROSE_SHARE * total)) {
      for (const piece of section.members) piece.rule ??= section.rule;
    }
  };
  const bare = (text: string) => collapse(text.replaceAll("\u00ad", ""));
  for (const [i, piece] of pieces.entries()) {
    const live = lives[i];
    const kind = kinds.find((k) => k.heading.test(bare(piece.text).replace(/[:.]$/, "")));
    // A block that opens with one of these names stands in for a heading; a label inside a
    // sentence or list item doesn't.
    const block = live.closest("p, div, li, td, section, article");
    const opens = block !== null && bare(block.textContent ?? "").startsWith(bare(piece.text));
    const level = headingLevel(live) || (kind !== undefined && opens ? 7 : 0);
    if (
      open !== null &&
      ((level > 0 && level <= open.level) ||
        !open.scope.contains(live) ||
        (open.endsAtProse && isProse(piece.text)))
    ) {
      close(open);
      open = null;
    }
    if (kind !== undefined && level > 0 && open === null) {
      // The element around the heading: its nearest ancestor holding more than the heading
      // and a link beside it (Wikipedia's "[edit]").
      let scope: Element = live;
      while (
        scope.parentElement !== null &&
        scope !== container &&
        collapse(scope.textContent ?? "").length <= piece.text.length + 20
      ) {
        scope = scope.parentElement;
      }
      open = { level, scope, members: [], ...kind };
    }
    open?.members.push(piece);
    for (let at: Element | null = live; at !== null && at !== container; at = at.parentElement) {
      if (at === document.body) break;
      // A heading's id is made from its own words ("Partial_bibliography"), so only its class
      // counts.
      const name = /^h[1-6]$/.test(at.localName) ? (at.getAttribute("class") ?? "") : names(at);
      if (REFERENCE_LIST.test(name)) {
        piece.rule ??= "references";
        break;
      }
    }
  }
  if (open !== null) close(open);
}

/** Marks each piece a rule skips with the rule's name. `lives` holds the live element each
 * piece's text starts in, and `container` the element holding them all. */
export function skip(pieces: Piece[], lives: Element[], container: Element | null): void {
  const all = rules();
  pieces.forEach((piece, i) => {
    const live = lives[i];
    const stop =
      container !== null && container !== live && container.contains(live)
        ? container
        : document.body;
    const chain: Element[] = [];
    for (let at: Element | null = live; at !== null && at !== stop; at = at.parentElement) {
      chain.push(at);
    }
    const context = { live, chain, source: piece.source, text: piece.text };
    const rule = all.find((r) => r.skips(context));
    if (rule !== undefined) piece.rule = rule.name;
  });
  skipSections(pieces, lives, container);
}
