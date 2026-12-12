"""Fine-tune Legal-BERT for multi-label lease clause classification.

This experiment uses only labelled clauses from the versioned Team 1 release. Template
families are already isolated by the release split. Model weights are saved below
`.models/` (Git-ignored); metrics and configuration are safe to commit.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import torch
from sklearn.metrics import f1_score, precision_recall_fscore_support
from sklearn.preprocessing import MultiLabelBinarizer
from torch.utils.data import Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    Trainer,
    TrainingArguments,
    set_seed,
)

from src.classification.tfidf_baseline import extract_clause_samples
from src.common.constants import CLAUSE_LABELS
from src.extraction.pipeline import load_jsonl


class ClauseDataset(Dataset):
    def __init__(self, encodings: dict[str, Any], labels: np.ndarray) -> None:
        self.encodings = encodings
        self.labels = labels.astype(np.float32)

    def __len__(self) -> int:
        return len(self.labels)

    def __getitem__(self, index: int) -> dict[str, torch.Tensor]:
        item = {key: torch.tensor(values[index]) for key, values in self.encodings.items()}
        item["labels"] = torch.tensor(self.labels[index], dtype=torch.float32)
        return item


def split_records(
    documents: list[dict[str, Any]], annotations: list[dict[str, Any]], split: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    ids = {row["document_id"] for row in annotations if row["split"] == split}
    return (
        [row for row in documents if row["document_id"] in ids],
        [row for row in annotations if row["document_id"] in ids],
    )


def metrics_at_threshold(labels: np.ndarray, scores: np.ndarray, threshold: float) -> dict[str, float]:
    predictions = (scores >= threshold).astype(int)
    precision, recall, micro_f1, _ = precision_recall_fscore_support(
        labels, predictions, average="micro", zero_division=0
    )
    active = labels.sum(axis=0) > 0
    macro_f1 = f1_score(labels[:, active], predictions[:, active], average="macro", zero_division=0)
    return {
        "threshold": round(threshold, 2),
        "micro_precision": round(float(precision), 4),
        "micro_recall": round(float(recall), 4),
        "micro_f1": round(float(micro_f1), 4),
        "macro_f1": round(float(macro_f1), 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents", type=Path, default=ROOT / "data/processed/aleasebert_v1.0.jsonl")
    parser.add_argument("--annotations", type=Path, default=ROOT / "data/releases/v1.0-source-gold/annotations_train_val.jsonl")
    parser.add_argument("--model", default="nlpaueb/legal-bert-small-uncased")
    parser.add_argument("--output-dir", type=Path, default=ROOT / ".models/legalbert-clause-v1.0")
    parser.add_argument("--results", type=Path, default=ROOT / "experiments/results/legalbert_clause_source_gold_results.json")
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise SystemExit("CUDA is required for this experiment; install a CUDA-enabled PyTorch wheel.")
    set_seed(args.seed)

    documents = load_jsonl(args.documents)
    annotations = load_jsonl(args.annotations)
    train_docs, train_annotations = split_records(documents, annotations, "train")
    val_docs, val_annotations = split_records(documents, annotations, "val")
    train_texts, train_labels, _ = extract_clause_samples(train_docs, train_annotations)
    val_texts, val_labels, _ = extract_clause_samples(val_docs, val_annotations)
    if not train_texts or not val_texts:
        raise SystemExit("The release has no labelled train/validation clauses.")

    mlb = MultiLabelBinarizer(classes=CLAUSE_LABELS)
    y_train = mlb.fit_transform(train_labels)
    y_val = mlb.transform(val_labels)
    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)
    train_encodings = tokenizer(
        train_texts, truncation=True, padding="max_length", max_length=args.max_length
    )
    val_encodings = tokenizer(
        val_texts, truncation=True, padding="max_length", max_length=args.max_length
    )

    model = AutoModelForSequenceClassification.from_pretrained(
        args.model,
        num_labels=len(CLAUSE_LABELS),
        problem_type="multi_label_classification",
        use_kernels=False,
        id2label={index: label for index, label in enumerate(CLAUSE_LABELS)},
        label2id={label: index for index, label in enumerate(CLAUSE_LABELS)},
    )
    training_args = TrainingArguments(
        output_dir=str(args.output_dir),
        num_train_epochs=args.epochs,
        learning_rate=args.learning_rate,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size * 2,
        gradient_accumulation_steps=2,
        weight_decay=0.01,
        warmup_steps=max(1, len(train_texts) // args.batch_size // 10),
        fp16=True,
        gradient_checkpointing=True,
        eval_strategy="epoch",
        save_strategy="no",
        logging_strategy="steps",
        logging_steps=10,
        report_to="none",
        seed=args.seed,
        data_seed=args.seed,
        disable_tqdm=False,
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=ClauseDataset(train_encodings, y_train),
        eval_dataset=ClauseDataset(val_encodings, y_val),
    )
    started = time.time()
    train_output = trainer.train()
    prediction = trainer.predict(ClauseDataset(val_encodings, y_val))
    probabilities = 1.0 / (1.0 + np.exp(-prediction.predictions))
    threshold_results = [
        metrics_at_threshold(y_val, probabilities, threshold)
        for threshold in np.arange(0.20, 0.65, 0.05)
    ]
    best = max(threshold_results, key=lambda row: (row["micro_f1"], row["macro_f1"]))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))
    args.results.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "experiment_id": "EXP-LEGALBERT-CLAUSE-SOURCE-GOLD-001",
        "dataset_version": "v1.0-source-gold",
        "model": args.model,
        "model_licence": "CC BY-SA 4.0",
        "seed": args.seed,
        "train_documents": len(train_docs),
        "validation_documents": len(val_docs),
        "train_labelled_clauses": len(train_texts),
        "validation_labelled_clauses": len(val_texts),
        "template_family_overlap": sorted(
            {row["template_family"] for row in train_annotations}
            & {row["template_family"] for row in val_annotations}
        ),
        "hyperparameters": {
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "gradient_accumulation_steps": 2,
            "max_length": args.max_length,
            "learning_rate": args.learning_rate,
        },
        "hardware": {
            "platform": platform.platform(),
            "torch": torch.__version__,
            "cuda": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0),
        },
        "runtime_seconds": round(time.time() - started, 2),
        "training_loss": round(float(train_output.training_loss), 6),
        "threshold_search": threshold_results,
        "best_validation": best,
        "limitations": [
            "Validation threshold is selected on the validation split and is not a protected-test result.",
            "Source-gold labels cover only direct ALeaseBERT-to-ClauseCraft mappings.",
            "The corpus is predominantly mixed-jurisdiction commercial leases.",
        ],
    }
    args.results.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
