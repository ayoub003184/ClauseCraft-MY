"""Fine-tune Legal-BERT token classification on source-gold entity spans."""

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
from sklearn.metrics import precision_recall_fscore_support
from torch.utils.data import Dataset
from transformers import (
    AutoModelForTokenClassification,
    AutoTokenizer,
    Trainer,
    TrainingArguments,
    set_seed,
)

from src.common.constants import ENTITY_LABELS
from src.extraction.pipeline import load_jsonl


LABELS = ["O"] + [f"{prefix}-{label}" for label in ENTITY_LABELS for prefix in ("B", "I")]
LABEL2ID = {label: index for index, label in enumerate(LABELS)}
ID2LABEL = {index: label for label, index in LABEL2ID.items()}


class TokenDataset(Dataset):
    def __init__(self, rows: list[dict[str, torch.Tensor]]) -> None:
        self.rows = rows

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int) -> dict[str, torch.Tensor]:
        return self.rows[index]


def make_windows(text_length: int, entities: list[dict[str, Any]], context: int = 450) -> list[tuple[int, int]]:
    windows = {
        (max(0, entity["start_char"] - context), min(text_length, entity["end_char"] + context))
        for entity in entities
    }
    return sorted(windows)


def encode_split(
    documents: dict[str, dict[str, Any]],
    annotations: list[dict[str, Any]],
    tokenizer,
    split: str,
    max_length: int,
) -> tuple[list[dict[str, torch.Tensor]], dict[str, int]]:
    rows: list[dict[str, torch.Tensor]] = []
    positive_tokens = 0
    for annotation in annotations:
        if annotation["split"] != split or not annotation["entities"]:
            continue
        document = documents[annotation["document_id"]]
        text = document["clean_text"]
        for window_start, window_end in make_windows(len(text), annotation["entities"]):
            window_text = text[window_start:window_end]
            encoding = tokenizer(
                window_text,
                truncation=True,
                padding="max_length",
                max_length=max_length,
                return_offsets_mapping=True,
            )
            offsets = encoding.pop("offset_mapping")
            labels = []
            begun: set[str] = set()
            for token_start, token_end in offsets:
                if token_start == token_end:
                    labels.append(-100)
                    continue
                absolute_start = window_start + token_start
                absolute_end = window_start + token_end
                selected = None
                for entity in annotation["entities"]:
                    if max(absolute_start, entity["start_char"]) < min(absolute_end, entity["end_char"]):
                        selected = entity
                        break
                if selected is None:
                    labels.append(LABEL2ID["O"])
                else:
                    annotation_id = selected["annotation_id"]
                    prefix = "I" if annotation_id in begun else "B"
                    begun.add(annotation_id)
                    labels.append(LABEL2ID[f"{prefix}-{selected['label']}"])
                    positive_tokens += 1
            if any(label > 0 for label in labels):
                row = {key: torch.tensor(value) for key, value in encoding.items()}
                row["labels"] = torch.tensor(labels, dtype=torch.long)
                rows.append(row)
    return rows, {"windows": len(rows), "positive_tokens": positive_tokens}


def compute_metrics(prediction) -> dict[str, float]:
    logits, labels = prediction
    predicted = np.argmax(logits, axis=-1)
    mask = labels != -100
    gold = labels[mask]
    pred = predicted[mask]
    positive_labels = list(range(1, len(LABELS)))
    precision, recall, f1, _ = precision_recall_fscore_support(
        gold, pred, labels=positive_labels, average="micro", zero_division=0
    )
    token_accuracy = float((gold == pred).mean()) if len(gold) else 0.0
    return {
        "entity_token_precision": round(float(precision), 4),
        "entity_token_recall": round(float(recall), 4),
        "entity_token_f1": round(float(f1), 4),
        "all_token_accuracy": round(token_accuracy, 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents", type=Path, default=ROOT / "data/processed/aleasebert_v1.0.jsonl")
    parser.add_argument("--annotations", type=Path, default=ROOT / "data/releases/v1.0-source-gold/annotations_train_val.jsonl")
    parser.add_argument("--model", default="nlpaueb/legal-bert-small-uncased")
    parser.add_argument("--output-dir", type=Path, default=ROOT / ".models/legalbert-ner-v1.0")
    parser.add_argument("--results", type=Path, default=ROOT / "experiments/results/legalbert_ner_source_gold_results.json")
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--learning-rate", type=float, default=3e-5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise SystemExit("CUDA is required for this experiment.")
    set_seed(args.seed)
    documents = {row["document_id"]: row for row in load_jsonl(args.documents)}
    annotations = load_jsonl(args.annotations)
    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)
    train_rows, train_stats = encode_split(documents, annotations, tokenizer, "train", args.max_length)
    val_rows, val_stats = encode_split(documents, annotations, tokenizer, "val", args.max_length)
    if not train_rows or not val_rows:
        raise SystemExit("No entity windows were produced.")

    model = AutoModelForTokenClassification.from_pretrained(
        args.model,
        num_labels=len(LABELS),
        id2label=ID2LABEL,
        label2id=LABEL2ID,
        use_kernels=False,
    )
    training_args = TrainingArguments(
        output_dir=str(args.output_dir),
        num_train_epochs=args.epochs,
        learning_rate=args.learning_rate,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size * 2,
        gradient_accumulation_steps=2,
        weight_decay=0.01,
        fp16=True,
        gradient_checkpointing=True,
        eval_strategy="epoch",
        save_strategy="no",
        logging_steps=20,
        report_to="none",
        seed=args.seed,
        data_seed=args.seed,
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=TokenDataset(train_rows),
        eval_dataset=TokenDataset(val_rows),
        compute_metrics=compute_metrics,
    )
    started = time.time()
    train_output = trainer.train()
    evaluation = trainer.evaluate()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))

    result = {
        "experiment_id": "EXP-LEGALBERT-NER-SOURCE-GOLD-001",
        "dataset_version": "v1.0-source-gold",
        "model": args.model,
        "model_licence": "CC BY-SA 4.0",
        "seed": args.seed,
        "train": train_stats,
        "validation": val_stats,
        "hyperparameters": {
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "gradient_accumulation_steps": 2,
            "max_length": args.max_length,
            "learning_rate": args.learning_rate,
            "context_characters": 450,
        },
        "hardware": {
            "platform": platform.platform(),
            "torch": torch.__version__,
            "cuda": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0),
        },
        "runtime_seconds": round(time.time() - started, 2),
        "training_loss": round(float(train_output.training_loss), 6),
        "validation_metrics": {
            key.removeprefix("eval_"): round(float(value), 4)
            for key, value in evaluation.items()
            if key.startswith("eval_") and isinstance(value, (int, float))
        },
        "limitations": [
            "Metrics are token-level on entity-centred validation windows, not document-level exact-span scores.",
            "Source party/property spans are often broader than ClauseCraft-MY target spans.",
            "Only source-equivalent entity labels are represented in this release.",
        ],
    }
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
