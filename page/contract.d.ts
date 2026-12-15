// The messages Lector's app and this page script exchange. Each type has a twin in the
// Python package's `lector.safari.contract`, and the example messages in `tests/contract/`
// are checked against both sides.

/** What the page script defines as `window.__lector`. */
interface LectorPage {
  /** The reading's token, given to `init`, for the app to check on every call; null before. */
  token: string | null;
  /** Finds the article and splits it into sentences. */
  init(request: InitRequest): InitAnswer;
  /** Takes the app's state, and hands over the commands given since the last tick. */
  tick(state: TickState): Command[];
  /** Removes everything the page script added, `window.__lector` included. */
  destroy(): void;
}

interface Window {
  __lector?: LectorPage;
}

interface InitRequest {
  token: string;
}

/** The page's title, `document.title` with whitespace collapsed, and its article's sentences. */
interface InitAnswer {
  title: string;
  sentences: PageSentence[];
}

/** A sentence's text exactly as on the page, with whitespace collapsed, and the index of the
 * paragraph it's in. An unplaced sentence isn't on the page: it is read with nothing highlighted.
 * The page script answers none at present, since it reads nothing only the page's metadata holds,
 * such as a byline the page doesn't show. A placed one says what only the page can
 * tell about its text, as offsets in `t` in UTF-16 units, each present only when there are some:
 * the [start, end) of each footnote marker, which isn't spoken, and where two of the page's
 * boxes meet with nothing between them in its text, which is spoken as a pause. */
interface PageSentence {
  t: string;
  p: number;
  unplaced?: true;
  marks?: [number, number][];
  breaks?: number[];
}

/** The app's state on each tick: the sentence to highlight. */
interface TickState {
  cur: number;
}

type Command =
  | { cmd: "toggle" }
  | { cmd: "next" }
  | { cmd: "prev" }
  | { cmd: "nextPara" }
  | { cmd: "prevPara" }
  | { cmd: "speed"; delta: number }
  | { cmd: "jump"; i: number }
  | { cmd: "setSpeed"; value: number }
  | { cmd: "voice"; voice: string };
