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

interface InitAnswer {
  sentences: PageSentence[];
}

/** A sentence's text exactly as on the page, and the index of the block it's in. */
interface PageSentence {
  t: string;
  p: number;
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
