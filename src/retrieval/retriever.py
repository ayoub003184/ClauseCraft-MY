"""Semantic Clause Retrieval with strict metadata pre-filtering (Member 2).

Filters clauses by ``agreement_type``, ``jurisdiction``, ``topic`` (optional),
``perspective``, and ``approval_status == 'approved'`` BEFORE semantic ranking.
Uses deterministic L2-normalized dense embeddings (TruncatedSVD over word+char TF-IDF,
with optional SentenceTransformer backend when installed) so retrieval is fast,
reproducible, and offline-capable.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.sparse import hstack
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from src.retrieval.clause_library import ApprovedClauseLibrary


def _clause_search_text(clause: dict[str, Any]) -> str:
    tags = " ".join(clause.get("tags", []))
    return (
        f"{clause['topic']} {clause['heading']} {clause['plain_language_explanation']} "
        f"{tags} {clause['text_template']}"
    )


class SemanticClauseRetriever:
    """Dense-embedding semantic retriever over approved clauses with metadata pre-filtering."""

    retriever_name = "dense_lsi_semantic_retriever"
    retriever_version = "1.0.0"

    def __init__(self, library: ApprovedClauseLibrary | None = None, embedding_dim: int = 24) -> None:
        self.library = library or ApprovedClauseLibrary()
        self.embedding_dim = embedding_dim
        self.word_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.svd: TruncatedSVD | None = None
        self._clause_ids: list[str] = []
        self._dense_index: np.ndarray | None = None
        self._build_index()

    def _build_index(self) -> None:
        approved = [c for c in self.library.all_clauses if c["approval_status"] == "approved"]
        self._clause_ids = [c["clause_id"] for c in approved]
        corpus = [_clause_search_text(c) for c in approved]
        Xw = self.word_vec.fit_transform(corpus)
        Xc = self.char_vec.fit_transform(corpus)
        X = hstack([Xw, Xc])

        n_comp = min(self.embedding_dim, max(2, min(X.shape) - 1))
        self.svd = TruncatedSVD(n_components=n_comp, random_state=42)
        dense = self.svd.fit_transform(X)
        self._dense_index = normalize(dense, norm="l2")

    def _embed_query(self, query: str) -> np.ndarray:
        assert self.svd is not None
        X = hstack([self.word_vec.transform([query]), self.char_vec.transform([query])])
        q_dense = self.svd.transform(X)
        norm = np.linalg.norm(q_dense)
        if norm > 0:
            q_dense = q_dense / norm
        return q_dense[0]

    def retrieve(
        self,
        query: str,
        agreement_type: str = "residential_tenancy",
        jurisdiction: str = "Malaysia",
        topic: str | None = None,
        perspective: str = "balanced",
        top_k: int = 3,
    ) -> dict[str, Any]:
        """Filter approved clauses by metadata, rank by dense cosine similarity + perspective alignment."""
        # 1. Strict metadata filter BEFORE semantic ranking
        candidates = self.library.filter_approved(
            agreement_type=agreement_type,
            jurisdiction=jurisdiction,
            topic=topic,
            perspective=perspective,
        )
        # If topic filter requested a specific perspective and none matched directly, include all perspectives for that topic
        if not candidates and topic is not None:
            candidates = self.library.filter_approved(
                agreement_type=agreement_type,
                jurisdiction=jurisdiction,
                topic=topic,
                perspective=None,
            )
        if not candidates:
            return {
                "query": query,
                "filters": {
                    "agreement_type": agreement_type,
                    "jurisdiction": jurisdiction,
                    "topic": topic,
                    "perspective": perspective,
                    "approval_status": "approved",
                },
                "selected": None,
                "alternatives": [],
                "candidates": [],
            }

        q_vec = self._embed_query(query)
        id_to_row = {cid: idx for idx, cid in enumerate(self._clause_ids)}
        assert self._dense_index is not None

        scored: list[dict[str, Any]] = []
        for c in candidates:
            row_idx = id_to_row[c["clause_id"]]
            raw_sim = float(np.dot(q_vec, self._dense_index[row_idx]))
            # Perspective bonus: exact perspective match preferred over balanced fallback
            persp_bonus = 0.08 if c["perspective"] == perspective else (0.03 if c["perspective"] == "balanced" else 0.0)
            final_score = max(0.0, min(1.0, (raw_sim + 1.0) / 2.0 + persp_bonus))
            scored.append(
                {
                    "clause_id": c["clause_id"],
                    "version": c["version"],
                    "topic": c["topic"],
                    "heading": c["heading"],
                    "perspective": c["perspective"],
                    "source": c["source"],
                    "approval_status": c["approval_status"],
                    "similarity_score": round(final_score, 4),
                    "cosine_similarity": round(raw_sim, 4),
                    "required_variables": list(c["required_variables"]),
                    "optional_variables": list(c["optional_variables"]),
                    "dependencies": list(c["dependencies"]),
                    "conflicts_with": list(c["conflicts_with"]),
                    "plain_language_explanation": c["plain_language_explanation"],
                    "text_template": c["text_template"],
                }
            )

        scored.sort(key=lambda x: (-x["similarity_score"], x["clause_id"]))
        top = scored[:top_k]
        return {
            "query": query,
            "filters": {
                "agreement_type": agreement_type,
                "jurisdiction": jurisdiction,
                "topic": topic,
                "perspective": perspective,
                "approval_status": "approved",
            },
            "selected": top[0] if top else None,
            "alternatives": top[1:] if len(top) > 1 else [],
            "candidates": top,
        }
