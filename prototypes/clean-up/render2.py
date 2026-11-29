"""The second listening round: the kinds the first round left open, each sentence heard with the
text around it and, where there is more than one candidate, several cleaned variants. Plays
nothing. Writes data/clean-up/listen/manifest2.json and its WAVs.

    uv run python prototypes/clean-up/render2.py      # then open http://127.0.0.1:8766/?round=2
"""

import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from clean import URL  # noqa: E402
from render import LISTEN, SPEED, VOICE, write_wav  # noqa: E402
from words import split  # noqa: E402

DATA = HERE.parents[1] / "data" / "clean-up"
GAP_S = 0.12
LETTERS = re.compile(r"[a-z]+")


# --- Saying a site's name and a web address -------------------------------------------------

def spoken_label(label: str) -> str:
    """One part of a domain, its run-together words split: "skillsyouneed" -> "skills you need"."""
    return " ".join(split(label)) if label.isalpha() else label


def spoken_host(host: str, subdomain: bool = True) -> str:
    labels = host.lower().removeprefix("www.").split(".")
    if not subdomain and len(labels) > 2:
        labels = labels[-2:]
    return " dot ".join(spoken_label(label) for label in labels)


def spoken_email(address: str) -> str:
    local, domain = address.split("@", 1)
    return " dot ".join(local.split(".")) + " at " + spoken_host(domain)


def _url_parts(match: re.Match[str]) -> tuple[str, str, str]:
    """The address without trailing punctuation, its host, and the punctuation."""
    whole = match.group(0)
    url = whole.rstrip(".,;:!?)’”")
    bare = re.sub(r"^(?:https?://)?(?:www\.)?", "", url)
    return url, bare, whole[len(url):]


def url_skipped(text: str) -> str:
    out = re.sub(URL, lambda m: _url_parts(m)[2], text)
    out = re.sub(r"\s+([.,;:!?])", r"\1", out)
    out = re.sub(r":\s*([.,;!?]|$)", r"\1", out)
    out = re.sub(r"^[\s,;:]+", "", out)
    return " ".join(out.split())


def url_site(text: str) -> str:
    def say(m: re.Match[str]) -> str:
        _, bare, tail = _url_parts(m)
        return spoken_host(bare.split("/")[0].split("?")[0]) + tail

    return re.sub(URL, say, text)


def url_full(text: str) -> str:
    def say(m: re.Match[str]) -> str:
        _, bare, tail = _url_parts(m)
        host, _, path = bare.partition("/")
        parts = [spoken_host(host)] + [p.replace(".", " dot ") for p in path.split("/") if p]
        return " slash ".join(parts) + tail

    return re.sub(URL, say, text)


DOMAIN = r"\b(?<![@/\w.])(?:[a-z0-9-]+\.)+(?:com|org|net|io|ai|dev|gov|edu|uk|co|rs|me)\b(?![\w/@])"
EMAIL = r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"


def domains_full(text: str) -> str:
    text = re.sub(EMAIL, lambda m: spoken_email(m.group(0)), text)
    return re.sub(DOMAIN, lambda m: spoken_host(m.group(0)), text)


def domains_short(text: str) -> str:
    text = re.sub(EMAIL, lambda m: spoken_email(m.group(0)), text)
    return re.sub(DOMAIN, lambda m: spoken_host(m.group(0), subdomain=False), text)


# --- Multipliers, the tilde and Roman numerals ----------------------------------------------

SUFFIX = r"(?<![\w.])(\d+(?:\.\d+)?)\s?[×x](?![\w])(?!\s?\d)"


def multiplier(text: str) -> str:
    return re.sub(SUFFIX, lambda m: f"{m.group(1)} {'time' if m.group(1) == '1' else 'times'}", text)


def tilde_dropped(text: str) -> str:
    return re.sub(r"(?<=\w)~(?=\d)", " ", re.sub(r"(?<!\w)~\s?(?=\d)", "", text))


ROMAN = {"II": "2", "III": "3", "IV": "4", "XIV": "14"}
REGNAL = {"III": "the Third"}


def roman(text: str) -> str:
    def say(m: re.Match[str]) -> str:
        before, numeral = m.group(1), m.group(2)
        if before in ("Richard", "Henry", "Elizabeth", "George", "Louis"):
            return f"{before} {REGNAL.get(numeral, ROMAN[numeral])}"
        return f"{before} {ROMAN[numeral]}"

    return re.sub(r"\b([A-Z][A-Za-z”“]*) (II|III|IV|XIV)\b", say, text)


# --- Picking passages -----------------------------------------------------------------------

