# ClauseCraft-MY Research Paper Brief

## Purpose

Use this brief as shared project context when planning the coursework report as a research-style paper. It summarizes the assessed scope, rubric requirements, current implementation, and writing rules. The group must verify every fact against the repository and primary sources before submission.

## Coursework requirements

- Group project worth 40 course marks: report 25, oral presentation 10, recorded video demo 5.
- Report length 17–25 pages, excluding appendices.
- Report PDF, 1.5 line spacing.
- Required report components: cover page with university logo, school, project title, student names and IDs, submission date; table of contents; lists of figures/tables where applicable; five chapters; references in IEEE or APA style; appendices.
- Chapters: (1) Introduction with motivation, problem, aim/objectives and scope; (2) Literature Review with at least 10 relevant journal or conference references; (3) NLP Application, conceptual architecture and necessary code; (4) Results, Analysis and Discussion; (5) Conclusion.
- Oral presentation and demo: 15–20 minutes according to the task description. The submission table separately says 15 minutes, so confirm the expected duration with the lecturer.
- Recorded demo: 2–3 minutes, showing the user workflow from input to output, application functionality, architecture and practical use.

## Project identity and research framing

**Working title:** ClauseCraft-MY: Evidence-Linked Review and Closed-Loop Generation of Malaysian Tenancy Agreements.

**Problem:** Tenancy agreements distribute important terms across clauses, schedules and tables. Users may miss unclear obligations, absent terms or conflicting values. Fluent generated text can also drift from the user's requested terms.

**Defensible gap:** Legal NLP research covers extraction, classification, retrieval, summarisation, risk review and drafting. The project investigates how controlled clause assembly, constrained language editing, re-extraction and evidence-linked party-specific review can be connected in one tenancy workflow. Public lease data are not a substitute for a manually adjudicated Malaysian residential-tenancy corpus. Phrase the gap cautiously and cite verified research.

**Research questions**

1. Does retrieval-based clause assembly with constrained LLM editing improve completeness and internal consistency compared with fixed-template and prompt-only generation?
2. Does re-extracting generated terms and comparing them with the input detect deviations from requested terms?
3. Does evidence-linked, party-specific review improve traceability and relevance compared with a generic contract summary?

Use the questions as originally proposed only if the group has evidence to answer them. The current project cannot claim measured improvement in human-rated review relevance because adjudicated review labels and a user study are absent.

## Current implemented scope

- Main research scope: Malaysian residential tenancy agreement generation and review, with tenant and landlord views.
- The application accepts text PDFs, scanned PDFs via English OCR, DOCX and UTF-8 TXT. It includes experimental review profiles for commercial tenancy, employment, services, supply agreements, NDAs, sale and purchase, and general documents.
- Generation is implemented for Malaysian residential tenancy. Do not describe the other document profiles as validated or fully supported generation types.
- Review results can include discussion flags, positive points, missing terms, located terms and source evidence. The newer non-residential profiles use experimental English rules.
- The application exposes an API and JSON export. State exact capabilities using current code and API documentation.
- This is a decision-support prototype. It does not determine legal enforceability or replace a qualified lawyer.

## Research-paper structure mapped to coursework chapters

1. **Introduction** — context, motivation, problem statement, aim, objectives, research questions, scope, contributions.
2. **Literature Review** — legal information extraction, clause classification, legal summarisation, contract datasets, retrieval and drafting, hallucination/semantic preservation, evidence grounding and human oversight. Compare methods and datasets, then state the precise gap.
3. **System and Methodology** — design, data sources and licences, preprocessing, annotation provenance, splits, baselines, models/rules, retrieval and generation pipeline, safeguards, interface/API, experimental setup and metrics. Include a clear architecture figure and selected pseudocode or short code excerpts.
4. **Results and Discussion** — data profile, model comparisons, generation checks, source-grounded findings, error analysis, research-question answers, domain shift, validity limitations and practical implications.
5. **Conclusion** — evidence-supported contribution, limits and concrete future research.

This format adds research-paper elements while preserving every required coursework section. Use a structured abstract and keywords only if space allows. Keep the total body within the required page count.

## Recommended quality checks

- Include 10 or more primary journal/conference references and verify each one at its original publisher or proceedings page. Do not count blogs, product pages or dataset landing pages as scholarly references unless the rubric's interpretation is confirmed.
- Compare prior work by task, data, method, evaluation and limitation. Avoid a paper-by-paper list without synthesis.
- Keep the distinction between development/synthetic and source-gold results visible in every table and discussion.
- Report dataset provenance, licences, annotation source and split method. Do not imply imported labels were independently adjudicated.
- Report negative or weak results and their implications. Do not cherry-pick the synthetic results.
- Define all metrics and denominators. Label token-level and span-level scores separately.
- Separate software tests from NLP effectiveness evidence and legal validation.
- Use one citation style consistently and ensure all in-text citations appear in the reference list.
- Add reproducibility information such as code commit, dataset version, configuration and run commands.
- Check page count, 1.5 spacing, figure/table numbering, accessibility/readability, spelling and PDF rendering.

## Academic integrity and AI use

The assignment brief in `docs/assigment description.docx` explicitly prohibits submitting AI-generated materials, including copied or paraphrased generated text. The group must ask the lecturer what AI assistance is permitted before using external AI tools to draft assessed content. Treat AI as a planning or critique aid only if the lecturer permits it. Students must write the report themselves, verify claims and citations, disclose AI assistance when required, and never present generated text, invented sources, data or results as their own work.

## Repository sources of truth

- `docs/AI_PROJECT_BRIEF.md` — scope, problem, research questions, architecture and intended users.
- `docs/model/ARCHITECTURE.md` — implemented model/system architecture.
- `docs/model/EVALUATION_REPORT.md` — synthetic development evaluation and engineering results.
- `docs/model/SOURCE_GOLD_EVALUATION.md` — public-source benchmark results and limitations.
- `docs/model/MULTI_DOCUMENT_REVIEW.md` — implemented document review profiles and limits.
- `docs/data/dataset_datasheet.md`, `docs/data/processing_report.md`, `docs/data/annotation_quality_report.md` — provenance and dataset limitations.
- `docs/PROJECT_PLAN.md` — report, slides and demo checklist.
- `docs/assigment description.docx` — official brief and rubric. In case of conflict, follow the official coursework instructions and ask the lecturer to resolve ambiguity.
