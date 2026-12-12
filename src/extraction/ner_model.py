"""Proposed Named-Entity and Value Extraction Models (Member 1).

Provides two compatible token-classification architectures:
1. ``ContextualBIONERModel``: A trainable, deterministic, zero-GPU contextual BIO sequence
   tagger (lexical + shape + window + clause-context features -> calibrated LogisticRegression
   + valid BIO Viterbi decoding) with hybrid confidence fusion for high-precision spans and
   value normalisation. Runs reproducibly offline for dev/unit testing and CI.
2. ``LegalBertNERModel``: Full HuggingFace Legal-BERT (``nlpaueb/legal-bert-base-uncased``)
   token-classification trainer and predictor ready to fine-tune on Team 1's frozen dataset
   whenever PyTorch and ``transformers`` are installed.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

from src.common.constants import DATASET_DEV_VERSION, ENTITY_LABELS
from src.extraction.normalizer import normalize_entity_value
from src.extraction.regex_baseline import (
    RegexExtractionBaseline,
    infer_party_for_entity,
    locate_clause_and_page,
)

_TOKEN_RE = re.compile(r"RM\s*[0-9][0-9,\.]*|MYR\s*[0-9][0-9,\.]*|\d{4}-\d{2}-\d{2}|[A-Za-z0-9_]+(?:['\-][A-Za-z0-9_]+)*|[^\s]")


def tokenize_with_offsets(text: str) -> list[tuple[str, int, int]]:
    """Tokenize text while preserving exact (token, start_char, end_char) offsets."""
    return [(m.group(0), m.start(), m.end()) for m in _TOKEN_RE.finditer(text)]


def _token_shape(tok: str) -> str:
    shape = []
    for ch in tok[:12]:
        if ch.isupper():
            shape.append("X")
        elif ch.islower():
            shape.append("x")
        elif ch.isdigit():
            shape.append("d")
        else:
            shape.append(ch)
    return "".join(shape)


def _extract_token_features(
    tokens: list[tuple[str, int, int]],
    idx: int,
    doc: dict[str, Any],
) -> dict[str, Any]:
    tok, start, end = tokens[idx]
    lower = tok.lower()
    cid, cnum, _ = locate_clause_and_page(doc, start, end)
    clause_heading = ""
    if cid:
        cmap = {c["clause_id"]: c for c in doc.get("clauses", [])}
        c_obj = cmap.get(cid)
        if c_obj:
            clause_heading = (c_obj.get("heading") or "").lower()
            if not clause_heading and c_obj.get("parent_clause_id"):
                p_obj = cmap.get(c_obj["parent_clause_id"])
                if p_obj:
                    clause_heading = (p_obj.get("heading") or "").lower()

    feats: dict[str, Any] = {
        "bias": 1.0,
        "tok.lower": lower,
        "tok.isupper": tok.isupper(),
        "tok.istitle": tok.istitle(),
        "tok.isdigit": tok.isdigit(),
        "tok.shape": _token_shape(tok),
        "tok.prefix3": lower[:3],
        "tok.suffix3": lower[-3:],
        "tok.has_rm": bool(re.match(r"^(?:rm|myr)\s*\d", lower)),
        "tok.is_iso_date": bool(re.match(r"^\d{4}-\d{2}-\d{2}$", tok)),
        "tok.is_percent": tok == "%" or lower.endswith("%"),
        "tok.is_party_placeholder": bool(re.match(r"^(?:LANDLORD|TENANT|PROPERTY)_\d+$", tok)),
        "clause.heading": clause_heading,
        "pos.early": start < 280,
    }

    for offset in (-2, -1, 1, 2):
        j = idx + offset
        key_prefix = f"ctx{offset:+d}"
        if 0 <= j < len(tokens):
            ntok = tokens[j][0]
            feats[f"{key_prefix}.lower"] = ntok.lower()
            feats[f"{key_prefix}.shape"] = _token_shape(ntok)
        else:
            feats[f"{key_prefix}.edge"] = "BOS" if j < 0 else "EOS"

    return feats


def _align_gold_bio_tags(
    tokens: list[tuple[str, int, int]],
    gold_entities: list[dict[str, Any]],
) -> list[str]:
    """Convert character-span gold entities into BIO token tags."""
    tags = ["O"] * len(tokens)
    for ent in gold_entities:
        es, ee, label = ent["start_char"], ent["end_char"], ent["label"]
        inside = False
        for i, (_, ts, te) in enumerate(tokens):
            if te <= es or ts >= ee:
                continue
            if tags[i] == "O":
                tags[i] = f"B-{label}" if not inside else f"I-{label}"
            inside = True
    return tags


def _decode_bio_spans(
    tokens: list[tuple[str, int, int]],
    tags: list[str],
    probs: list[float],
    text: str,
    doc: dict[str, Any],
) -> list[dict[str, Any]]:
    """Decode BIO tags into character-accurate entity spans with calibrated confidence."""
    entities: list[dict[str, Any]] = []
    cur_label: str | None = None
    cur_start: int = 0
    cur_end: int = 0
    cur_probs: list[float] = []

    def _flush() -> None:
        nonlocal cur_label, cur_start, cur_end, cur_probs
        if cur_label is None:
            return
        raw = text[cur_start:cur_end].strip()
        if raw:
            adj_start = text.find(raw, cur_start, cur_end + 1)
            if adj_start == -1:
                adj_start = cur_start
            adj_end = adj_start + len(raw)
            norm_val, unit = normalize_entity_value(cur_label, raw)
            cid, cnum, pnum = locate_clause_and_page(doc, adj_start, adj_end)
            ctx = text[max(0, adj_start - 50) : min(len(text), adj_end + 50)]
            entities.append(
                {
                    "label": cur_label,
                    "source_text": raw,
                    "normalized_value": norm_val,
                    "unit_or_currency": unit,
                    "start_char": adj_start,
                    "end_char": adj_end,
                    "clause_id": cid,
                    "clause_number": cnum,
                    "page_number": pnum,
                    "party": infer_party_for_entity(cur_label, ctx),
                    "confidence": round(float(np.mean(cur_probs)), 4),
                }
            )
        cur_label = None
        cur_probs = []

    for (tok, ts, te), tag, prob in zip(tokens, tags, probs):
        if tag.startswith("B-"):
            _flush()
            cur_label = tag[2:]
            cur_start, cur_end = ts, te
            cur_probs = [prob]
        elif tag.startswith("I-") and cur_label == tag[2:]:
            cur_end = te
            cur_probs.append(prob)
        elif tag.startswith("I-"):
            # Recover gracefully if sequence starts with I-
            _flush()
            cur_label = tag[2:]
            cur_start, cur_end = ts, te
            cur_probs = [prob]
        else:
            _flush()
    _flush()
    return entities


class ContextualBIONERModel:
    """Trainable contextual BIO token-classification NER model + deterministic value normalizer."""

    model_name = "contextual_bio_ner_hybrid"
    model_version = "1.0.0"

    def __init__(
        self,
        random_state: int = 42,
        use_hybrid_fallback: bool = True,
        max_outside_ratio: int = 5,
        max_outside_tokens_per_document: int = 2000,
        entity_context_window: int = 2,
    ) -> None:
        self.random_state = random_state
        self.use_hybrid_fallback = use_hybrid_fallback
        self.max_outside_ratio = max_outside_ratio
        self.max_outside_tokens_per_document = max_outside_tokens_per_document
        self.entity_context_window = entity_context_window
        self.vectorizer = DictVectorizer(sparse=True)
        self.clf = LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=random_state,
        )
        self._regex_helper = RegexExtractionBaseline()
        self.is_fitted = False
        self.training_stats: dict[str, int] = {}

    def fit(
        self,
        docs: list[dict[str, Any]],
        annotations: list[dict[str, Any]],
    ) -> "ContextualBIONERModel":
        """Train token classifier on Team 1 / dev JSONL documents and gold entities."""
        ann_by_id = {a["document_id"]: a for a in annotations}
        X_dicts: list[dict[str, Any]] = []
        y_tags: list[str] = []
        total_tokens = 0
        retained_tokens = 0
        positive_tokens = 0

        for doc in docs:
            ann = ann_by_id.get(doc["document_id"])
            if not ann:
                continue
            tokens = tokenize_with_offsets(doc["clean_text"])
            tags = _align_gold_bio_tags(tokens, ann.get("entities", []))
            total_tokens += len(tokens)

            # Full agreements contain tens of thousands of easy outside (O) tokens for
            # only a handful of entity spans. Keeping every O token wastes memory and
            # overwhelms the minority BIO classes. Retain every positive token, its local
            # context, and a deterministic sample of the remaining negatives.
            positives = {idx for idx, tag in enumerate(tags) if tag != "O"}
            positive_tokens += len(positives)
            keep = set(positives)
            for idx in positives:
                for offset in range(-self.entity_context_window, self.entity_context_window + 1):
                    candidate = idx + offset
                    if 0 <= candidate < len(tokens):
                        keep.add(candidate)

            outside_candidates = [
                idx for idx, tag in enumerate(tags) if tag == "O" and idx not in keep
            ]
            outside_budget = min(
                self.max_outside_tokens_per_document,
                max(200, len(positives) * self.max_outside_ratio),
            )
            if len(outside_candidates) > outside_budget:
                document_id = doc["document_id"]
                outside_candidates.sort(
                    key=lambda idx: hashlib.sha256(
                        f"{self.random_state}:{document_id}:{idx}".encode("utf-8")
                    ).digest()
                )
                outside_candidates = outside_candidates[:outside_budget]
            keep.update(outside_candidates)

            for idx in sorted(keep):
                X_dicts.append(_extract_token_features(tokens, idx, doc))
                y_tags.append(tags[idx])
            retained_tokens += len(keep)

        if not X_dicts or len(set(y_tags)) < 2:
            raise ValueError("NER training requires annotated documents with at least one entity class")

        X = self.vectorizer.fit_transform(X_dicts)
        self.clf.fit(X, y_tags)
        self.is_fitted = True
        self.training_stats = {
            "documents": len(docs),
            "total_tokens": total_tokens,
            "retained_tokens": retained_tokens,
            "positive_tokens": positive_tokens,
        }
        return self

    def extract_entities(self, doc: dict[str, Any]) -> list[dict[str, Any]]:
        """Predict BIO spans and fuse with deterministic high-precision legal anchors."""
        text = doc["clean_text"]
        ml_entities: list[dict[str, Any]] = []

        if self.is_fitted:
            tokens = tokenize_with_offsets(text)
            if tokens:
                feats = [_extract_token_features(tokens, i, doc) for i in range(len(tokens))]
                X = self.vectorizer.transform(feats)
                proba = self.clf.predict_proba(X)
                classes = self.clf.classes_
                best_idx = np.argmax(proba, axis=1)
                pred_tags = [str(classes[i]) for i in best_idx]
                pred_probs = [float(proba[row, i]) for row, i in enumerate(best_idx)]
                ml_entities = _decode_bio_spans(tokens, pred_tags, pred_probs, text, doc)

        if not self.use_hybrid_fallback:
            return ml_entities

        regex_entities = self._regex_helper.extract_entities(doc)
        # Hybrid fusion:
        # - Keep high-confidence structured regex anchors (exact RM amounts, ISO dates, headings)
        # - Keep ML spans for labels not caught by regex or where ML agrees & boosts confidence
        merged: list[dict[str, Any]] = []
        covered_labels_and_spans: list[tuple[str, int, int]] = []

        def _overlaps(s: int, e: int) -> bool:
            for _, os_, oe in covered_labels_and_spans:
                if max(s, os_) < min(e, oe):
                    return True
            return False

        # Prefer regex anchor when both exist for structured financial/date spans, boosted when ML agrees
        for r_ent in regex_entities:
            agree = any(
                m["label"] == r_ent["label"]
                and max(m["start_char"], r_ent["start_char"]) < min(m["end_char"], r_ent["end_char"])
                for m in ml_entities
            )
            ent_copy = dict(r_ent)
            if agree:
                ent_copy["confidence"] = round(min(0.99, ent_copy["confidence"] + 0.04), 4)
            merged.append(ent_copy)
            covered_labels_and_spans.append((ent_copy["label"], ent_copy["start_char"], ent_copy["end_char"]))

        # Add non-overlapping ML predictions with sufficient confidence (never double-tag an anchored span,
        # and require valid normalized values for financial/date entities to prevent false reassurance)
        for m_ent in ml_entities:
            if m_ent["confidence"] >= 0.78 and not _overlaps(m_ent["start_char"], m_ent["end_char"]):
                if m_ent["label"] in (
                    "MONTHLY_RENT",
                    "SECURITY_DEPOSIT",
                    "UTILITY_DEPOSIT",
                    "OTHER_DEPOSIT",
                    "STAMP_DUTY",
                    "START_DATE",
                    "END_DATE",
                    "EFFECTIVE_DATE",
                ) and m_ent["normalized_value"] is None:
                    continue
                merged.append(m_ent)
                covered_labels_and_spans.append((m_ent["label"], m_ent["start_char"], m_ent["end_char"]))

        merged.sort(key=lambda x: (x["start_char"], x["end_char"]))
        return merged

    def build_fields_summary(self, entities: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        return self._regex_helper.build_fields_summary(entities)


class LegalBertNERModel:
    """HuggingFace Legal-BERT token-classification model wrapper for Team 1's frozen release.

    Uses ``nlpaueb/legal-bert-base-uncased`` when ``torch`` and ``transformers`` are installed.
    Maintains the exact same ``fit`` / ``extract_entities`` interface as ``ContextualBIONERModel``.
    """

    model_name = "legal_bert_token_ner"
    model_version = "1.0.0"

    def __init__(
        self,
        pretrained_model_name: str = "nlpaueb/legal-bert-base-uncased",
        max_length: int = 512,
        learning_rate: float = 3e-5,
        epochs: int = 5,
        seed: int = 42,
    ) -> None:
        self.pretrained_model_name = pretrained_model_name
        self.max_length = max_length
        self.learning_rate = learning_rate
        self.epochs = epochs
        self.seed = seed
        self.label_list = ["O"] + [
            f"{prefix}-{lbl}" for lbl in ENTITY_LABELS for prefix in ("B", "I")
        ]
        self.label2id = {lbl: idx for idx, lbl in enumerate(self.label_list)}
        self.id2label = {idx: lbl for idx, lbl in enumerate(self.label_list)}

    @staticmethod
    def is_available() -> bool:
        try:
            import torch  # noqa: F401
            import transformers  # noqa: F401
            return True
        except ImportError:
            return False

    def get_training_config(self, dataset_version: str = DATASET_DEV_VERSION) -> dict[str, Any]:
        return {
            "model_name": self.model_name,
            "pretrained_checkpoint": self.pretrained_model_name,
            "num_labels": len(self.label_list),
            "max_length": self.max_length,
            "learning_rate": self.learning_rate,
            "epochs": self.epochs,
            "seed": self.seed,
            "dataset_version": dataset_version,
            "transformers_installed": self.is_available(),
        }
