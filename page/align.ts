// Places pieces of text in a longer text, keeping their order.

/** A needle is looked for at no more than this many places. */
const MAX_OCCURRENCES = 64;

/** Where each needle starts in the text, or -1 where it isn't placed. Of all the places each
 * needle occurs, the choice taken is the in-order, non-overlapping one that covers the most
 * text: a weighted longest increasing subsequence, kept in a Fenwick tree over end positions.
 * Taking each needle's first occurrence after the last one instead would let a needle that
 * also occurs far down the page drag every needle after it past its own place. */
export function align(needles: string[], text: string): number[] {
  const size = text.length + 2;
  // For each end position, the best chain of placements ending at or before it.
  const best = new Float64Array(size);
  const bestAt = new Int32Array(size).fill(-1);
  const insert = (end: number, score: number, candidate: number) => {
    for (let i = end + 1; i < size; i += i & -i) {
      if (score > best[i]) {
        best[i] = score;
        bestAt[i] = candidate;
      }
    }
  };
  const before = (start: number): [number, number] => {
    let score = 0;
    let candidate = -1;
    for (let i = start + 1; i > 0; i -= i & -i) {
      if (best[i] > score) {
        score = best[i];
        candidate = bestAt[i];
      }
    }
    return [score, candidate];
  };
  const candidates: { needle: number; start: number; score: number; previous: number }[] = [];
  needles.forEach((needle, n) => {
    const own: { needle: number; start: number; score: number; previous: number }[] = [];
    for (
      let at = text.indexOf(needle);
      at >= 0 && own.length < MAX_OCCURRENCES;
      at = text.indexOf(needle, at + 1)
    ) {
      const [score, previous] = before(at);
      own.push({ needle: n, start: at, score: score + needle.length, previous });
    }
    // Inserted only once all are scored, so no chain holds one needle twice.
    for (const candidate of own) {
      candidates.push(candidate);
      insert(candidate.start + needle.length, candidate.score, candidates.length - 1);
    }
  });
  const starts = needles.map(() => -1);
  let at = -1;
  for (let i = 0; i < candidates.length; i++) {
    if (at < 0 || candidates[i].score > candidates[at].score) at = i;
  }
  for (; at >= 0; at = candidates[at].previous) {
    starts[candidates[at].needle] = candidates[at].start;
  }
  return starts;
}
