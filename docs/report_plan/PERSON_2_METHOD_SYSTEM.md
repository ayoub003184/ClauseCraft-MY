# Person 2 — Data, Methodology and NLP Application

## Ownership

Lead Chapter 3, the research method and system description. Coordinate with Person 1 on accurate literature-to-method links and Person 3 on reproducible evaluation details.

## Tasks

- Describe the end-to-end architecture, with a readable figure for ingestion/OCR, text and page handling, extraction/classification, retrieval/rules, review, generation/verification, API and UI.
- Describe the dataset sources, inclusion/exclusion, permissions/licences, processing, schema, labels, document-family split and release. Distinguish ALeaseBERT source annotations from annotations made by the team.
- Describe OCR and text preprocessing and their limits. Avoid implying that OCR output is error-free.
- Explain each baseline and proposed approach, task-specific input/output and why its metrics are appropriate.
- Describe generation as currently implemented for Malaysian residential tenancy. Explain fixed-template and prompt-only comparisons only as configured in the evaluation artifacts.
- Explain closed-loop verification, evidence spans, term matching, injected-defect testing and safeguards.
- Describe how multi-document review profiles work. Clearly label non-residential rule-based profiles experimental and English-only.
- Document software/hardware environment, package/model versions, data version, seeds, configuration and experiment commands where recoverable.
- Select short code excerpts or pseudocode that clarify the research method. Put long code and schemas in appendices or link the repository.
- Explain privacy, licence, academic integrity and legal decision-support boundaries.

## Deliverables to the shared report

- Chapter 3 draft with architecture figure, method tables and reproducibility notes.
- Dataset/provenance table and model/baseline comparison table.
- A list of implementation facts verified against source code and documentation.
- Appendix candidates such as schemas, annotation instructions and API sample.

## Acceptance checks

- Architecture figure matches the code; no planned component is presented as implemented unless verified.
- Data provenance, licences, split logic and label origin are explicit.
- Training/evaluation splits and denominators are not conflated.
- Software tests are not presented as NLP accuracy or legal validation.
- Tables use consistent task names, model names and versions with Chapters 4–5.
- Report stays within 17–25 pages before appendices. Use appendices for detail that is valuable but not necessary to the main argument.
- Follow coursework guidance on AI use. Do not submit AI-generated assessed text if prohibited.
