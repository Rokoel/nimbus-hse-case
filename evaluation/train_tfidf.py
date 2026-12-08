"""TF-IDF candidates: grouped comparison on development data and export of the inference artifact.

TFIDF_CLASSIFIER_PROPOSAL.md, steps 2, 3 and 5.1.

    python3 evaluation/train_tfidf.py compare           # results/tfidf/: comparison, OOF predictions, manifest
    python3 evaluation/train_tfidf.py export [ARM]      # fit ARM on all development data -> nimbus/models/tfidf.json

Training needs the pinned packages in evaluation/requirements-train.txt (scikit-learn, numpy, scipy). The app
does not: it reads the exported JSON with the standard library (nimbus/tfidf.py).

Declared design (fixed before the comparison was run):
* Data: the frozen development base (evaluation/dev_base.py: dev_base_v1.2.json, one list of IDs, template groups
  and folds shared with every other candidate) over evaluation/data/labels/dev_v1.2_labels.csv, all labels under
  codebook v1.2 (ratified in CODEBOOK_V1_2_DECISION_RU.md). "representative" rows (random
  samples: test v1, pilot v1, test v2) give every metric; "enriched" rows (keyword strata) are used for training
  and reported separately as a diagnostic, never as precision estimates.
* Input: the record text only (no IDs, notes, dates, releases, ratings). Empty texts keep the empty status.
* Folds: 5 outer folds by sha256 of the template group (exact and close variants together, across sources), so
  repeated wording never sits on both sides; inside each outer training part, 3 inner folds by the same rule.
  Vocabulary and IDF are fitted on the training part of each fold only.
* Model: one sparse matrix, four binary L2-regularised logistic regressions (liblinear), trained on both sources.
* Arms: earlier stdlib baseline (word 1-2, SGD; evaluation/compare_candidates.py), word 1-2, char_wb 3-5, word +
  char_wb (proposed), word + char_wb with amounts and numbers replaced by tokens. Sublinear TF, smoothed IDF, L2
  norm per vectorizer, lowercase, min_df 2, no stop-word removal (keeps "never", "used to", "less").
* Grid per topic, chosen on inner folds: C in {0.25, 1, 4, 16} x class_weight in {none, balanced}.
* Threshold per topic: on inner held-out representative predictions, the highest-recall threshold whose
  precision is >= 90%; ties go to the higher threshold. One shared threshold per topic unless both sources have
  >= 20 positive template groups in the inner predictions; then one per source. No threshold reaching 90%
  precision -> the topic is never assigned and its cells fail.
* Uncertainty: a score in [band x threshold, threshold) is unresolved: not counted, sent to the audit queue, and
  an FN in every metric. The band factor is chosen at export from the weekly audit budget, on the weekly digest
  samples minus every reserved final-sample ID.
* Export follows the same procedure one level up: grid and thresholds from grouped 5-fold out-of-fold predictions
  over all development data, with the same source-specific rule, so the app applies what was evaluated.
* Arm choice: the proposed arm (word + char) is exported; the number-token variant replaces it only if it is no
  worse in any representative cell (precision and recall) and better in at least one.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import math
import platform
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import scipy
import scipy.sparse as sp
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))
from nimbus import config, ingest  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402
from nimbus.tfidf import prep  # noqa: E402
import compare_candidates as cc  # noqa: E402
import dev_base  # noqa: E402

TOPICS = ["payment_stuck", "home_navigation", "cashback_missing", "cashback_rules"]
SOURCES = ["review", "chat"]
LABELS = ROOT / "evaluation" / "data" / "labels" / "dev_v1.2_labels.csv"
CODEBOOK = ROOT / "evaluation" / "codebook.md"
OUT = ROOT / "evaluation" / "results" / "tfidf"
ARTIFACT = ROOT / "nimbus" / "models" / "tfidf.json"
FIXTURE = ROOT / "tests" / "fixtures" / "tfidf_parity.json"
OUTER, INNER = 5, 3
GRID = [(c, w) for c in (0.25, 1.0, 4.0, 16.0) for w in (None, "balanced")]
P_TARGET, R_TARGET, MIN_SUPPORT = 0.90, 0.80, 20
SOURCE_SPECIFIC_MIN_GROUPS = 20
BAND_FACTORS = (0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3)
NEAR_MISS_CAPACITY = config.AUDIT_BUDGET_PER_WEEK // 6        # near-miss stratum, per source and week
MODEL_VERSION = "1.1.0"      # 1.1.0: source-specific thresholds as evaluated; band chosen without reserved IDs

ARMS = {
    "word": {"vectorizers": [("word", (1, 2))], "numnorm": False},
    "char": {"vectorizers": [("char_wb", (3, 5))], "numnorm": False},
    "word+char": {"vectorizers": [("word", (1, 2)), ("char_wb", (3, 5))], "numnorm": False},
    "word+char+numtok": {"vectorizers": [("word", (1, 2)), ("char_wb", (3, 5))], "numnorm": True},
}
PROPOSED, VARIANT = "word+char", "word+char+numtok"


def h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def fold_of(group: str, k: int, salt: str) -> int:
    return int(h(f"{salt}|{group}"), 16) % k


def sha(path: Path, n: int = 16) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:n]


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (round(max(0.0, c - half), 4), round(min(1.0, c + half), 4))


# ---------------------------------------------------------------- data
def load_items() -> list:
    """The frozen development base: same IDs, groups and folds for every candidate (checks the label hash)."""
    items = dev_base.load()
    assert all(it["outer"] == fold_of(it["group"], OUTER, "outer") for it in items)
    return items


# ---------------------------------------------------------------- sklearn pipeline
def make_vectorizers(arm: str) -> list:
    return [TfidfVectorizer(analyzer=a, ngram_range=rng, lowercase=True, sublinear_tf=True, smooth_idf=True,
                            norm="l2", min_df=2, dtype=np.float64) for a, rng in ARMS[arm]["vectorizers"]]


class Featurizer:
    def __init__(self, arm: str):
        self.arm, self.numnorm = arm, ARMS[arm]["numnorm"]
        self.vecs = make_vectorizers(arm)

    def fit(self, texts):
        docs = [prep(t, self.numnorm) for t in texts]
        for v in self.vecs:
            v.fit(docs)
        return self

    def transform(self, texts):
        docs = [prep(t, self.numnorm) for t in texts]
        return sp.hstack([v.transform(docs) for v in self.vecs]).tocsr()


def fit_lr(X, y, C, cw):
    if y.sum() == 0:
        return None
    return LogisticRegression(solver="liblinear", C=C, class_weight=cw, max_iter=1000, random_state=0).fit(X, y)


def lr_scores(m, X):
    if m is None:
        return np.zeros(X.shape[0])
    return 1.0 / (1.0 + np.exp(-m.decision_function(X)))


def best_threshold(scores, ys):
    """Highest recall with precision >= P_TARGET; ties -> higher threshold. None if no threshold qualifies."""
    order = np.argsort(-scores, kind="stable")
    s, y = scores[order], ys[order]
    pos = y.sum()
    if pos == 0:
        return None, 0.0, None
    best = None
    tp = fp = 0
    i = 0
    while i < len(s):
        j = i
        while j < len(s) and s[j] == s[i]:
            tp += int(y[j])
            fp += int(not y[j])
            j += 1
        p, r = tp / (tp + fp), tp / pos
        if p >= P_TARGET and (best is None or r > best[1]):
            best = (float(s[i]), r, p)
        i = j
    return best if best else (None, 0.0, None)


# ---------------------------------------------------------------- one arm, grouped CV
def run_arm(arm: str, items: list, log=print) -> dict:
    """Out-of-fold scores for every non-empty item and topic, plus the per-fold choices."""
    idx = [i for i, it in enumerate(items) if it["text"].strip()]
    texts = np.array([items[i]["text"] for i in idx], dtype=object)
    Y = {t: np.array([int(t in items[i]["gold"]) for i in idx]) for t in TOPICS}
    outer = np.array([items[i]["outer"] for i in idx])
    groups = [items[i]["group"] for i in idx]
    rep = np.array([items[i]["part"] == "history" for i in idx])
    src = np.array([items[i]["source"] for i in idx])
    oof = {t: np.full(len(idx), np.nan) for t in TOPICS}
    thr_used = {t: np.full(len(idx), np.nan) for t in TOPICS}
    choices = []
    for f in range(OUTER):
        tr, te = np.where(outer != f)[0], np.where(outer == f)[0]
        inner = np.array([fold_of(groups[i], INNER, f"inner{f}") for i in tr])
        inner_scores = {t: {g: np.full(len(tr), np.nan) for g in range(len(GRID))} for t in TOPICS}
        for k in range(INNER):
            itr, ite = tr[inner != k], tr[inner == k]
            fz = Featurizer(arm).fit(texts[itr])
            Xtr, Xte = fz.transform(texts[itr]), fz.transform(texts[ite])
            pos_in_tr = {i: n for n, i in enumerate(tr)}
            loc = np.array([pos_in_tr[i] for i in ite])
            for t in TOPICS:
                for g, (C, cw) in enumerate(GRID):
                    inner_scores[t][g][loc] = lr_scores(fit_lr(Xtr, Y[t][itr], C, cw), Xte)
        fz = Featurizer(arm).fit(texts[tr])
        Xtr, Xte = fz.transform(texts[tr]), fz.transform(texts[te])
        for t in TOPICS:
            rep_tr = rep[tr]
            best = None
            for g in range(len(GRID)):
                s, y = inner_scores[t][g][rep_tr], Y[t][tr][rep_tr]
                thr, r, p = best_threshold(s, y)
                key = (r, p or 0, -GRID[g][0])
                if best is None or key > best[0]:
                    best = (key, g, thr)
            _, g, thr = best
            # source-specific thresholds only with enough positive groups in both sources
            pos_groups = {s_: len({groups[tr[i]] for i in np.where(rep_tr & (src[tr] == s_) &
                                                                      (Y[t][tr] == 1))[0]}) for s_ in SOURCES}
            per_source = None
            if all(n >= SOURCE_SPECIFIC_MIN_GROUPS for n in pos_groups.values()):
                per_source = {}
                for s_ in SOURCES:
                    m_ = rep_tr & (src[tr] == s_)
                    per_source[s_] = best_threshold(inner_scores[t][g][m_], Y[t][tr][m_])[0]
            C, cw = GRID[g]
            m = fit_lr(Xtr, Y[t][tr], C, cw)
            oof[t][te] = lr_scores(m, Xte)
            for i in te:
                tt = per_source[src[i]] if per_source else thr
                thr_used[t][i] = np.inf if tt is None else tt
            choices.append({"fold": f, "topic": t, "C": C, "class_weight": cw or "none",
                            "threshold": None if thr is None else round(thr, 6),
                            "per_source": {k: (None if v is None else round(v, 6)) for k, v in per_source.items()}
                            if per_source else None, "inner_positive_groups": pos_groups})
        log(f"  {arm}: fold {f + 1}/{OUTER} done")
    out = {}
    for n, i in enumerate(idx):
        out[items[i]["id"]] = {t: (float(oof[t][n]), float(thr_used[t][n])) for t in TOPICS}
    return {"scores": out, "choices": choices}


def run_baseline(items: list, log=print) -> dict:
    """The earlier stdlib model (compare_candidates.py) on the same folds and labels."""
    out, choices = {}, []
    for f in range(OUTER):
        train = [it for it in items if it["outer"] != f and it["text"].strip()]
        test = [it for it in items if it["outer"] == f and it["text"].strip()]
        for t in TOPICS:
            sc, ys = [], []
            for g in range(INNER):
                tr = [it for it in train if fold_of(it["group"], INNER, f"inner{f}") != g]
                te = [it for it in train if fold_of(it["group"], INNER, f"inner{f}") == g]
                m = cc.TfidfLogit().fit([it["text"] for it in tr], [int(t in it["gold"]) for it in tr])
                sc += [m.score(it["text"]) for it in te if it["part"] == "history"]
                ys += [int(t in it["gold"]) for it in te if it["part"] == "history"]
            thr = cc.pick_threshold(sc, ys)
            m = cc.TfidfLogit().fit([it["text"] for it in train], [int(t in it["gold"]) for it in train])
            for it in test:
                out.setdefault(it["id"], {})[t] = (m.score(it["text"]), thr)
            choices.append({"fold": f, "topic": t, "threshold": thr})
        log(f"  baseline: fold {f + 1}/{OUTER} done")
    return {"scores": out, "choices": choices, "band": 0.5}


def rules_predictions(items: list) -> dict:
    clf = Classifier()
    out = {}
    for it in items:
        res = clf.classify(it["text"])
        out[it["id"]] = {t: (1.0 if t in res.topics else (0.5 if t in res.near_miss else 0.0), 1.0) for t in TOPICS}
    return {"scores": out, "choices": [], "band": 0.5}


# ---------------------------------------------------------------- metrics
def decide(score: float, thr: float, band: float) -> str:
    if score >= thr:
        return "positive"
    if score >= band * thr:
        return "unresolved"
    return "negative"


def tally(items: list, pred: dict, band: float, part: str) -> dict:
    cells = {}
    for s in SOURCES:
        for t in TOPICS:
            sel = [it for it in items if it["source"] == s and it["part"] == part]
            tp = fp = fn = unres_fn = unres = 0
            pos_groups = set()
            for it in sel:
                g = t in it["gold"]
                if g:
                    pos_groups.add(it["group"])
                sc = pred.get(it["id"], {}).get(t)
                d = decide(*sc, band) if sc else "negative"
                tp += g and d == "positive"
                fp += (not g) and d == "positive"
                fn += g and d != "positive"
                unres_fn += g and d == "unresolved"
                unres += d == "unresolved"
            n_pos = tp + fn
            p = tp / (tp + fp) if tp + fp else None
            r = tp / n_pos if n_pos else None
            if p is None or r is None:
                v = "insufficient evidence"
            elif p < P_TARGET or r < R_TARGET:
                v = "fail"
            else:
                v = "pass" if n_pos >= MIN_SUPPORT else "insufficient evidence"
            cells[f"{s}/{t}"] = {"records": len(sel), "positives": n_pos, "positive_groups": len(pos_groups),
                                 "tp": tp, "fp": fp, "fn": fn, "fn_unresolved": unres_fn, "unresolved": unres,
                                 "precision": p, "recall": r, "precision_ci": wilson(tp, tp + fp),
                                 "recall_ci": wilson(tp, n_pos), "verdict": v}
    return cells


def pct(v):
    return "-" if v is None else f"{v * 100:.0f}%"


def grid_md(cells: dict) -> list:
    out = ["| Topic | Reviews P / R (positives) | Verdict | Chats P / R (positives) | Verdict |", "|---|---|---|---|---|"]
    for t in TOPICS:
        row = [t]
        for s in SOURCES:
            c = cells[f"{s}/{t}"]
            v = c["verdict"]
            row += [f"{pct(c['precision'])} / {pct(c['recall'])} ({c['positives']})",
                    v if v == "pass" else f"**{v}**"]
        out.append("| " + " | ".join(row) + " |")
    return out


# ---------------------------------------------------------------- compare
def compare() -> None:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    items = load_items()
    rep = [it for it in items if it["part"] == "history"]
    print(f"{len(items)} labeled ({len(rep)} representative, {len(items) - len(rep)} enriched); "
          f"{len({it['group'] for it in items})} template groups")
    arms = {"rules v1.1": rules_predictions(items), "TF-IDF baseline (earlier, stdlib)": run_baseline(items)}
    for arm in ARMS:
        arms[f"TF-IDF {arm}"] = run_arm(arm, items)
        arms[f"TF-IDF {arm}"]["band"] = 0.5
    results = {}
    for name, a in arms.items():
        results[name] = {"representative": tally(items, a["scores"], a["band"], "history"),
                         "enriched": tally(items, a["scores"], a["band"], "enriched"),
                         "choices": a["choices"]}
    # folds: distinct positive template groups per topic, source and fold (representative and all)
    folds = []
    for f in range(OUTER):
        row = {"fold": f, "records": sum(it["outer"] == f for it in items)}
        for s in SOURCES:
            for t in TOPICS:
                g_all = {it["group"] for it in items if it["outer"] == f and it["source"] == s and t in it["gold"]}
                g_rep = {it["group"] for it in rep if it["outer"] == f and it["source"] == s and t in it["gold"]}
                row[f"{s}/{t}"] = [len(g_rep), len(g_all)]
        folds.append(row)
    # OOF predictions
    with open(OUT / "oof_predictions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["record_id", "source", "part", "outer_fold", "template_group", "candidate", "topic", "gold",
                    "score", "threshold", "decision"])
        for name, a in arms.items():
            for it in items:
                for t in TOPICS:
                    sc = a["scores"].get(it["id"], {}).get(t)
                    d = decide(*sc, a["band"]) if sc else "negative (empty text)"
                    w.writerow([it["id"], it["source"], it["part"], it["outer"], it["group"], name, t,
                                int(t in it["gold"]), "" if not sc else round(sc[0], 6),
                                "" if not sc else (round(sc[1], 6) if math.isfinite(sc[1]) else "none"), d])
    # paired errors: proposed vs rules v1.1
    prop, rules = arms[f"TF-IDF {PROPOSED}"], arms["rules v1.1"]
    paired = []
    for it in rep:
        for t in TOPICS:
            g = t in it["gold"]
            dr = decide(*rules["scores"][it["id"]][t], 0.5) == "positive"
            sc = prop["scores"].get(it["id"], {}).get(t)
            dm = (decide(*sc, 0.5) == "positive") if sc else False
            if (dr == g) != (dm == g):
                paired.append({"record_id": it["id"], "source": it["source"], "topic": t, "gold": int(g),
                               "rules_v1.1": "right" if dr == g else "wrong",
                               f"tfidf_{PROPOSED}": "right" if dm == g else "wrong",
                               "score": "" if not sc else round(sc[0], 4), "text": it["text"]})
    with open(OUT / "paired_errors.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(paired[0]) if paired else ["record_id"])
        w.writeheader()
        w.writerows(paired)
    manifest = {
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "labels": {"file": LABELS.name, "sha256_16": sha(LABELS)}, "codebook": {"file": CODEBOOK.name,
                                                                                 "sha256_16": sha(CODEBOOK)},
        "development_base": {"file": dev_base.BASE.name, "sha256_16": sha(dev_base.BASE)},
        "decision_parameters": {
            "rules v1.1": "a rule match assigns the topic; partial evidence (near miss) is unresolved, an FN",
            "TF-IDF": "per outer fold: grid point and threshold(s) chosen on inner folds (see results.*.choices); "
                      "unresolved band 0.5 x threshold, an FN"},
        "folds": {"outer": OUTER, "inner": INNER, "rule": "sha256('outer|' + template_group) % 5",
                  "assignment_sha256_16": h(json.dumps(sorted((it["id"], it["outer"]) for it in items)))[:16]},
        "dependencies": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                         "numpy": np.__version__, "scipy": scipy.__version__},
        "arms": ARMS, "grid": [[c, w or "none"] for c, w in GRID], "precision_target": P_TARGET,
        "source_specific_threshold_min_groups": SOURCE_SPECIFIC_MIN_GROUPS, "band_factor_in_comparison": 0.5,
        "items": {"total": len(items), "representative": len(rep), "enriched": len(items) - len(rep),
                  "empty_texts": sum(not it["text"].strip() for it in items),
                  "template_groups": len({it["group"] for it in items})},
        "positive_groups_per_fold": folds,
        "results": {k: {kk: vv for kk, vv in v.items()} for k, v in results.items()},
        "seconds": round(time.time() - t0, 1),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1, default=str), encoding="utf-8")
    write_report(results, folds, paired, items, manifest)
    print(f"done in {time.time() - t0:.0f} s")


def write_report(results, folds, paired, items, manifest) -> None:
    rep_n = Counter(it["source"] for it in items if it["part"] == "history")
    md = ["# TF-IDF candidates on development data", "",
          f"Generated {manifest['created']} by `evaluation/train_tfidf.py compare` (Python "
          f"{manifest['dependencies']['python']}, scikit-learn {manifest['dependencies']['scikit-learn']}). "
          f"Labels `{manifest['labels']['file']}` ({manifest['labels']['sha256_16']}), codebook v1.2 "
          f"({manifest['codebook']['sha256_16']}). Design: see the module docstring; everything below is "
          "out-of-fold.", "",
          f"**Representative development records:** {rep_n['review']} reviews and {rep_n['chat']} chats (test v1, "
          f"pilot v1, test v2; labels reconciled to codebook v1.2). These were read while writing rules v1.1, so "
          "the rules' row is optimistic; the TF-IDF rows are honest out-of-fold estimates on the same records.", ""]
    for name, r in results.items():
        cells = r["representative"]
        n = Counter(c["verdict"] for c in cells.values())
        un = {s: sum(cells[f"{s}/{t}"]["unresolved"] for t in TOPICS) for s in SOURCES}
        md += [f"## {name}", "", f"{n['pass']} of 8 cells pass, {n['fail']} fail, {n['insufficient evidence']} "
               f"insufficient evidence. Unresolved (topic, record) pairs: reviews {un['review']}, chats "
               f"{un['chat']}.", ""] + grid_md(cells) + [""]
    md += ["## Detail: counts and intervals", "",
           "| Candidate | Cell | Positives (groups) | TP | FP | FN (of them unresolved) | Precision (95% CI) | "
           "Recall (95% CI) |", "|---|---|---|---|---|---|---|---|"]
    for name, r in results.items():
        for k, c in r["representative"].items():
            md.append(f"| {name} | {k} | {c['positives']} ({c['positive_groups']}) | {c['tp']} | {c['fp']} | "
                      f"{c['fn']} ({c['fn_unresolved']}) | {pct(c['precision'])} ({pct(c['precision_ci'][0])}–"
                      f"{pct(c['precision_ci'][1])}) | {pct(c['recall'])} ({pct(c['recall_ci'][0])}–"
                      f"{pct(c['recall_ci'][1])}) |")
    md += ["", "## Enriched diagnostic set (not representative)", "",
           "Keyword-selected records, used for training. Recall here is on deliberately enriched positives and FP on "
           "deliberately chosen counterexamples; neither estimates production precision or recall.", "",
           "| Candidate | " + " | ".join(f"{s[:6]} {t}" for s in SOURCES for t in TOPICS) + " |",
           "|---|" + "---|" * 8]
    for name, r in results.items():
        md.append(f"| {name} | " + " | ".join(
            f"R {pct(c['recall'])} ({c['positives']}), FP {c['fp']}" for c in
            (r["enriched"][f"{s}/{t}"] for s in SOURCES for t in TOPICS)) + " |")
    md += ["", "## Positive template groups per outer fold (representative / all)", "",
           "| Fold | Records | " + " | ".join(f"{s[:6]} {t}" for s in SOURCES for t in TOPICS) + " |",
           "|---|---|" + "---|" * 8]
    for row in folds:
        md.append(f"| {row['fold']} | {row['records']} | " + " | ".join(
            f"{row[f'{s}/{t}'][0]} / {row[f'{s}/{t}'][1]}" for s in SOURCES for t in TOPICS) + " |")
    by = Counter((p["source"], p["topic"], p["rules_v1.1"]) for p in paired)
    md += ["", f"## Paired errors: TF-IDF {PROPOSED} vs rules v1.1 (representative)", "",
           "| Cell | Only the rules right | Only TF-IDF right |", "|---|---|---|"]
    for s in SOURCES:
        for t in TOPICS:
            md.append(f"| {s}/{t} | {by[(s, t, 'right')]} | {by[(s, t, 'wrong')]} |")
    md += ["", "Every record is listed with its text in `paired_errors.csv`.", ""]
    (OUT / "comparison.md").write_text("\n".join(md), encoding="utf-8")


# ---------------------------------------------------------------- export
def thr_for(thresholds: dict, t: str, source: str) -> float:
    v = thresholds[t]
    return v[source] if isinstance(v, dict) else v


def weekly_band(featurizer, models, thresholds) -> tuple:
    """Smallest band factor whose unresolved records fit the near-miss stratum in every week and source.

    Scored on the weekly digest samples minus every reserved final-sample ID (dev_base.weekly_samples). The reserve
    sits in the pilot weeks, where it is about a third of the sample, so each week's count is scaled up to the
    week's full sample size (a count of IDs; no reserved text is scored)."""
    pack = ingest.load_pack()
    sample = [(r["week"], r["source"], r["text"]) for r in dev_base.weekly_samples(pack)]
    full, used = dev_base.weekly_sample_sizes(pack), Counter((w, s) for w, s, _ in sample)
    X = featurizer.transform([x[2] for x in sample])
    S = {t: lr_scores(models[t], X) for t in TOPICS}
    table = {}
    for f in BAND_FACTORS:
        counts = Counter()
        for n, (week, s, _) in enumerate(sample):
            if any(thr_for(thresholds, t, s) > S[t][n] >= f * thr_for(thresholds, t, s) for t in TOPICS):
                counts[(week, s)] += 1
        table[f] = round(max(k * full[ws] / used[ws] for ws, k in counts.items()), 1) if counts else 0
    fits = [f for f in BAND_FACTORS if table[f] <= NEAR_MISS_CAPACITY]
    return (min(fits) if fits else None), table, len(sample)


