"""Find exact duplicates, near duplicates and template families across processed JSONL files.

Method
  1. Exact duplicates: identical clean_text (SHA-256).
  2. Similarity: each document becomes a set of word 5-grams ("shingles") after lowercasing and
     replacing every number with '#', so the same template filled with different names, amounts
     or dates still matches. Similarity is the Jaccard index estimated with a bottom-k sketch.
  3. Near duplicate: similarity >= --dup-threshold (default 0.90).
     Template family: documents linked by similarity >= --family-threshold (default 0.50).
     Every document gets a template_family ID; a document with no close match is a family of one.
  4. duplicate_of points to the smallest document_id in its near-duplicate group.
     Nothing is deleted.
  5. Manual links in data/manifests/manual_family_links.csv join documents that text similarity
     cannot see, for example two different English translations of the same agreement.

Outputs
  - Fills template_family and duplicate_of in each input JSONL (rewritten in place; text is untouched).
  - Updates the same two columns in data/manifests/documents.csv.
  - data/manifests/duplicates.csv           one row per document (committed, small)
  - data/processed/similar_pairs.csv        every pair with similarity >= --report-threshold, with the
                                            opening text of both documents, for review (always written)
  - Prints the similarity of the related documents recorded in data/manifests/document_review.csv,
    so the thresholds can be checked against pairs a person already identified.

Usage
  python scripts/find_duplicates.py data/processed/aleasebert_v0.2.jsonl data/processed/cuad_pdf_v0.2.jsonl
"""
import argparse
import csv
import hashlib
import heapq
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHINGLE = 5
SKETCH = 512
WORD_RE = re.compile(r"[a-z]+|\d[\d,.]*")


def shingle_hashes(text):
    words = ["#" if w[0].isdigit() else w for w in WORD_RE.findall(text.lower())]
    hashes = set()
    for i in range(max(1, len(words) - SHINGLE + 1)):
        gram = " ".join(words[i:i + SHINGLE]).encode("utf-8")
        hashes.add(int.from_bytes(hashlib.blake2b(gram, digest_size=8).digest(), "big"))
    return hashes


def sketch(hashes):
    return frozenset(heapq.nsmallest(SKETCH, hashes))


def jaccard(a, b):
    """Bottom-k estimate of Jaccard similarity; exact when both sets are smaller than the sketch."""
    union_k = heapq.nsmallest(SKETCH, a | b)
    if not union_k:
        return 0.0
    both = sum(1 for h in union_k if h in a and h in b)
    return both / len(union_k)


class UnionFind:
    def __init__(self, items):
        self.parent = {i: i for i in items}

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if rb < ra:
                ra, rb = rb, ra
            self.parent[rb] = ra


