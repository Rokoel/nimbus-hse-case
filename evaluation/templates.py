"""Template groups: exact and close variants of the same text, used to keep repeated wording out of both sides
of a split.

The pack builds texts from about 10,000 reusable sentences (complaint phrases, greetings, fillers, sign-offs) and
varies amounts, names and case. Two records are in the same group when
  * their exact template matches (lowercased, amounts and numbers removed, punctuation ignored), or
  * they are close variants: after also dropping greetings and the most common fillers, the Jaccard similarity
    of their word-trigram sets is at least CLOSE (and they share at least one trigram).
Groups are the connected components of those links, across both sources.

    python evaluation/templates.py     # prints group statistics for the labeled and reserved records
"""
from __future__ import annotations

import re
from collections import defaultdict

CLOSE = 0.5
GREETING = re.compile(
    r"^(?:(?:hi|hello|hey|good (?:morning|afternoon|evening)|guys|team|hi team|hello team|dear support|so|look|"
    r"honestly|ok|okay|urgent|well|please|sorry)\b[\s,.!:]*)+")


def exact(text: str) -> str:
    t = re.sub(r"\$?\d[\d.,:/]*", " ", text.lower())
    return " ".join(re.findall(r"[a-z']+", t))


def _sentences(text: str) -> list:
    t = re.sub(r"\$?\d[\d.,:/]*", "#", text.lower())
    out = []
    for p in re.split(r"(?<=[.!?])\s+|\n+", t):
        s = GREETING.sub("", " ".join(re.findall(r"[a-z#']+", p)))
        if s:
            out.append(s)
    return out


def core_trigrams(text: str, filler: set) -> set:
    words = []
    for s in _sentences(text):
        if s not in filler:
            words += s.split()
    if len(words) < 3:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i:i + 3]) for i in range(len(words) - 2)}


def filler_sentences(all_texts, top: int = 120) -> set:
    """The most frequent sentences of the whole pack that carry no topic word: greetings, praise, sign-offs."""
    topic_word = re.compile(r"pay|cashback|cash back|find|menu|home|screen|button|search|category|categor|cap\b|"
                            r"rate|stuck|pending|hang|freez|charged|money|card|bill|refund|transfer|update|redesign")
    df = defaultdict(int)
    for t in all_texts:
        for s in set(_sentences(t)):
            df[s] += 1
    ranked = sorted(df.items(), key=lambda kv: -kv[1])
    return {s for s, _ in ranked[:top] if not topic_word.search(s)}


def groups(items: dict, all_texts) -> dict:
    """items: record_id -> text. Returns record_id -> group id (the smallest record_id in the group)."""
    filler = filler_sentences(all_texts)
    parent = {k: k for k in items}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    by_exact = defaultdict(list)
    for k, t in items.items():
        by_exact[exact(t)].append(k)
    for ks in by_exact.values():
        for k in ks[1:]:
            union(ks[0], k)
    grams = {k: core_trigrams(t, filler) for k, t in items.items()}
    index = defaultdict(list)
    for k, g in grams.items():
        for x in g:
            index[x].append(k)
    for k, g in grams.items():
        if not g:
            continue
        cand = set()
        for x in g:
            if len(index[x]) <= 400:          # a trigram shared by hundreds of texts is a stock phrase, not a template
                cand.update(index[x])
        for o in cand:
            if o <= k or find(o) == find(k):
                continue
            h = grams[o]
            if h and len(g & h) / len(g | h) >= CLOSE:
                union(k, o)
    return {k: find(k) for k in items}


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    import csv
    import json
    import sys
    from collections import Counter
    from pathlib import Path
    ROOT = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(ROOT))
    from nimbus import ingest
    recs = {r["record_id"]: r for r in ingest.load_pack().records}
    ids = set()
    for f in (ROOT / "evaluation/data/labels").glob("*_labels.csv"):
        with open(f, newline="", encoding="utf-8") as fh:
            ids |= {r["record_id"] for r in csv.DictReader(fh)}
    final = ROOT / "evaluation/data/splits_final.json"
    if final.exists():
        ids |= {k for v in json.loads(final.read_text(encoding="utf-8"))["ids"].values() for k in v}
    items = {k: recs[k]["text"] for k in ids if recs[k]["text"].strip()}
    g = groups(items, [r["text"] for r in recs.values()])
    sizes = Counter(g.values())
    print(f"{len(items)} non-empty records, {len(sizes)} groups; largest {sizes.most_common(5)}")
    print("exact templates:", len({exact(t) for t in items.values()}))
