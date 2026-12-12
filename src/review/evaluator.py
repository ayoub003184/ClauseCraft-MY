"""Evaluation metrics for Extraction, Clause Classification, and Party-Specific Review (Member 1)."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from src.common.constants import CLAUSE_LABELS, ENTITY_LABELS
from src.extraction.regex_baseline import locate_clause_and_page


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * p * r / (p + r) if (p + r) else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4), "tp": tp, "fp": fp, "fn": fn}


def evaluate_entity_extraction(
    docs: list[dict[str, Any]],
    annotations: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute exact span, partial span, per-label P/R/F1, value-normalisation, evidence-location, and Not-found accuracy."""
    doc_map = {d["document_id"]: d for d in docs}
    pred_map = {p["document_id"]: p for p in predictions}

    exact_tp = exact_fp = exact_fn = 0
    partial_tp = partial_fp = partial_fn = 0
    norm_correct = norm_total = 0
    loc_correct = loc_total = 0
    not_found_correct = not_found_total = 0
    false_reassurance_fields = 0

    per_label_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])  # tp, fp, fn
    error_examples: list[dict[str, Any]] = []

    for ann in annotations:
        did = ann["document_id"]
        doc = doc_map[did]
        pred = pred_map[did]
        gold_ents = ann.get("entities", [])
        pred_ents = pred.get("entities", [])

        # Exact span matching
        matched_pred_exact: set[int] = set()
        for g in gold_ents:
            hit = None
            for i, p in enumerate(pred_ents):
                if i not in matched_pred_exact and p["label"] == g["label"] and p["start_char"] == g["start_char"] and p["end_char"] == g["end_char"]:
                    hit = i
                    break
            if hit is not None:
                matched_pred_exact.add(hit)
                exact_tp += 1
                per_label_counts[g["label"]][0] += 1
            else:
                exact_fn += 1
                per_label_counts[g["label"]][2] += 1
                if len(error_examples) < 12:
                    error_examples.append(
                        {"document_id": did, "error_type": "exact_fn", "label": g["label"], "gold_text": g["source_text"]}
                    )
        for i, p in enumerate(pred_ents):
            if i not in matched_pred_exact:
                exact_fp += 1
                per_label_counts[p["label"]][1] += 1
                if len(error_examples) < 12:
                    error_examples.append(
                        {"document_id": did, "error_type": "exact_fp", "label": p["label"], "pred_text": p["source_text"]}
                    )

        # Partial span matching (any character overlap with same label) + normalization & evidence-location accuracy
        matched_pred_partial: set[int] = set()
        for g in gold_ents:
            hit_p = None
            for i, p in enumerate(pred_ents):
                if i not in matched_pred_partial and p["label"] == g["label"] and max(p["start_char"], g["start_char"]) < min(p["end_char"], g["end_char"]):
                    hit_p = i
                    break
            if hit_p is not None:
                matched_pred_partial.add(hit_p)
                partial_tp += 1
                p_obj = pred_ents[hit_p]
                norm_total += 1
                if str(p_obj["normalized_value"]).lower() == str(g["normalized_value"]).lower():
                    norm_correct += 1
                gold_cid, _, gold_page = locate_clause_and_page(doc, g["start_char"], g["end_char"])
                loc_total += 1
                if p_obj.get("clause_id") == gold_cid and p_obj.get("page_number") == gold_page:
                    loc_correct += 1
            else:
                partial_fn += 1
        partial_fp += len(pred_ents) - len(matched_pred_partial)

        # Not-found accuracy across assessed entity labels. Source-imported datasets may
        # distinguish genuinely missing fields from fields that were never annotated;
        # treating not_annotated as absent gold would inflate not-found scores.
        gold_present_labels = {g["label"] for g in gold_ents}
        pred_fields = pred.get("fields", {})
        assessed_statuses = ann.get("document_statuses")
        for lbl in ENTITY_LABELS:
            if lbl not in gold_present_labels:
                if assessed_statuses is not None and assessed_statuses.get(lbl) not in (
                    "missing",
                    "not_applicable",
                ):
                    continue
                not_found_total += 1
                if pred_fields.get(lbl, {}).get("status") == "not_found":
                    not_found_correct += 1
                else:
                    false_reassurance_fields += 1

    per_label = {lbl: _prf(*counts) for lbl, counts in sorted(per_label_counts.items())}
    return {
        "exact_span": _prf(exact_tp, exact_fp, exact_fn),
        "partial_span": _prf(partial_tp, partial_fp, partial_fn),
        "value_normalization_accuracy": round(norm_correct / norm_total, 4) if norm_total else 0.0,
        "evidence_location_accuracy": round(loc_correct / loc_total, 4) if loc_total else 0.0,
        "not_found_accuracy": round(not_found_correct / not_found_total, 4) if not_found_total else 0.0,
        "false_hallucination_on_missing_rate": round(false_reassurance_fields / not_found_total, 4) if not_found_total else 0.0,
        "per_label_exact": per_label,
        "error_examples": error_examples,
    }


