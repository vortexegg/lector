// The skip rules: what Readability keeps, or the body's other steps find, that isn't read.
// Each rule has a name, which a skipped piece carries. A rule looks at the live elements from
// the one a piece's text starts in up to the element holding the whole body, so a class on
// the article itself doesn't skip all of it.

import { names, type Piece, RELATED, words } from "./pieces";
import { collapse } from "./stream";

const CAPTION = /caption|credit/i;
// Not "subscriber" or a bare "paywall": sites put those on the article's own paragraphs.
const CALL_TO_ACTION =
  /newsletter|subscribe(?!r)|sign-?up|promo|(^|[-_ ])cta([-_ ]|$)|paywall-?(overlay|prompt|modal|banner|message)|donat|membership/i;
const SHARE = /(^|[-_ ])(share|sharing|social)/i;
// Text that opens like a call to action.
const CALL_TO_ACTION_TEXT =
  /^(subscribe|sign up|sign in|log in|join|support (us|our)|donate|get (our|the) newsletter|already a subscriber|become a (member|subscriber)|follow us)/i;
const BOILERPLATE =
  "nav, footer, aside, [role=navigation], [role=contentinfo], [role=complementary]";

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
}
