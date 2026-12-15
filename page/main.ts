// The page script Lector injects into the Safari tab it reads. It finds the article in the
// live DOM, splits it into sentences, highlights the one being read, and queues the ⌥-key
// commands for the app's next tick. It changes nothing in the page's DOM, and `destroy`
// removes everything it added. The build wraps it in one function, so `window.__lector` is
// its only global, and ends it with "ok", the completion value that tells the app it loaded.
//
// No other module touches the page when it loads: everything that does happens here, in
// order, after an earlier copy has been destroyed.

import { type Block, extract } from "./extract";
import { createHighlight } from "./highlight";
import { listenForKeys } from "./keys";
import { breaksOf, marksOf } from "./marks";
import { type Located, locateSentences, rangeOf } from "./sentences";
import { collapse } from "./stream";

// A page injected twice keeps only the newest script.
window.__lector?.destroy();

const highlight = createHighlight();

// Commands given since the last tick.
let queued: Command[] = [];
const stopListening = listenForKeys((command) => queued.push(command));

// The article as `init` found it, and the sentence highlighted now (-1 for none).
let blocks: Block[] = [];
let sentences: Located[] = [];
let highlighted = -1;

function show(index: number): void {
  if (index === highlighted) return;
  highlighted = index;
  const sentence = sentences[index];
  highlight.show(sentence === undefined ? undefined : rangeOf(blocks, sentence));
}

const lector: LectorPage = {
  token: null,
  init(request) {
    lector.token = request.token;
    blocks = extract();
    sentences = locateSentences(blocks);
    highlighted = -1;
    return {
      title: collapse(document.title),
      sentences: sentences.map((sentence) => {
        const block = blocks[sentence.block];
        if (block.nodes.length === 0) {
          return { t: sentence.text, p: block.paragraph, unplaced: true };
        }
        const answer: PageSentence = { t: sentence.text, p: block.paragraph };
        const marks = marksOf(block, sentence.start, sentence.end);
        if (marks.length > 0) answer.marks = marks;
        const breaks = breaksOf(block, sentence.start, sentence.end);
        if (breaks.length > 0) answer.breaks = breaks;
        return answer;
      }),
    };
  },
  tick(state) {
    show(state.cur);
    const given = queued;
    queued = [];
    return given;
  },
  destroy() {
    stopListening();
    highlight.remove();
    delete window.__lector;
  },
};
window.__lector = lector;
