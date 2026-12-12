# Annotation Quality Report

Release: **v1.0-source-gold**  
Schema and handbook: **1.0**

## Automated validation

- 179 ALeaseBERT documents contain source annotations.
- All source spans were mapped to processing v1.0 `clean_text`; **0 spans were unmapped**.
- After document review and duplicate exclusion, 142 source-annotated agreements enter the release.
- Every released annotation passes `schemas/annotation.schema.json`.
- Every entity's `source_text` equals `clean_text[start_char:end_char]`.
- Every clause-label key exists in the corresponding processed document.
- Template-family overlap is **0** for train/validation and train+validation/test.
- Release split: 99 train, 21 validation and 22 protected test documents.

## Label coverage

The release contains 1,107 mapped entity spans across seven supported source-equivalent
labels and 676 mapped clause topics across nine labels. Exact counts by split are stored in
`data/releases/v1.0-source-gold/label_frequencies.json`.

Only direct mappings are included. In particular, source annotations do not establish
Malaysian residential missing terms, party-specific risk findings or the complete relation
schema. Unassessed labels use `not_annotated`, which evaluation code excludes from
`Not found` accuracy.

## Human agreement and adjudication

Inter-annotator agreement cannot truthfully be reported for imported ALeaseBERT labels:
ClauseCraft-MY team members did not independently create them. Their provenance is
`source_import` / `source_gold`.

The manual annotation queue contains 128 eligible agreements without source annotations.
Two human annotators must independently label a pilot and an agreed main-corpus subset
before the project can report entity-span agreement, clause-label agreement, relation
agreement or adjudicated Malaysian tenancy findings. The required procedure is defined in
`docs/data/annotation_handbook.md`.

## Known source-label limitations

- Party and property source spans are often broad, sometimes including addresses or
  descriptive text. This strongly lowers exact-span extraction scores.
- The source corpus is predominantly mixed-jurisdiction commercial leases.
- ALeaseBERT red-flag categories are not equivalent to legal risk judgements for Malaysian
  residential tenancies.
- Absence of a source annotation is not evidence that a contractual topic is missing.

