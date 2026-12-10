"""Traditional TF-IDF + Logistic Regression / LinearSVC multi-label clause classifier baselines."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.preprocessing import MultiLabelBinarizer
from sklearn.svm import LinearSVC

from src.common.constants import CLAUSE_LABELS


def extract_clause_samples(
    docs: list[dict[str, Any]],
    annotations: list[dict[str, Any]],
) -> tuple[list[str], list[list[str]], list[dict[str, Any]]]:
    """Flatten document clauses and gold multi-labels for training/evaluation."""
    ann_map = {a["document_id"]: a for a in annotations}
    texts: list[str] = []
    labels: list[list[str]] = []
    meta: list[dict[str, Any]] = []

    for doc in docs:
        ann = ann_map.get(doc["document_id"])
        if not ann:
            continue
        clean_text = doc["clean_text"]
        clause_map = {c["clause_id"]: c for c in doc.get("clauses", [])}
        gold_clauses = ann.get("clause_labels", {})

        for cid, gold_lbls in gold_clauses.items():
            c = clause_map.get(cid)
            if not c:
                continue
            parent = clause_map.get(c.get("parent_clause_id") or "")
            heading = c.get("heading") or (parent.get("heading") if parent else "") or ""
            c_text = clean_text[c["start_char"] : c["end_char"]]
            texts.append(f"{heading} {c_text}".strip())
            labels.append(list(gold_lbls))
            meta.append(
                {
                    "document_id": doc["document_id"],
                    "clause_id": cid,
                    "clause_number": c["clause_number"],
                    "heading": heading or None,
                    "text": c_text,
                    "page_number": c.get("page_number"),
                    "start_char": c["start_char"],
                    "end_char": c["end_char"],
                }
            )
    return texts, labels, meta


class TfidfClauseClassifierBaseline:
    """Multi-label TF-IDF + LogisticRegression or LinearSVC baseline."""

    def __init__(
        self,
        backend: str = "logreg",
        threshold: float = 0.35,
        random_state: int = 42,
    ) -> None:
        if backend not in ("logreg", "svm"):
            raise ValueError("backend must be 'logreg' or 'svm'")
        self.backend = backend
        self.threshold = threshold
        self.random_state = random_state
        self.model_name = f"tfidf_{backend}_baseline"
        self.model_version = "1.0.0"

        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=1,
            sublinear_tf=True,
            stop_words="english",
        )
        self.mlb = MultiLabelBinarizer(classes=CLAUSE_LABELS)
        base = (
            LogisticRegression(max_iter=1000, class_weight="balanced", random_state=random_state)
            if backend == "logreg"
            else LinearSVC(C=1.0, class_weight="balanced", random_state=random_state)
        )
        self.clf = OneVsRestClassifier(base)
        self.active_label_indices: list[int] = []
        self.is_fitted = False

    def fit(self, docs: list[dict[str, Any]], annotations: list[dict[str, Any]]) -> "TfidfClauseClassifierBaseline":
        texts, gold_labels, _ = extract_clause_samples(docs, annotations)
        X = self.vectorizer.fit_transform(texts)
        Y_full = self.mlb.fit_transform(gold_labels)

        # Track labels that have at least 1 positive sample to prevent constant-class errors
        self.active_label_indices = [i for i in range(Y_full.shape[1]) if Y_full[:, i].sum() > 0]
        Y_active = Y_full[:, self.active_label_indices]
        self.clf.fit(X, Y_active)
        self.is_fitted = True
        return self

    def _scores_for_texts(self, texts: list[str]) -> list[dict[str, float]]:
        if not self.is_fitted or not texts:
            return [{} for _ in texts]
        X = self.vectorizer.transform(texts)
        if self.backend == "logreg":
            probs = self.clf.predict_proba(X)
        else:
            raw = self.clf.decision_function(X)
            if raw.ndim == 1:
                raw = raw[:, None]
            probs = 1.0 / (1.0 + np.exp(-raw))

        results: list[dict[str, float]] = []
        for row in probs:
            score_dict: dict[str, float] = {}
            for col_idx, global_idx in enumerate(self.active_label_indices):
                lbl = self.mlb.classes_[global_idx]
                score_dict[str(lbl)] = round(float(row[col_idx]), 4)
            results.append(score_dict)
        return results

    def classify_document(self, doc: dict[str, Any]) -> list[dict[str, Any]]:
        """Classify all leaf clauses in a Team 1 document record."""
        clean_text = doc["clean_text"]
        clause_map = {c["clause_id"]: c for c in doc.get("clauses", [])}
        leaf_clauses = [
            c
            for c in doc.get("clauses", [])
            if not (
                c.get("parent_clause_id") is None
                and any(other.get("parent_clause_id") == c["clause_id"] for other in doc.get("clauses", []))
            )
        ]

        inputs: list[str] = []
        headings: list[str | None] = []
        raw_texts: list[str] = []
        for c in leaf_clauses:
            parent = clause_map.get(c.get("parent_clause_id") or "")
            heading = c.get("heading") or (parent.get("heading") if parent else None)
            c_text = clean_text[c["start_char"] : c["end_char"]]
            headings.append(heading)
            raw_texts.append(c_text)
            inputs.append(f"{heading or ''} {c_text}".strip())

        all_scores = self._scores_for_texts(inputs)
        output: list[dict[str, Any]] = []
        for c, heading, c_text, score_dict in zip(leaf_clauses, headings, raw_texts, all_scores):
            chosen = [lbl for lbl, sc in score_dict.items() if sc >= self.threshold]
            if not chosen and score_dict:
                top_lbl = max(score_dict, key=score_dict.get)  # type: ignore[arg-type]
                if score_dict[top_lbl] >= 0.20:
                    chosen = [top_lbl]
            output.append(
                {
                    "clause_id": c["clause_id"],
                    "clause_number": c["clause_number"],
                    "heading": heading,
                    "text": c_text,
                    "labels": sorted(chosen),
                    "label_scores": {k: v for k, v in sorted(score_dict.items(), key=lambda kv: -kv[1])[:6]},
                    "page_number": c.get("page_number"),
                    "start_char": c["start_char"],
                    "end_char": c["end_char"],
                }
            )
        return output
