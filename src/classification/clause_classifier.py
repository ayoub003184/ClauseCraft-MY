"""Proposed Multi-Label Tenancy Clause Classifier (Member 1).

Combines:
- Word + character n-gram TF-IDF features with One-vs-Rest regularized Logistic Regression
- Domain-specific lexical disambiguation cues that explicitly separate commonly confused
  Malaysian tenancy labels (especially ``REPAIRS`` vs ``MAINTENANCE``, ``INSPECTION`` vs
  ``ENTRY_RIGHTS``, ``HANDOVER`` vs ``INVENTORY``, and ``LIABILITY`` vs ``INDEMNITY``).
- ``LegalBertClauseClassifier`` configuration wrapper ready for fine-tuning on Team 1's
  frozen dataset release.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.preprocessing import MultiLabelBinarizer

from src.classification.tfidf_baseline import extract_clause_samples
from src.common.constants import CLAUSE_LABELS, DATASET_DEV_VERSION


# High-precision Malaysian tenancy clause disambiguation patterns
CLAUSE_CUE_PATTERNS: dict[str, list[str]] = {
    "RENT": [r"\bmonthly\s+rent(?:al)?\b", r"\bfixed\s+term\b", r"\blate\s+(?:payment|rent)\b", r"\boverdue\s+rent\b", r"\bcommencing\s+on\b", r"\bduration\b"],
    "DEPOSITS": [r"\bsecurity\s+deposit\b", r"\butility\s+deposit\b", r"\brefund(?:ed)?\s+(?:the\s+)?(?:security\s+|all\s+)?deposit", r"\baccess\s+card\s+deposit\b"],
    "RENEWAL": [r"\brenew(?:al)?\b", r"\boption\s+to\s+renew\b", r"\bfurther\s+term\b", r"\brent\s+review\b"],
    "EARLY_TERMINATION": [r"\bterminate\s+this\s+agreement\s+early\b", r"\bearly\s+termination\b", r"\bnot\s+terminate\s+this\s+agreement\b", r"\bearly\s+vacation\b", r"\bterminate\s+early\b"],
    "NOTICE": [r"\b\d+\s*(?:days?|hours?)\s+(?:prior\s+)?written\s+notice\b", r"\bgiving\s+\d+\s*(?:days?|hours?)\s+(?:prior\s+)?(?:written\s+)?notice\b", r"\ball\s+notices\s+shall\b", r"\bby\s+email\s+and\s+registered\s+post\b"],
    # Disambiguate REPAIRS (structural, roof, concealed pipes, wiring, major defects) vs MAINTENANCE (routine upkeep, cleaning, air-con servicing, garden, bulbs)
    "REPAIRS": [r"\bstructural\s+repairs?\b", r"\broof(?:ing)?\s+(?:repairs?|leaks?)\b", r"\bconcealed\s+plumb", r"\bexternal\s+pip", r"\bmain\s+(?:structure|plumbing)\b", r"\bstructural\s+defects?\b", r"\belectrical\s+wiring\b", r"\bmajor\s+(?:structural|plumbing|appliances)\b"],
    "MAINTENANCE": [r"\bminor\s+(?:internal\s+)?maintenance\b", r"\bkeep\s+the\s+(?:interior|property)\s+(?:clean|tidy)\b", r"\broutine\s+(?:cleaning|minor\s+maintenance)\b", r"\bair[\-\s]conditioner\s+servicing\b", r"\bservice\s+air\s+conditioners?\b", r"\bmaintain\s+(?:the\s+garden|internal\s+fittings)\b", r"\breplace\s+light\s+bulbs\b", r"\binternal\s+maintenance\b"],
    "UTILITIES": [r"\belectricity\b", r"\bwater\b", r"\bsewerage\b", r"\binternet\b", r"\butility\s+(?:bills?|charges?)\b", r"\bwi[\-\s]?fi\s+bills?\b"],
    "DAMAGE": [r"\bdamage\b", r"\bfair\s+wear\s+and\s+tear\b", r"\bnegligence\s+of\s+the\s+tenant\b", r"\bverified\s+damage\b"],
    "ALTERATIONS": [r"\balterations?\b", r"\binstall\s+fixtures\b", r"\bdrill\s+into\b", r"\bpainting\b", r"\brenovations?\b"],
    "SUBLETTING": [r"\bsublet(?:ting)?\b", r"\bpart\s+with\s+possession\b", r"\bshort[\-\s]term\s+rental\b", r"\bassign\b"],
    "PETS": [r"\bpets?\b", r"\banimals?\b"],
    "OCCUPANCY": [r"\boccupants?\b", r"\boccupancy\b", r"\bprivate\s+residence\b", r"\bmaximum\s+occupancy\b"],
    "INSPECTION": [r"\binspect(?:ion)?\b"],
    "ENTRY_RIGHTS": [r"\benter\s+(?:and\s+inspect\s+)?the\s+property\b", r"\bentry\s+rights?\b", r"\bmay\s+inspect\s+the\s+property\b"],
    "HANDOVER": [r"\bhand\s*over\b", r"\bvacant\s+possession\b", r"\bhandover\b"],
    "INVENTORY": [r"\binventory\b", r"\bfurniture\b", r"\ball\s+items\s+listed\b", r"\bkeys\s+and\s+access\s+cards\b"],
    "DISPUTE_RESOLUTION": [r"\bdisputes?\b", r"\bmediation\b", r"\barbitration\b", r"\blitigation\b"],
    "LIABILITY": [r"\bliability\b", r"\bliable\b", r"\bconsequential\s+loss\b"],
    "INDEMNITY": [r"\bindemnif(?:y|ication)\b", r"\bhold\s+harmless\b"],
    "SCHEDULE_REFERENCE": [r"\b(?:first|second|third)\s+schedule\b", r"\bschedule\s+[a-z0-9]\b"],
    "STAMP_DUTY": [r"\bstamp\s+duty\b"],
    "GOVERNING_LAW": [r"\bgoverned\s+by\s+(?:the\s+)?laws?\s+of\b", r"\blaws?\s+of\s+malaysia\b"],
}


def compute_cue_scores(text: str) -> dict[str, float]:
    """Compute interpretable lexical-cue confidence scores per clause label."""
    lower = text.lower()
    scores: dict[str, float] = {}
    for lbl, patterns in CLAUSE_CUE_PATTERNS.items():
        hits = sum(1 for p in patterns if re.search(p, lower))
        if hits > 0:
            scores[lbl] = round(min(0.96, 0.58 + 0.16 * hits), 4)
    return scores


class ProposedClauseClassifier:
    """Hybrid ML (word + char TF-IDF + OvR LogisticRegression) + domain-cue multi-label classifier."""

    model_name = "proposed_hybrid_clause_classifier"
    model_version = "1.0.0"

    def __init__(
        self,
        threshold: float = 0.48,
        ml_weight: float = 0.55,
        cue_weight: float = 0.45,
        random_state: int = 42,
    ) -> None:
        self.threshold = threshold
        self.ml_weight = ml_weight
        self.cue_weight = cue_weight
        self.random_state = random_state

        self.word_vec = TfidfVectorizer(
            ngram_range=(1, 3),
            min_df=1,
            sublinear_tf=True,
        )
        self.char_vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            min_df=2,
            sublinear_tf=True,
        )
        self.mlb = MultiLabelBinarizer(classes=CLAUSE_LABELS)
        self.clf = OneVsRestClassifier(
            LogisticRegression(
                max_iter=1000,
                class_weight="balanced",
                random_state=random_state,
            )
        )
        self.active_label_indices: list[int] = []
        self.is_fitted = False

    def fit(self, docs: list[dict[str, Any]], annotations: list[dict[str, Any]]) -> "ProposedClauseClassifier":
        texts, gold_labels, _ = extract_clause_samples(docs, annotations)
        Xw = self.word_vec.fit_transform(texts)
        Xc = self.char_vec.fit_transform(texts)
        X = hstack([Xw, Xc])
        Y_full = self.mlb.fit_transform(gold_labels)
        self.active_label_indices = [i for i in range(Y_full.shape[1]) if Y_full[:, i].sum() > 0]
        self.clf.fit(X, Y_full[:, self.active_label_indices])
        self.is_fitted = True
        return self

    def classify_text(self, clause_text: str, heading: str | None = None) -> tuple[list[str], dict[str, float]]:
        """Classify a single clause text (with optional section heading) into multi-labels."""
        cue_scores = compute_cue_scores(clause_text)
        ml_scores: dict[str, float] = {}

        if self.is_fitted:
            combined_in = f"{heading or ''} {clause_text}".strip()
            X = hstack([self.word_vec.transform([combined_in]), self.char_vec.transform([combined_in])])
            probs = self.clf.predict_proba(X)[0]
            for col_idx, global_idx in enumerate(self.active_label_indices):
                lbl = str(self.mlb.classes_[global_idx])
                ml_scores[lbl] = float(probs[col_idx])

        fused: dict[str, float] = {}
        for lbl in CLAUSE_LABELS:
            m_sc = ml_scores.get(lbl, 0.0)
            c_sc = cue_scores.get(lbl, 0.0)
            if self.is_fitted:
                if c_sc > 0 and m_sc > 0:
                    score = min(0.99, self.ml_weight * m_sc + self.cue_weight * c_sc + 0.18)
                elif c_sc > 0:
                    score = max(c_sc * 0.88, self.cue_weight * c_sc + self.ml_weight * m_sc)
                else:
                    score = self.ml_weight * m_sc
            else:
                score = c_sc
            if score >= 0.12:
                fused[lbl] = round(min(0.99, score), 4)

        chosen = sorted(lbl for lbl, sc in fused.items() if sc >= self.threshold)
        if not chosen and fused:
            top = max(fused, key=fused.get)  # type: ignore[arg-type]
            if fused[top] >= 0.30:
                chosen = [top]

        top_scores = dict(sorted(fused.items(), key=lambda kv: -kv[1])[:6])
        return chosen, top_scores

    def classify_document(self, doc: dict[str, Any]) -> list[dict[str, Any]]:
        """Classify all leaf clauses in a document with exact source locations."""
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

        results: list[dict[str, Any]] = []
        for c in leaf_clauses:
            parent = clause_map.get(c.get("parent_clause_id") or "")
            heading = c.get("heading") or (parent.get("heading") if parent else None)
            c_text = clean_text[c["start_char"] : c["end_char"]]
            labels, scores = self.classify_text(c_text, heading=heading)
            results.append(
                {
                    "clause_id": c["clause_id"],
                    "clause_number": c["clause_number"],
                    "heading": heading,
                    "text": c_text,
                    "labels": labels,
                    "label_scores": scores,
                    "page_number": c.get("page_number"),
                    "start_char": c["start_char"],
                    "end_char": c["end_char"],
                }
            )
        return results


class LegalBertClauseClassifier:
    """Configuration wrapper for fine-tuning Legal-BERT multi-label clause classification on Team 1's frozen release."""

    model_name = "legal_bert_clause_classifier"
    model_version = "1.0.0"

    def __init__(
        self,
        pretrained_model_name: str = "nlpaueb/legal-bert-base-uncased",
        max_length: int = 256,
        learning_rate: float = 2e-5,
        epochs: int = 6,
        seed: int = 42,
    ) -> None:
        self.pretrained_model_name = pretrained_model_name
        self.max_length = max_length
        self.learning_rate = learning_rate
        self.epochs = epochs
        self.seed = seed

    def get_training_config(self, dataset_version: str = DATASET_DEV_VERSION) -> dict[str, Any]:
        return {
            "model_name": self.model_name,
            "pretrained_checkpoint": self.pretrained_model_name,
            "num_labels": len(CLAUSE_LABELS),
            "problem_type": "multi_label_classification",
            "max_length": self.max_length,
            "learning_rate": self.learning_rate,
            "epochs": self.epochs,
            "seed": self.seed,
            "dataset_version": dataset_version,
        }
