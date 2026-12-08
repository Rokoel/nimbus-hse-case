"""Local TF-IDF classifier: offline inference with the standard library only.

The model is trained by `evaluation/train_tfidf.py` (scikit-learn) and exported as a versioned JSON artifact in
`nimbus/models/`: vocabularies, inverse document frequencies, per-topic coefficients and intercepts, thresholds
and the uncertainty band. This module reproduces scikit-learn's TfidfVectorizer (word 1-2 grams and/or
within-word character n-grams, sublinear term frequency, smoothed IDF, L2 normalisation per vectorizer) and
LogisticRegression.decision_function exactly; `tests/test_tfidf.py` checks feature values, scores and decisions
against the training pipeline.

Contract: the same topic IDs and residual statuses as the rules (`classify.Classifier`). A topic is assigned when
its score is at or above its threshold. A topic's threshold is one number, or one per source when the training
procedure chose source-specific thresholds (then `classify` needs the record's source, as the digest passes it). A score in [band_low, threshold) is *unresolved*: no topic, but the
record carries partial evidence for that topic and goes to the audit queue. A record without any topic gets the
rules' residual status (empty, vague, other_issue, no_issue). The score is a decision score, not a calibrated
probability.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from .classify import Classifier as RulesClassifier, Evidence, Result

MODELS = Path(__file__).resolve().parent / "models"
DEFAULT_ARTIFACT = MODELS / "tfidf.json"
WORD_TOKEN = re.compile(r"(?u)\b\w\w+\b")          # scikit-learn's default token_pattern
WHITE_SPACES = re.compile(r"\s\s+")
MONEY = re.compile(r"[$€£₽]\s?\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s?(?:\$|usd|dollars?|rub|roubles?)\b", re.I)
NUMBER = re.compile(r"\d[\d,.:/]*")


@dataclass
class ModelEvidence(Evidence):
    """A topic assigned by the model: no matched rule or span, but a score, its threshold and the features."""
    score: float = 0.0
    threshold: float = 0.0
    model: str = ""
    features: list = None


def rules_residual(rules: RulesClassifier, text: str) -> str:
    """The rules' residual status for a record without a topic (empty, vague, other_issue, no_issue)."""
    if not (text or "").strip():
        return "empty"
    norm = rules.normalise(text)[0]
    if rules.re_vague.match(norm.strip()):
        return "vague"
    if rules.re_problem.search(norm):
        return "other_issue"
    return "no_issue"


def prep(text: str, numnorm: bool) -> str:
    """Model input. Shared with the training script so that both see the same string."""
    text = text or ""
    if numnorm:
        text = MONEY.sub(" xmoneyx ", text)
        text = NUMBER.sub(" xnumx ", text)
    return text


def word_ngrams(doc: str, lo: int, hi: int) -> list:
    tokens = WORD_TOKEN.findall(doc.lower())
    out = list(tokens) if lo == 1 else []
    for n in range(max(lo, 2), hi + 1):
        out += [" ".join(tokens[i:i + n]) for i in range(len(tokens) - n + 1)]
    return out


def char_wb_ngrams(doc: str, lo: int, hi: int) -> list:
    doc = WHITE_SPACES.sub(" ", doc.lower())
    out = []
    for w in doc.split():
        w = " " + w + " "
        w_len = len(w)
        for n in range(lo, hi + 1):
            offset = 0
            out.append(w[offset:offset + n])
            while offset + n < w_len:
                offset += 1
                out.append(w[offset:offset + n])
            if offset == 0:      # a word shorter than n is counted once
                break
    return out


class _Vectorizer:
    def __init__(self, spec: dict):
        self.kind = spec["analyzer"]
        self.lo, self.hi = spec["ngram_range"]
        self.sublinear = spec.get("sublinear_tf", True)
        self.index = {t: i for i, t in enumerate(spec["vocabulary"])}
        self.idf = spec["idf"]

    def transform(self, doc: str) -> dict:
        grams = word_ngrams(doc, self.lo, self.hi) if self.kind == "word" else char_wb_ngrams(doc, self.lo, self.hi)
        counts: dict = {}
        for g in grams:
            j = self.index.get(g)
            if j is not None:
                counts[j] = counts.get(j, 0) + 1
        vec = {}
        for j, c in counts.items():
            tf = 1.0 + math.log(c) if self.sublinear else float(c)
            vec[j] = tf * self.idf[j]
        norm = math.sqrt(sum(v * v for v in vec.values()))
        if norm > 0:
            vec = {j: v / norm for j, v in vec.items()}
        return vec