def development_quality(arm: str) -> dict | None:
    """The exported arm's out-of-fold cells from the last comparison, shown in the app as its own quality."""
    path = OUT / "manifest.json"
    if not path.exists():
        return None
    m = json.loads(path.read_text(encoding="utf-8"))
    r = m["results"].get(f"TF-IDF {arm}")
    if not r or m["development_base"]["sha256_16"] != sha(dev_base.BASE):
        return None
    rows = []
    for key, c in r["representative"].items():
        s, t = key.split("/")
        rows.append({"source": s, "topic": t, "scope": "topic", **{k: c[k] for k in (
            "positives", "tp", "fp", "fn", "precision", "recall", "verdict")}})
    return {"kind": "development (out-of-fold)", "title": "grouped 5-fold cross-validation on the development base",
            "records": m["items"]["representative"], "comparison_created": m["created"], "rows": rows}


def export(arm: str = PROPOSED) -> None:
    items = load_items()
    use = [it for it in items if it["text"].strip()]
    texts = np.array([it["text"] for it in use], dtype=object)
    src = np.array([it["source"] for it in use])
    # Same procedure as the comparison, one level up: grid point and threshold(s) from grouped out-of-fold
    # predictions over all development data; one threshold per source when both sources have enough positive
    # template groups among the representative records (SOURCE_SPECIFIC_MIN_GROUPS), otherwise one shared.
    choice = {}
    rep = np.array([it["part"] == "history" for it in use])
    folds = []
    for f in range(OUTER):
        tr = np.array([it["outer"] != f for it in use])
        fz = Featurizer(arm).fit(texts[tr])
        folds.append((tr, fz.transform(texts[tr]), fz.transform(texts[~tr])))
    for t in TOPICS:
        y = np.array([int(t in it["gold"]) for it in use])
        best = None
        for C, cw in GRID:
            sc = np.full(len(use), np.nan)
            for tr, Xtr, Xte in folds:
                sc[~tr] = lr_scores(fit_lr(Xtr, y[tr], C, cw), Xte)
            thr, r, p = best_threshold(sc[rep], y[rep])
            key = (r, p or 0, -C)
            if best is None or key > best[0]:
                best = (key, C, cw, thr, sc)
        _, C, cw, thr, sc = best
        pos_groups = {s_: len({it["group"] for it in use if it["part"] == "history" and it["source"] == s_
                               and t in it["gold"]}) for s_ in SOURCES}
        threshold = thr
        if all(n >= SOURCE_SPECIFIC_MIN_GROUPS for n in pos_groups.values()):
            threshold = {s_: best_threshold(sc[rep & (src == s_)], y[rep & (src == s_)])[0] for s_ in SOURCES}
        choice[t] = {"C": C, "class_weight": cw, "threshold": threshold, "positive_groups": pos_groups}
        print(f"  {t}: C={C} class_weight={cw or 'none'} threshold={threshold} positive groups={pos_groups}")
    fz = Featurizer(arm).fit(texts)
    X = fz.transform(texts)
    models = {t: fit_lr(X, np.array([int(t in it["gold"]) for it in use]), choice[t]["C"], choice[t]["class_weight"])
              for t in TOPICS}

    def never(v):                      # no threshold reached 90% precision: the topic is never assigned
        return 1.01 if v is None else v
    thresholds = {t: ({k: never(v) for k, v in choice[t]["threshold"].items()}
                      if isinstance(choice[t]["threshold"], dict) else never(choice[t]["threshold"])) for t in TOPICS}
    band, band_table, n_band = weekly_band(fz, models, thresholds)
    band = band if band is not None else 0.95

    def scaled(v):
        return {k: x * band for k, x in v.items()} if isinstance(v, dict) else v * band
    art = {
        "version": MODEL_VERSION,
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "status": "candidate, not promoted: fails 2 of 8 development cells; see evaluation/results/tfidf/decision.md",
        "topics": TOPICS,
        "arm": arm,
        "features": {"numnorm": ARMS[arm]["numnorm"], "vectorizers": [
            {"analyzer": "word" if v.analyzer == "word" else "char_wb", "ngram_range": list(v.ngram_range),
             "sublinear_tf": True, "min_df": 2,
             "vocabulary": [term for term, _ in sorted(v.vocabulary_.items(), key=lambda kv: kv[1])],
             "idf": [float(x) for x in v.idf_]} for v in fz.vecs]},
        "model": {t: {"coef": [float(x) for x in models[t].coef_[0]], "intercept": float(models[t].intercept_[0]),
                      "threshold": thresholds[t], "band_low": scaled(thresholds[t]),
                      "C": choice[t]["C"], "class_weight": choice[t]["class_weight"] or "none",
                      "positive_groups": choice[t]["positive_groups"]} for t in TOPICS},
        "selection": {"threshold_rule": f"highest recall with precision >= {P_TARGET} on grouped out-of-fold "
                                        "representative predictions; ties to the higher threshold; one threshold per "
                                        f"source when both sources have >= {SOURCE_SPECIFIC_MIN_GROUPS} positive "
                                        "template groups, as in the comparison",
                      "band_factor": band, "band_rule": f"smallest factor in {list(BAND_FACTORS)} whose weekly "
                      f"unresolved records fit the near-miss audit stratum ({NEAR_MISS_CAPACITY} per source)",
                      "band_sample": f"weekly digest samples of all weeks, non-empty, minus every reserved final-sample "
                                     f"ID: {n_band} records; each week's count scaled to its full sample size",
                      "max_weekly_unresolved_by_factor": {str(k): v for k, v in band_table.items()},
                      "score": "decision score (logistic output), not a calibrated probability"},
        "training": {"labels": LABELS.name, "labels_sha256_16": sha(LABELS), "codebook_sha256_16": sha(CODEBOOK),
                     "development_base_sha256_16": sha(dev_base.BASE),
                     "records": len(use), "representative": int(rep.sum()), "dependencies": {
                         "python": platform.python_version(), "scikit-learn": sklearn.__version__,
                         "numpy": np.__version__, "scipy": scipy.__version__}},
        "quality": development_quality(arm),
    }
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    ARTIFACT.write_text(json.dumps(art, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {ARTIFACT} ({ARTIFACT.stat().st_size / 1e6:.1f} MB); band factor {band}; "
          f"max weekly unresolved by factor {band_table} on {n_band} records")
    write_fixture(fz, models, thresholds, band, use)


PARITY_INPUTS = ["", "   ", "Payment stuck in processing!!", "PAYMENT STUCK", "paymnet stuck as pendng for 3 days",
                 "Кэшбэк не пришёл, payment hangs", "café — naïve façade", "😡😡😡 cashback never came 💸",
                 "Cashback $12.50 less than promised, it was 5% now 1%.", "Where is the transfer button now?",
                 "a", "ok", "never had a problem with payments", "Hi team,\n\nmy\tpayment   is stuck.\r\nThanks",
                 "x" * 300, "The new home screen is a maze. Cashback for groceries never arrived."]


def write_fixture(fz, models, thresholds, band, use) -> None:
    inputs = PARITY_INPUTS + [it["text"] for it in sorted(use, key=lambda it: h(it["id"]))[:60]]
    X = fz.transform(inputs)
    cases = []
    for n, text in enumerate(inputs):
        row = X.getrow(n)
        cases.append({"text": text,
                      "features": {str(int(j)): float(v) for j, v in zip(row.indices, row.data)},
                      "decision": {t: float(models[t].decision_function(row)[0]) for t in TOPICS}})
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_text(json.dumps({"artifact_sha256": hashlib.sha256(ARTIFACT.read_bytes()).hexdigest(),
                                   "cases": cases}, indent=0, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {FIXTURE} ({len(cases)} cases)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "compare":
        compare()
    elif cmd == "export":
        export(sys.argv[2] if len(sys.argv) > 2 else PROPOSED)
    else:
        sys.exit(__doc__)