def load(paths):
    docs = {}
    for p in paths:
        for line in open(p, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                docs[r["document_id"]] = (Path(p), r)
    return docs


def known_pairs():
    path = ROOT / "data" / "manifests" / "document_review.csv"
    pairs = set()
    if path.exists():
        for row in csv.DictReader(open(path, encoding="utf-8")):
            for other in filter(None, (row.get("related_documents") or "").split(";")):
                pairs.add(tuple(sorted((row["document_id"], other.strip()))))
    return sorted(pairs)


def manual_links():
    path = ROOT / "data" / "manifests" / "manual_family_links.csv"
    if not path.exists():
        return []
    return [(r["document_a"], r["document_b"], r["reason"]) for r in csv.DictReader(open(path, encoding="utf-8"))]


def opening(record, n=120):
    return " | ".join(record["clean_text"][:n].split("\n"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl", nargs="+")
    ap.add_argument("--dup-threshold", type=float, default=0.90)
    ap.add_argument("--family-threshold", type=float, default=0.30)
    ap.add_argument("--report-threshold", type=float, default=0.30)
    ap.add_argument("--no-write", action="store_true",
                    help="do not change the JSONL files or manifests (similar_pairs.csv is still written)")
    args = ap.parse_args()

    docs = load(args.jsonl)
    ids = sorted(docs)
    print(f"Loaded {len(ids)} documents")

    text_hash = {d: hashlib.sha256(docs[d][1]["clean_text"].encode("utf-8")).hexdigest() for d in ids}
    sketches = {d: sketch(shingle_hashes(docs[d][1]["clean_text"])) for d in ids}

    sim = {}
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            s = 1.0 if text_hash[a] == text_hash[b] else jaccard(sketches[a], sketches[b])
            if s >= args.report_threshold:
                sim[(a, b)] = s

    fam_uf, dup_uf = UnionFind(ids), UnionFind(ids)
    for (a, b), s in sim.items():
        if s >= args.family_threshold:
            fam_uf.union(a, b)
        if s >= args.dup_threshold:
            dup_uf.union(a, b)
    links = [(a, b, why) for a, b, why in manual_links() if a in docs and b in docs]
    for a, b, _ in links:
        fam_uf.union(a, b)

    roots = sorted({fam_uf.find(d) for d in ids})
    fam_id = {r: f"FAM-{i:04d}" for i, r in enumerate(roots, 1)}
    members = defaultdict(list)
    for d in ids:
        members[fam_uf.find(d)].append(d)

    best = {d: (0.0, "") for d in ids}
    for (a, b), s in sim.items():
        if s > best[a][0]:
            best[a] = (s, b)
        if s > best[b][0]:
            best[b] = (s, a)

    result = {}
    for d in ids:
        root_dup = dup_uf.find(d)
        result[d] = {
            "template_family": fam_id[fam_uf.find(d)],
            "duplicate_of": None if root_dup == d else root_dup,
            "family_size": len(members[fam_uf.find(d)]),
            "max_similarity": round(best[d][0], 3),
            "most_similar_document": best[d][1],
            "exact_duplicate": any(text_hash[d] == text_hash[o] for o in ids if o != d),
        }

    multi = [m for m in members.values() if len(m) > 1]
    n_dup = sum(1 for d in ids if result[d]["duplicate_of"])
    n_exact = sum(1 for d in ids if result[d]["exact_duplicate"])
    print(f"Pairs with similarity >= {args.report_threshold}: {len(sim)}")
    print(f"Documents in an exact-duplicate pair: {n_exact}")
    print(f"Documents marked duplicate_of (>= {args.dup_threshold}): {n_dup}")
    print(f"Template families with more than one document (>= {args.family_threshold}): {len(multi)}, "
          f"covering {sum(len(m) for m in multi)} documents; largest has {max((len(m) for m in multi), default=0)}")
    print(f"Total template families: {len(roots)}")

    checks = known_pairs()
    if checks:
        print("\nRelated documents recorded in document_review.csv:")
        for a, b in checks:
            if a in docs and b in docs:
                s = sim.get((a, b), sim.get((b, a)))
                s = s if s is not None else jaccard(sketches[a], sketches[b])
                same = result[a]["template_family"] == result[b]["template_family"]
                print(f"  {a} ~ {b}: similarity {s:.2f}, same family: {'yes' if same else 'NO'}")

    if links:
        print(f"\nManual family links applied: {len(links)}")
        for a, b, why in links:
            print(f"  {a} + {b}: {why}")

    pairs_path = ROOT / "data" / "processed" / "similar_pairs.csv"
    pairs_path.parent.mkdir(parents=True, exist_ok=True)
    with open(pairs_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["document_a", "document_b", "similarity", "same_family", "near_duplicate",
                    "file_a", "file_b", "opening_a", "opening_b"])
        for (a, b), s in sorted(sim.items(), key=lambda x: -x[1]):
            w.writerow([a, b, f"{s:.3f}", result[a]["template_family"] == result[b]["template_family"],
                        s >= args.dup_threshold, docs[a][1]["source_filename"], docs[b][1]["source_filename"],
                        opening(docs[a][1]), opening(docs[b][1])])
    print(f"\nWrote {pairs_path} (for review)")

    if args.no_write:
        print("--no-write: JSONL files and manifests not changed")
        return

    dup_path = ROOT / "data" / "manifests" / "duplicates.csv"
    with open(dup_path, "w", newline="", encoding="utf-8") as f:
        fields = ["document_id", "template_family", "duplicate_of", "family_size", "max_similarity",
                  "most_similar_document", "exact_duplicate"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for d in ids:
            w.writerow({"document_id": d, **{k: ("" if v is None else v) for k, v in result[d].items()}})

    by_file = defaultdict(list)
    for d in ids:
        by_file[docs[d][0]].append(d)
    for path in by_file:
        lines = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            for r in lines:
                r["template_family"] = result[r["document_id"]]["template_family"]
                r["duplicate_of"] = result[r["document_id"]]["duplicate_of"]
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    man = ROOT / "data" / "manifests" / "documents.csv"
    rows = list(csv.DictReader(open(man, newline="", encoding="utf-8")))
    fields = list(rows[0].keys()) if rows else []
    for row in rows:
        if row["document_id"] in result:
            row["template_family"] = result[row["document_id"]]["template_family"]
            row["duplicate_of"] = result[row["document_id"]]["duplicate_of"] or ""
    with open(man, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    print(f"Wrote {dup_path}")
    print("Updated template_family and duplicate_of in the JSONL files and data/manifests/documents.csv")


if __name__ == "__main__":
    main()
