"""Explicit, inspectable topic rules.

Every assignment carries the rule ID, the exact matched span (offsets into the displayed text) and the
taxonomy version, so a lead can see *why* a quote was counted.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import config

TOKEN = re.compile(r"[a-z][a-z'\-]*")
NEGATOR = re.compile(r"\b(?:never|not|no longer|n't|without|no)\b")
SENT_BOUND = re.compile(r"[.!?\n]")
REAL_WORDS_FILE = Path(__file__).resolve().parent / "real_words.txt"


@dataclass
class Evidence:
    topic: str
    rule_id: str
    start: int
    end: int
    matched: str


@dataclass
class Result:
    status: str                      # topic | empty | near_miss | vague | other_issue | no_issue
    evidence: list = field(default_factory=list)
    near_miss: list = field(default_factory=list)

    @property
    def topics(self) -> list:
        return [e.topic for e in self.evidence]


def _edit1(a: str, b: str) -> bool:
    """True when b is one insertion, deletion, substitution or adjacent swap away from a."""
    la, lb = len(a), len(b)
    if a == b or abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return (len(diff) == 2 and diff[1] == diff[0] + 1
                and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    short, long_ = (a, b) if la < lb else (b, a)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


class Classifier:
    def __init__(self, taxonomy_path: Path = config.TAXONOMY):
        tax = json.loads(Path(taxonomy_path).read_text(encoding="utf-8"))
        self.version = tax["version"]
        self.taxonomy = tax
        lex = tax["lexicon"]

        def expand(p: str) -> re.Pattern:
            for k, v in lex.items():
                p = p.replace("{" + k + "}", v)
            return re.compile(p)

        self.topics = []
        for t in tax["topics"]:
            rules = [{"id": r["id"], "re": expand(r["pattern"]),
                      "unless": expand(r["unless"]) if r.get("unless") else None,
                      "negatable": r.get("negatable", False), "note": r.get("note", "")}
                     for r in t["rules"]]
            self.topics.append({"id": t["id"], "label": t["label"], "owner": t["owner"],
                                "rules": rules, "near_miss": expand(t["near_miss"])})
        self.topic_ids = [t["id"] for t in self.topics]
        self.anchors = [a for a in tax["anchors"] if len(a) >= 5]
        self.real_words = set(tax["anchors"])
        if REAL_WORDS_FILE.exists():
            self.real_words |= set(REAL_WORDS_FILE.read_text(encoding="utf-8").split())
        res = tax["residual"]
        self.re_problem = expand(res["problem"])
        self.re_vague = expand(res["vague"])
        self._repair_cache: dict = {}

    # ---------- normalisation with an offset map back to the displayed text ----------
    def _repair(self, token: str) -> str:
        if token in self._repair_cache:
            return self._repair_cache[token]
        fixed = token
        if len(token) >= 4 and token not in self.real_words:
            for a in self.anchors:
                if _edit1(a, token):
                    fixed = a
                    break
        self._repair_cache[token] = fixed
        return fixed

    def normalise(self, text: str) -> tuple[str, list]:
        low = "".join(c.lower() if len(c.lower()) == 1 else c for c in text)
        low = low.replace("’", "'").replace("‘", "'")
        out, idx, pos = [], [], 0
        for m in TOKEN.finditer(low):
            out.append(low[pos:m.start()])
            idx.extend(range(pos, m.start()))
            tok = m.group(0)
            fixed = self._repair(tok)
            out.append(fixed)
            if fixed == tok:
                idx.extend(range(m.start(), m.end()))
            else:   # every char of the repaired token points into the original token
                idx.extend(min(m.start() + i, m.end() - 1) for i in range(len(fixed)))
            pos = m.end()
        out.append(low[pos:])
        idx.extend(range(pos, len(low)))
        idx.append(len(low))
        return "".join(out), idx

    # ---------- classification ----------
    @staticmethod
    def _sentence(norm: str, start: int, end: int) -> str:
        left = max((m.end() for m in SENT_BOUND.finditer(norm, 0, start)), default=0)
        right = SENT_BOUND.search(norm, end)
        return norm[left:right.start() if right else len(norm)]

    def classify(self, text: str) -> Result:
        if not (text or "").strip():
            return Result(status="empty")
        norm, idx = self.normalise(text)
        evidence = []
        for t in self.topics:
            for r in t["rules"]:
                hit = None
                for m in r["re"].finditer(norm):
                    if r["negatable"]:
                        # the negation window never crosses into the previous sentence (v1.1, bug B1)
                        lo = max(0, m.start() - 12)
                        lo = max((b.end() for b in SENT_BOUND.finditer(norm, lo, m.start())), default=lo)
                        before = norm[lo:m.start()]
                        if NEGATOR.search(m.group(0)) or NEGATOR.search(before):
                            continue
                    if r["unless"] and r["unless"].search(self._sentence(norm, m.start(), m.end())):
                        continue
                    hit = m
                    break
                if hit:
                    s, e = idx[hit.start()], idx[hit.end() - 1] + 1
                    evidence.append(Evidence(t["id"], r["id"], s, e, text[s:e]))
                    break
        # Partial evidence is tracked per topic, also next to a supported topic: one supported issue must not
        # hide an unresolved second one from the audit queue.
        supported = {e.topic for e in evidence}
        near = [t["id"] for t in self.topics if t["id"] not in supported and t["near_miss"].search(norm)]
        if evidence:
            return Result(status="topic", evidence=evidence, near_miss=near)
        if near:
            return Result(status="near_miss", near_miss=near)
        if self.re_vague.match(norm.strip()):
            return Result(status="vague")
        if self.re_problem.search(norm):
            return Result(status="other_issue")
        return Result(status="no_issue")