def table_runs(sentences: list[dict]) -> list[tuple[int, int]]:
    runs, i = [], 0
    while i < len(sentences):
        if sentences[i].get("table"):
            j = i
            while j < len(sentences) and sentences[j].get("table"):
                j += 1
            runs.append((i, j))
            i = j
        else:
            i += 1
    return runs


def main() -> None:
    pages = {p["id"]: p for p in json.loads((DATA / "sentences.json").read_text(encoding="utf-8"))}

    from lector.core.engine import KokoroSynth

    synth = KokoroSynth(VOICE)
    made: dict[str, np.ndarray] = {}

    def speech(text: str) -> np.ndarray:
        if text not in made:
            made[text] = synth.synthesize(text, VOICE, SPEED).audio if text.strip() else np.zeros(0, np.float32)
        return made[text]

    def passage(texts: list[str]) -> str:
        """The sentences one after another, as a reading plays them, in one WAV."""
        import hashlib

        name = hashlib.sha1(f"{VOICE}|{SPEED}|" .encode() + "\x00".join(texts).encode()).hexdigest()[:16] + ".wav"
        if not (LISTEN / name).exists():
            gap = np.zeros(round(GAP_S * 24_000), np.float32)
            parts = []
            for text in texts:
                parts += [speech(text), gap]
            write_wav(LISTEN / name, np.concatenate(parts) if parts else gap)
        return name

    def item(group: str, page_id: str, index: int, variants: list[tuple[str, str, str]], before: int = 1, after: int = 1, spans: str | None = None) -> dict:
        """One sentence with `before` and `after` sentences around it, and each variant of it."""
        page = pages[page_id]
        texts = [s["t"] for s in page["sentences"]]
        first, last = max(0, index - before), min(len(texts), index + 1 + after)
        context_before, text, context_after = texts[first:index], texts[index], texts[index + 1 : last]
        out = {
            "key": f"r2/{group}/{page_id}/{index}",
            "page": page_id,
            "url": page["url"],
            "title": page["title"],
            "before": context_before,
            "text": text,
            "after": context_after,
            "spans": [[m.start(), m.end()] for m in re.finditer(spans, text)] if spans else [],
            "now_audio": passage(context_before + [text] + context_after),
            "variants": [],
        }
        for name, label, cleaned in variants:
            out["variants"].append({"name": name, "label": label, "text": cleaned, "audio": passage(context_before + [cleaned] + context_after)})
        return out

    def find(pattern: str, limit: int, per_page: int = 1, exclude: tuple[str, ...] = ()) -> list[tuple[str, int]]:
        found, counts, seen = [], {}, set()
        ordered = sorted(pages.values(), key=lambda p: not p["id"].startswith("brickle"))
        for page in ordered:
            for i, s in enumerate(page["sentences"]):
                if s.get("code") or not re.search(pattern, s["t"]) or any(x in s["t"] for x in exclude) or s["t"] in seen:
                    continue
                if counts.get(page["id"], 0) >= per_page:
                    continue
                counts[page["id"]] = counts.get(page["id"], 0) + 1
                seen.add(s["t"])
                found.append((page["id"], i))
        return found[:limit]

    groups = []

    # Web addresses: skipped, the site's name, or the whole address as people say one.
    items = []
    for page_id, i in find(URL, 6):
        t = pages[page_id]["sentences"][i]["t"]
        items.append(item("urls", page_id, i, [("skip", "Skipped", url_skipped(t)), ("site", "Site name", url_site(t)), ("full", "Whole address, spoken", url_full(t))], spans=URL))
    groups.append({"name": "urls", "title": "Web addresses", "does": "Three ways to say an address: skip it silently (Speechify's, NaturalReader's and Audeus's optional skip), say the site's name (audiobook narration advice), or say the whole address as people say one aloud, without https or www, with dot and slash (GOV.UK). Screen readers such as VoiceOver read it in full.", "items": items})

    # Site names and emails: words split and "dot" said, with and without the subdomain.
    items = []
    for page_id, i in find(DOMAIN + "|" + EMAIL, 8, exclude=("http", "www.")):
        t = pages[page_id]["sentences"][i]["t"]
        variants = [("full", "Spoken, whole", domains_full(t))]
        if domains_short(t) != domains_full(t):
            variants.append(("short", "Spoken, no subdomain", domains_short(t)))
        items.append(item("domains", page_id, i, variants, before=0, after=0, spans=DOMAIN + "|" + EMAIL))
    groups.append({"name": "domains", "title": "Site names and emails", "does": "Says the dot as \"dot\", splits a part's run-together words where misaki's dictionary finds them (skillsyouneed → skills you need; a name it doesn't know stays whole), and says an email's @ as \"at\". Where there's a subdomain (forum.defcon.org), a second variant leaves it out.", "items": items})

    # Tables, read whole, after the two sentences before them.
    items = []
    for page_id in ("brickle-12142", "brickle-1212", "brickle-1835", "public-42", "public-53", "public-73"):
        page = pages[page_id]
        for start, end in table_runs(page["sentences"]):
            cells = page["sentences"][start:end]
            if not any(c.get("heading") for c in cells):
                continue
            texts = [s["t"] for s in page["sentences"]]
            before = texts[max(0, start - 2) : start]
            after = texts[end : end + 1]
            headed = [f"{c['heading']}: {c['t']}" if c.get("heading") else c["t"] for c in cells]
            first_headed = next(k for k, c in enumerate(cells) if c.get("heading"))
            no_header_row = [h for k, h in enumerate(headed) if k >= first_headed]
            plain = [c["t"] for c in cells]
            items.append({
                "key": f"r2/table/{page_id}/{start}",
                "page": page_id, "url": page["url"], "title": page["title"],
                "before": before, "text": " · ".join(plain), "after": after, "spans": [],
                "now_audio": passage(before + plain + after),
                "variants": [
                    {"name": "headings", "label": "Headings before cells", "text": " · ".join(headed), "audio": passage(before + headed + after)},
                    {"name": "headings-no-row", "label": "Headings before cells, heading row not read", "text": " · ".join(no_header_row), "audio": passage(before + no_header_row + after)},
                ],
            })
            break
    groups.append({"name": "table", "title": "Tables in context", "does": "Each table read whole, after the two sentences before it and with the one after it. Cells are shown joined by · here; each is its own sentence when read. Variants: each cell after its column's heading, and the same without reading the heading row itself first.", "items": items})

    # Multipliers: a number followed by x or ×, said as "times" ("1 time" for 1).
    items = []
    for page_id, i in find(SUFFIX, 8, per_page=2):
        t = pages[page_id]["sentences"][i]["t"]
        items.append(item("multipliers", page_id, i, [("times", "N times", multiplier(t))], spans=SUFFIX))
    groups.append({"name": "multipliers", "title": "A number followed by x or ×", "does": "Just one of round 1's cases: a number with x or × after it (5x, 1.12×), heard with the sentences either side. Says it as \"5 times\", \"1.12 times\", and \"1 time\" for 1. The x or × between two numbers (16.5 × 16 cm) was settled in round 1: it's said as \"times\".", "items": items})

    # The tilde, dropped without a word.
    items = []
    for page_id, i in find(r"~\s?\d", 6):
        t = pages[page_id]["sentences"][i]["t"]
        items.append(item("tilde", page_id, i, [("dropped", "~ dropped", tilde_dropped(t))], before=0, after=0, spans=r"~\s?\d+"))
    groups.append({"name": "tilde", "title": "A tilde before a number, dropped", "does": "Drops a ~ before a number without saying anything in its place, as you suggested.", "items": items})

    # Roman numerals after a capitalised word.
    items = []
    picks = [("public-76", "CHAPTER II"), ("public-76", "CHAPTER III"), ("brickle-11218", "Cosmopolitics II"), ("brickle-3886", "Agalma II"), ("brickle-3987", "lead II"), ("brickle-4006", "Bureau IV"), ("brickle-6157", "Final Fantasy XIV"), ("public-75", "Richard III")]
    for page_id, needle in picks:
        i = next(k for k, s in enumerate(pages[page_id]["sentences"]) if needle in s["t"])
        t = pages[page_id]["sentences"][i]["t"]
        cleaned = roman(t) if needle != "lead II" else t.replace("lead II", "lead 2")
        items.append(item("roman", page_id, i, [("number", "As a number", cleaned)], before=0, after=0, spans=r"\b(?:II|III|IV|XIV)\b"))
    groups.append({"name": "roman", "title": "Roman numerals", "does": "Says a Roman numeral as a number: CHAPTER II as chapter two, Final Fantasy XIV as fourteen, and Richard III as Richard the Third. The same letters are acronyms elsewhere (IV fluid, the VI index, X the site, DC, CD, CLI), so the rule has to tell them apart: see the reach in the chat.", "items": items})

    for group in groups:
        print(f"{group['name']}: {len(group['items'])} to hear")
    (LISTEN / "manifest2.json").write_text(json.dumps({"voice": VOICE, "speed": SPEED, "groups": [{**g, "listen_only": False, "reach": None} for g in groups]}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
