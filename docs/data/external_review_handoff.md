# External Annotation and Legal Review Handoff

All reproducible automated processing, source-label conversion and model experiments are
complete. The files in `data/review/` isolate the remaining evidence that must come from
independent people.

## Double-annotation pilot

`annotation_pilot_assignments.csv` contains 20 documents from distinct template families.
Both `ANNOTATOR_A` and `ANNOTATOR_B` must independently annotate every document using
handbook version 1.0. They must not see each other's labels until export is frozen.

After export:

1. Validate every span against processing v1.0 `clean_text`.
2. Calculate exact and overlap entity agreement, clause-label F1 and relation agreement.
3. Copy disagreements into `adjudication_log.csv`.
4. A named reviewer records the final value and reason.
5. Revise the handbook if a rule, rather than an annotator error, caused disagreement.

AI-generated duplicate annotations must not be reported as independent human agreement.

## Malaysian legal-expert review

`legal_expert_generation_review.csv` contains the eight frozen generation cases. A
qualified reviewer records credentials, 1–5 ratings, unsafe/unsupported claims and material
issues. Blank cells are intentional: filling them requires an identifiable external
reviewer, not an automated model.

The final report may state that the packages are prepared. It may state that human review
is complete only after the completed files identify reviewers and contain their judgements.
Human rating records use the format documented in `experiments/human_eval_rubric.json`.
After independent evaluators complete the rubric, summarize the entered scores with
`python experiments/summarize_human_eval.py experiments/human_eval_rubric.json`.
The summarizer reports the number of ratings, mean, standard deviation and score counts
per system and criterion. It returns `not_evaluated` while no ratings have been collected.

## Permissioned Malaysian agreements

The source audit identified public Malaysian examples, but no explicit redistribution and
annotation licence. Written permission must come from the copyright holder. User or project
owner permission cannot replace third-party permission. Until then, the files remain
reference candidates and are not committed as training gold.
