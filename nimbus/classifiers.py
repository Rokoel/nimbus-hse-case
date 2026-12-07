"""Choose the classifier that feeds the digest.

'rules' (taxonomy.json, nimbus/classify.py) is the released classifier. 'tfidf' (nimbus/tfidf.py with the artifact
in nimbus/models/) is the candidate from TFIDF_CLASSIFIER_PROPOSAL.md; it is promoted only after it passes the
product gates. Switching back is a rollback: frozen editions, corrections and decisions are kept either way.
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
    raise ValueError(f"unknown classifier {kind!r}: use 'rules' or 'tfidf'")
