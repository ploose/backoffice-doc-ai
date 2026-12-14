"""Baseline for the document type only: TF-IDF features and logistic regression."""

from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline, make_pipeline

from .schema import Document
from .synth import SEED


def make_model() -> Pipeline:
    return make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
        LogisticRegression(max_iter=1000, random_state=SEED),
    )


def cross_validated_types(docs: list[Document], folds: int = 5) -> list[str]:
    """Out-of-fold predictions: every document is predicted by a model that never saw it."""
    texts = [d.text for d in docs]
    labels = [d.gold.doc_type.value for d in docs]
    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=SEED)
    return [str(p) for p in cross_val_predict(make_model(), texts, labels, cv=cv)]