def evaluate_clause_classification(
    annotations: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute multi-label micro/macro F1, per-label scores, and confusion analysis (incl. REPAIRS vs MAINTENANCE)."""
    pred_map = {p["document_id"]: p for p in predictions}
    per_label: dict[str, list[int]] = {lbl: [0, 0, 0] for lbl in CLAUSE_LABELS}
    confusion_pairs: Counter[tuple[str, str]] = Counter()
    repairs_vs_maintenance = {
        "gold_REPAIRS_pred_MAINTENANCE": 0,
        "gold_MAINTENANCE_pred_REPAIRS": 0,
        "both_correct_REPAIRS": 0,
        "both_correct_MAINTENANCE": 0,
    }

    for ann in annotations:
        did = ann["document_id"]
        gold_clauses = ann.get("clause_labels", {})
        pred_clauses = {c["clause_id"]: set(c["labels"]) for c in pred_map[did].get("clauses", [])}

        for cid, g_list in gold_clauses.items():
            g_set = set(g_list)
            p_set = pred_clauses.get(cid, set())

            for lbl in CLAUSE_LABELS:
                in_g = lbl in g_set
                in_p = lbl in p_set
                if in_g and in_p:
                    per_label[lbl][0] += 1
                elif not in_g and in_p:
                    per_label[lbl][1] += 1
                elif in_g and not in_p:
                    per_label[lbl][2] += 1

            # Record cross-label confusions for missed gold vs extra predicted labels
            missed = g_set - p_set
            extra = p_set - g_set
            for m in missed:
                for ex in extra:
                    confusion_pairs[(m, ex)] += 1

            if "REPAIRS" in g_set and "REPAIRS" in p_set:
                repairs_vs_maintenance["both_correct_REPAIRS"] += 1
            if "MAINTENANCE" in g_set and "MAINTENANCE" in p_set:
                repairs_vs_maintenance["both_correct_MAINTENANCE"] += 1
            if "REPAIRS" in g_set and "REPAIRS" not in p_set and "MAINTENANCE" in p_set:
                repairs_vs_maintenance["gold_REPAIRS_pred_MAINTENANCE"] += 1
            if "MAINTENANCE" in g_set and "MAINTENANCE" not in p_set and "REPAIRS" in p_set:
                repairs_vs_maintenance["gold_MAINTENANCE_pred_REPAIRS"] += 1

    micro_tp = sum(v[0] for v in per_label.values())
    micro_fp = sum(v[1] for v in per_label.values())
    micro_fn = sum(v[2] for v in per_label.values())

    active_f1s = []
    per_label_metrics = {}
    for lbl, counts in per_label.items():
        if counts[0] + counts[1] + counts[2] > 0:
            m = _prf(*counts)
            per_label_metrics[lbl] = m
            if counts[0] + counts[2] > 0:
                active_f1s.append(m["f1"])

    return {
        "micro": _prf(micro_tp, micro_fp, micro_fn),
        "macro_f1": round(sum(active_f1s) / len(active_f1s), 4) if active_f1s else 0.0,
        "per_label": per_label_metrics,
        "repairs_vs_maintenance_analysis": repairs_vs_maintenance,
        "top_confusion_pairs": [
            {"gold": g, "predicted": p, "count": cnt}
            for (g, p), cnt in confusion_pairs.most_common(10)
        ],
    }


def evaluate_review_findings(
    annotations: list[dict[str, Any]],
    findings_by_doc: dict[str, list[dict[str, Any]]],
    perspective: str,
) -> dict[str, Any]:
    """Evaluate precision, recall, F1, Not-found accuracy, and false-reassurance rate per perspective."""
    tp = fp = fn = 0
    false_reassurance = 0
    total_gold_risks = 0
    evidence_valid = 0
    evidence_checked = 0

    documents_evaluated = 0
    for ann in annotations:
        did = ann["document_id"]
        if not ann.get("expected_findings"):
            continue
        documents_evaluated += 1
        exp = ann.get("expected_findings", {}).get(perspective, {})
        pred_list = findings_by_doc.get(did, [])

        for f in pred_list:
            if f["status"] == "not_found":
                evidence_checked += 1
                if f["evidence"] is None:
                    evidence_valid += 1
            else:
                evidence_checked += 1
                if f["evidence"] is not None and f["evidence"].get("source_text"):
                    evidence_valid += 1

        # Compare expected (category, topic) pairs against predicted pairs
        gold_pairs: set[tuple[str, str]] = set()
        for cat, topics in exp.items():
            for t in topics:
                gold_pairs.add((cat, t))
                if cat in ("red", "amber", "grey"):
                    total_gold_risks += 1

        pred_pairs = {(f["category"], f["topic"]) for f in pred_list if f["category"] != "informational"}

        for pair in gold_pairs:
            if pair in pred_pairs:
                tp += 1
            else:
                fn += 1
                # False reassurance: expected a red/amber/grey risk, but system marked it green or missed it
                if pair[0] in ("red", "amber", "grey"):
                    if ("green", pair[1]) in pred_pairs or all(p[1] != pair[1] for p in pred_pairs):
                        false_reassurance += 1
        for pair in pred_pairs:
            if pair not in gold_pairs and any(pair[0] in exp for _ in [0]):
                fp += 1

    metrics = _prf(tp, fp, fn)
    metrics["perspective"] = perspective
    metrics["documents_evaluated"] = documents_evaluated
    metrics["false_reassurance_rate"] = round(false_reassurance / total_gold_risks, 4) if total_gold_risks else 0.0
    metrics["evidence_contract_compliance"] = round(evidence_valid / evidence_checked, 4) if evidence_checked else 1.0
    return metrics
