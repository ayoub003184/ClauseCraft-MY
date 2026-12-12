# ClauseCraft-MY Dataset Datasheet

## Release identity

- Dataset release: `v1.0-source-gold`
- Processing version: `v1.0`
- Annotation schema: `1.0`
- Annotation handbook: `1.0`
- Split method: template-family safe, deterministic seed 42

## Intended use

This release supports reproducible development of legal-document extraction and clause
classification components. It also provides annotation-ready agreements for later manual
Malaysian residential tenancy annotation. It is not a statement of Malaysian law and must
not be used as an autonomous legal adviser.

## Composition

The processing corpus contains 335 ALeaseBERT lease documents. Review and deduplication
identify 270 annotation candidates. Among those, 142 have public ALeaseBERT source
annotations that can be converted conservatively into a subset of ClauseCraft-MY labels.
The other 128 candidates are published as a manual annotation queue.

Raw and processed contract text is not committed. Reproduce it with
`scripts/download_data.py` and `scripts/extract_aleasebert.py`. The release contains stable
IDs, annotations, split manifests, frequencies and provenance.

## Source and licence

ALeaseBERT is distributed by the University of Amsterdam under CC BY-NC 4.0. It contains
mixed-jurisdiction leases, primarily SEC-derived commercial agreements, plus some English
translations. Users must retain attribution and observe the non-commercial licence.

## Labels and provenance

Only direct mappings from ALeaseBERT entities/red flags are imported. Every imported span
was remapped to frozen `clean_text`; processing v1.0 reports zero unmapped source spans.
Unsupported labels are omitted. An absent label is `not_annotated`, never automatically
treated as a genuinely missing contractual term.

The source-gold release does not provide completed manual relations, party-specific review
findings, Malaysian-law judgements or inter-annotator agreement. Those require human
annotation and adjudication using `annotation_handbook.md`.

## Splits and leakage control

The builder groups documents by `template_family` and assigns whole groups to train,
validation or protected test splits. Exact/near duplicates excluded by the candidate
manifest do not enter the release. Test IDs are committed; test gold is written only to an
ignored private file when `--include-test-gold` is used.

## Known limitations

- The public gold documents are not a representative Malaysian residential corpus.
- Commercial leases are overrepresented.
- Source labels cover only a subset of ClauseCraft-MY entities and topics.
- Some source annotation errors may remain despite offset and schema validation.
- Documents without reliable top-level clause boundaries are harder to use for clause
  classification.
- English is the only supported language in this release.
- The release cannot supply human legal review or annotation agreement measurements.

## Reproduction

```powershell
python scripts/download_data.py --source SRC-ALB
python scripts/extract_aleasebert.py --version v1.0
python scripts/validate_documents.py data/processed/aleasebert_v1.0.jsonl
python scripts/build_dataset_release.py --include-test-gold
```

The committed train/validation annotations can be rebuilt without accessing the protected
test labels by omitting `--include-test-gold`.

