"""Choose the classifier that feeds the digest.

'rules' (taxonomy.json, nimbus/classify.py) is the released classifier. Candidates, promoted only after they pass
the product gates: 'tfidf' (nimbus/tfidf.py with the artifact in nimbus/models/, TFIDF_CLASSIFIER_PROPOSAL.md) and
'gigachat' (nimbus/gigachat.py: replays cached answers of the frozen prompt offline, CODEBOOK_V1_2_DECISION_RU.md).
Switching between them is a rollout or a rollback: frozen editions, quotes, corrections and decisions are kept.
"""
from __future__ import annotations

from . import config
from .classify import Classifier


def load(kind: str | None = None):
    kind = kind or config.CLASSIFIER
    if kind == "rules":
        return Classifier()
    if kind == "tfidf":
        from .tfidf import TfidfClassifier
        return TfidfClassifier(config.TFIDF_ARTIFACT)
    if kind == "gigachat":
        from .gigachat import GigaChatClassifier
        return GigaChatClassifier(config.GIGACHAT_FROZEN, config.GIGACHAT_CACHE)
    raise ValueError(f"unknown classifier {kind!r}: use 'rules', 'tfidf' or 'gigachat'")