class TfidfClassifier:
    kind = "tfidf"

    def __init__(self, artifact: Path = DEFAULT_ARTIFACT, rules: RulesClassifier | None = None):
        raw = Path(artifact).read_bytes()
        art = json.loads(raw)
        self.artifact = art
        self.artifact_sha256 = hashlib.sha256(raw).hexdigest()
        self.model_version = art["version"]
        self.version = f"tfidf-{art['version']}"
        self.rules = rules or RulesClassifier()
        self.taxonomy = self.rules.taxonomy        # topic labels, owners, colours: shared with the rules
        self.topics = self.rules.topics
        self.topic_ids = list(art["topics"])
        assert self.topic_ids == self.rules.topic_ids, "artifact topics differ from the taxonomy"
        self.numnorm = art["features"]["numnorm"]
        self.vectorizers = [_Vectorizer(v) for v in art["features"]["vectorizers"]]
        self.offsets, off = [], 0
        for v in self.vectorizers:
            self.offsets.append(off)
            off += len(v.idf)
        self.n_features = off
        self.names = [t for v in art["features"]["vectorizers"] for t in v["vocabulary"]]
        self.kinds = [v["analyzer"] for v in art["features"]["vectorizers"] for _ in v["vocabulary"]]
        self.coef = {t: art["model"][t]["coef"] for t in self.topic_ids}
        self.intercept = {t: art["model"][t]["intercept"] for t in self.topic_ids}
        self.threshold = {t: art["model"][t]["threshold"] for t in self.topic_ids}
        self.band_low = {t: art["model"][t]["band_low"] for t in self.topic_ids}
        self.uses_source = any(isinstance(v, dict) for v in self.threshold.values())
        self.quality = art.get("quality")

    def thresholds_for(self, source: str | None) -> tuple:
        """(threshold, band_low) per topic for a record of this source."""
        def pick(v, t):
            if not isinstance(v, dict):
                return v
            if source not in v:
                raise ValueError(f"{self.version} has source-specific thresholds for {t}: pass source=review|chat")
            return v[source]
        return ({t: pick(self.threshold[t], t) for t in self.topic_ids},
                {t: pick(self.band_low[t], t) for t in self.topic_ids})

    def features(self, text: str) -> dict:
        doc = prep(text, self.numnorm)
        x = {}
        for v, off in zip(self.vectorizers, self.offsets):
            for j, val in v.transform(doc).items():
                x[off + j] = val
        return x

    def decision(self, x: dict, topic: str) -> float:
        w = self.coef[topic]
        return self.intercept[topic] + sum(val * w[j] for j, val in x.items())

    @staticmethod
    def squash(z: float) -> float:
        return 1.0 / (1.0 + math.exp(-z)) if z >= 0 else math.exp(z) / (1.0 + math.exp(z))

    def scores(self, text: str) -> dict:
        x = self.features(text)
        return {t: self.squash(self.decision(x, t)) for t in self.topic_ids}

    def top_features(self, x: dict, topic: str, k: int = 6) -> list:
        w = self.coef[topic]
        contrib = sorted(((val * w[j], j) for j, val in x.items() if val * w[j] > 0), reverse=True)[:k]
        return [{"feature": self.names[j], "kind": self.kinds[j], "weight": round(c, 4)} for c, j in contrib]

    def classify(self, text: str, source: str | None = None) -> Result:
        if not (text or "").strip():
            return Result(status="empty")
        thr, low = self.thresholds_for(source)
        x = self.features(text)
        evidence, near = [], []
        for t in self.topic_ids:
            s = self.squash(self.decision(x, t))
            if s >= thr[t]:
                evidence.append(ModelEvidence(t, f"model:{self.model_version}", None, None, "", score=s,
                                         threshold=thr[t], model=self.version,
                                         features=self.top_features(x, t)))
            elif s >= low[t]:
                near.append(t)
        if evidence:
            return Result(status="topic", evidence=evidence, near_miss=near)
        if near:
            return Result(status="near_miss", near_miss=near)
        return Result(status=rules_residual(self.rules, text))
