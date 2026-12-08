"""Compare classifier candidates on development data before locking one for the fresh test.

    python evaluation/compare_candidates.py      # writes results/candidates.md and candidates.json

Development data: the 1,200 records labeled for v1 (test v1 + pilot v1, codebook v1.0, one stand-in reader each).
Both sets were scored with v1.0 and their errors were read, so they are development data now. The fresh v2 test
set is never touched here.

Partitions: 5 folds, grouped by text template (lowercased text with digits, amounts and punctuation removed), so
repeated template texts never sit on both sides of a split. Every candidate is scored on the same folds.

Candidates
  rules v1.0   the locked v1 taxonomy (from git), current engine
  rules v1.1   the current taxonomy. Written after reading these records' errors: its numbers here are optimistic.
  TF-IDF       local word 1-2-gram TF-IDF + logistic regression per topic (standard library), trained on the other
               4 folds; per-topic threshold chosen by inner grouped CV as the lowest score with precision >= 90%;
               scores between half the threshold and the threshold abstain (sent to audit, counted as misses).
  hybrid       rules v1.1, plus TF-IDF positives above its threshold.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nimbus import ingest  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402

TOPICS = ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"]
SOURCES = ["review", "chat"]
OUT = ROOT / "evaluation" / "results"
FOLDS = 5
V10_COMMIT = "c0d685e"


def template(text: str) -> str:
    t = re.sub(r"\$?\d[\d.,:]*", " ", text.lower())
    return " ".join(re.findall(r"[a-z']+", t))


def fold_of(key: str, k: int = FOLDS, salt: str = "") -> int:
    return int(hashlib.sha256(f"cv|{salt}|{key}".encode()).hexdigest(), 16) % k


def tokens(text: str) -> list:
    w = re.findall(r"[a-z][a-z']+", text.lower())
    return w + [a + "_" + b for a, b in zip(w, w[1:])]


class TfidfLogit:
    def __init__(self, epochs: int = 12, lr: float = 0.5, l2: float = 1e-4):
        self.epochs, self.lr, self.l2 = epochs, lr, l2

    def fit_vocab(self, docs):
        df = Counter()
        for d in docs:
            df.update(set(tokens(d)))
        n = len(docs)
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items() if c >= 2}

    def vec(self, text):
        tf = Counter(t for t in tokens(text) if t in self.idf)
        v = {t: (1 + math.log(c)) * self.idf[t] for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def fit(self, docs, ys):
        self.fit_vocab(docs)
        X = [self.vec(d) for d in docs]
        pos = sum(ys) or 1
        wpos = (len(ys) - pos) / pos
        self.w, self.b = defaultdict(float), 0.0
        order = sorted(range(len(X)), key=lambda i: hashlib.md5(str(i).encode()).hexdigest())
        for ep in range(self.epochs):
            lr = self.lr / (1 + ep)
            for i in order:
                z = self.b + sum(self.w[t] * x for t, x in X[i].items())
                p = 1 / (1 + math.exp(-max(-30, min(30, z))))
                g = (p - ys[i]) * (wpos if ys[i] else 1.0)
                for t, x in X[i].items():
                    self.w[t] -= lr * (g * x + self.l2 * self.w[t])
                self.b -= lr * g
        return self

    def score(self, text):
        z = self.b + sum(self.w.get(t, 0.0) * x for t, x in self.vec(text).items())
        return 1 / (1 + math.exp(-max(-30, min(30, z))))


def pick_threshold(scores, ys, p_min=0.9) -> float:
    best = 0.99
    for t in sorted(set(round(s, 3) for s in scores), reverse=True):
        tp = sum(1 for s, y in zip(scores, ys) if s >= t and y)
        fp = sum(1 for s, y in zip(scores, ys) if s >= t and not y)
        if tp and tp / (tp + fp) >= p_min:
            best = t
    return max(best, 0.05)


def tfidf_oof(items):
    """Out-of-fold scores and thresholds per topic, folds grouped by template."""
    out = {t: {} for t in TOPICS}
    thresholds = {t: [] for t in TOPICS}
    for f in range(FOLDS):
        train = [it for it in items if it["fold"] != f]
        test = [it for it in items if it["fold"] == f]
        for topic in TOPICS:
            ys = [int(topic in it["gold"]) for it in train]
            inner_scores, inner_ys = [], []
            for g in range(3):
                tr = [it for it in train if fold_of(it["tpl"], 3, f"inner{f}") != g]
                te = [it for it in train if fold_of(it["tpl"], 3, f"inner{f}") == g]
                m = TfidfLogit().fit([it["text"] for it in tr], [int(topic in it["gold"]) for it in tr])
                inner_scores += [m.score(it["text"]) for it in te]
                inner_ys += [int(topic in it["gold"]) for it in te]
            thr = pick_threshold(inner_scores, inner_ys)
            thresholds[topic].append(thr)
            m = TfidfLogit().fit([it["text"] for it in train], ys)
            for it in test:
                out[topic][it["id"]] = (m.score(it["text"]), thr)
    return out, thresholds


def tally(items, predict):
    c = {(s, t): Counter() for s in SOURCES for t in TOPICS}
    unresolved = Counter()
    for it in items:
        pred, unres = predict(it)
        for t in TOPICS:
            k = c[(it["source"], t)]
            g, p = t in it["gold"], t in pred
            k["tp"] += g and p
            k["fp"] += p and not g
            k["fn"] += g and not p
        unresolved[it["source"]] += bool(unres)
    return c, unresolved


def main():
    split = json.loads((ROOT / "evaluation/data/splits.json").read_text(encoding="utf-8"))
    v2 = set(json.loads((ROOT / "evaluation/data/splits_v2.json").read_text(encoding="utf-8"))["test_ids"])
    recs = {r["record_id"]: r for r in ingest.load_pack().records}
    items = []
    for f in ("test_labels.csv", "pilot_labels.csv"):
        with open(ROOT / "evaluation/data/labels" / f, newline="", encoding="utf-8") as fh:
            for lab in csv.DictReader(fh):
                rid = lab["record_id"]
                assert rid not in v2
                r = recs[rid]
                tpl = template(r["text"])
                items.append({"id": rid, "source": r["source"], "text": r["text"], "tpl": tpl,
                              "fold": fold_of(tpl), "gold": {t for t in lab["topics"].split(";") if t}})
    v10_tax = Path(tempfile.mkdtemp()) / "taxonomy_v1.0.json"
    v10_tax.write_bytes(subprocess.run(["git", "show", f"{V10_COMMIT}:nimbus/taxonomy.json"], cwd=str(ROOT),
                                       capture_output=True, check=True).stdout)
    r10, r11 = Classifier(v10_tax), Classifier()
    cache10 = {it["id"]: set(r10.classify(it["text"]).topics) for it in items}
    cache11 = {}
    for it in items:
        res = r11.classify(it["text"])
        cache11[it["id"]] = (set(res.topics), bool(res.near_miss))
    oof, thresholds = tfidf_oof(items)

    def tf_pred(it):
        pos, unres = set(), False
        for t in TOPICS:
            s, thr = oof[t][it["id"]]
            if s >= thr:
                pos.add(t)
            elif s >= thr / 2:
                unres = True
        return pos, unres

    cands = {
        f"rules v1.0 ({r10.version})": lambda it: (cache10[it["id"]], False),
        f"rules v1.1 ({r11.version})": lambda it: cache11[it["id"]],
        "TF-IDF + logistic, abstaining": tf_pred,
        "hybrid: rules v1.1 + TF-IDF positives": lambda it: (cache11[it["id"]][0] | tf_pred(it)[0],
                                                             cache11[it["id"]][1] or tf_pred(it)[1]),
    }
    n_src = Counter(it["source"] for it in items)
    res_json, md = {}, ["# Candidate comparison on development data", "",
                        __doc__.split("Candidates")[0].split("\n\n", 1)[1].strip(), "",
                        f"{len(items)} labeled records ({n_src['review']} reviews, {n_src['chat']} chats), "
                        f"{len({it['tpl'] for it in items})} distinct templates, {FOLDS} grouped folds.", ""]
    header = "| Candidate | " + " | ".join(f"{s[:6]} {t}" for s in SOURCES for t in TOPICS) + " | Unresolved |"
    md += ["Precision / recall per cell (positives in brackets in the first row). Bold = misses 90% / 80%.", "",
           header, "|" + "---|" * (len(SOURCES) * len(TOPICS) + 2)]
    for name, fn in cands.items():
        c, unres = tally(items, fn)
        cells, rj = [], {}
        for s in SOURCES:
            for t in TOPICS:
                k = c[(s, t)]
                p = k["tp"] / (k["tp"] + k["fp"]) if k["tp"] + k["fp"] else None
                r = k["tp"] / (k["tp"] + k["fn"]) if k["tp"] + k["fn"] else None
                miss = (p is not None and p < 0.9) or (r is not None and r < 0.8)
                txt = f"{'-' if p is None else f'{p:.0%}'} / {'-' if r is None else f'{r:.0%}'} ({k['tp'] + k['fn']})"
                cells.append(f"**{txt}**" if miss else txt)
                rj[f"{s}/{t}"] = {"tp": k["tp"], "fp": k["fp"], "fn": k["fn"]}
        un = " · ".join(f"{s} {unres[s] / n_src[s]:.0%}" for s in SOURCES)
        md.append(f"| {name} | " + " | ".join(cells) + f" | {un} |")
        res_json[name] = {"cells": rj, "unresolved_share": {s: unres[s] / n_src[s] for s in SOURCES}}
    md += ["", "TF-IDF thresholds chosen per fold (inner CV): " +
           "; ".join(f"{t} {min(v):.2f}–{max(v):.2f}" for t, v in thresholds.items()), "",
           "## Decision", "",
           "Rules v1.1 are kept and locked for the fresh test. From the table: the TF-IDF model (about 960 training "
           "records per fold, 10-34 positives per topic and source) misses a target in 7 of 8 cells, with recall of "
           "30-56% in six of them, and abstains on 5-7% of records that the audit budget would have to absorb. The "
           "hybrid adds no true positives over rules v1.1 on these records and pulls precision below 90% in two "
           "cells. Rules v1.1's own row is optimistic because v1.1 was written after reading these errors; the claim "
           "therefore rests on the fresh v2 test, not on this table. An LLM candidate was not run: it would need a "
           "fixed model and prompt, a measured per-run cost and an offline demo strategy, and it is justified only "
           "if the simpler candidates fail on fresh data.", ""]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "candidates.md").write_text("\n".join(md), encoding="utf-8")
    (OUT / "candidates.json").write_text(json.dumps({"items": len(items), "folds": FOLDS, "thresholds": thresholds,
                                                     "candidates": res_json}, indent=1), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
