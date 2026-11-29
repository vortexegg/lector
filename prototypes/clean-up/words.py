"""Splits a run of letters with no separators, such as a domain's "skillsyouneed", into the
English words it is made of, using misaki's own pronunciation dictionaries: gold entries
cost less than silver ones, and short pieces cost more unless they are common words. A run
too short, or with no split cheap enough, is left whole, so "reddit" stays one word.
"""

import functools
import importlib.resources
import json

COMMON_SHORT = set(
    "a i an as at be by do go he if in is it me my no of on or so to up us we you the and for "
    "not are was can but our new all one two ten get how why who out off now day way big top "
    "art law web dev pro hub ink age air sun sea man men war end".split()
)
MIN_LENGTH = 8


@functools.cache
def _lexicon() -> tuple[frozenset[str], frozenset[str]]:
    data = importlib.resources.files("misaki").joinpath("data")
    gold = {w.lower() for w in json.loads(data.joinpath("us_gold.json").read_text(encoding="utf-8")) if w.isalpha()}
    silver = {w.lower() for w in json.loads(data.joinpath("us_silver.json").read_text(encoding="utf-8")) if w.isalpha()}
    return frozenset(gold), frozenset(silver - gold)


def _cost(piece: str) -> float | None:
    gold, silver = _lexicon()
    if piece not in gold and piece not in silver:
        return None
    if len(piece) <= 2 and piece not in COMMON_SHORT:
        return None
    cost = 1.0 if piece in gold else 2.5
    if len(piece) == 3 and piece not in COMMON_SHORT:
        cost += 2
    return cost


def split(run: str) -> list[str]:
    text = run.lower()
    gold, silver = _lexicon()
    if len(text) < MIN_LENGTH or not text.isalpha() or text in gold:
        return [run]

    @functools.cache
    def best(i: int) -> tuple[float, tuple[str, ...]] | None:
        if i == len(text):
            return 0.0, ()
        found = None
        for j in range(i + 1, len(text) + 1):
            cost = _cost(text[i:j])
            rest = best(j) if cost is not None else None
            if cost is not None and rest is not None and (found is None or cost + rest[0] < found[0]):
                found = (cost + rest[0], (text[i:j], *rest[1]))
        return found

    found = best(0)
    # More than two pieces a word on average means it was guessed, not found.
    if found is None or len(found[1]) < 2 or found[0] > 1.6 * len(found[1]):
        return [run]
    return list(found[1])


if __name__ == "__main__":
    for w in (
        "skillsyouneed afutureworththinkingabout thispersondoesnotexist defcon amazon kottke "
        "simonsfoundation reddit wikipedia github substack tmsnrt cloomba nytimes theatlantic "
        "quantamagazine openrouter newyorker washingtonpost lesswrong astralcodexten paulgraham "
        "danluu openculture ycombinator arstechnica theverge techcrunch goodreads charlotte "
        "simonsfoundation skillsyouneed archive crates snopes"
    ).split():
        print(f"{w:28} {' '.join(split(w))}")
