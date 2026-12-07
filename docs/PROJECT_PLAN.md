# ClauseCraft-MY Project Plan

This plan contains tasks only. It intentionally does not assign dates or a timeline. The assessed system will focus on Malaysian residential tenancy agreements. Employment agreements, NDAs, and service agreements are future extensions unless the tenancy system is completed and evaluated first.

## 1. Data Tasks

### 1.1 Define the dataset scope

- Fix the primary document type as Malaysian residential tenancy agreements.
- Define supported perspectives: tenant and landlord.
- Define supported input formats: searchable PDF, scanned PDF, and DOCX.
- Define the minimum dataset targets for public lease documents, Malaysian documents, annotated clauses, reviewed clause templates, and generation test cases.
- Decide which data may be redistributed and which data may only be used internally.

### 1.2 Identify and approve data sources

- Review the ALeaseBERT lease-review dataset and record its licence, fields, annotations, and document format.
- Review CUAD for reusable contract-review labels and extraction methods.
- Review ContractNLI for evidence-span design and `Entailment`, `Contradiction`, and `NotMentioned` patterns.
- Review the Material Contracts Corpus or SEC EDGAR for additional public lease examples when permitted.
- Locate Malaysian tenancy templates or agreements that have clear reuse permission.
- Request consent for any agreements supplied by group members, property managers, landlords, tenants, or businesses.
- Create a data-source register containing the source, URL, licence, permitted use, collection method, and access date.
- Exclude sources whose terms prohibit the planned collection or research use.

### 1.3 Establish privacy and governance rules

- Create a contributor consent form for privately supplied agreements.
- Define personally identifiable information that must be removed.
- Remove or replace names, identity numbers, signatures, addresses, bank information, phone numbers, email addresses, and access codes.
- Use consistent placeholders such as `LANDLORD_1`, `TENANT_1`, and `PROPERTY_1`.
- Store raw private documents separately from anonymised research data.
- Limit raw-data access to authorised group members.
- Record every transformation from the original document to the released research record.
- Do not publish a source document unless its licence or contributor consent permits redistribution.

### 1.4 Design the data schema

- Define one document record per agreement.
- Include document ID, source, licence, language, file type, OCR status, template family, and split.
- Define common agreement fields: title, parties, party roles, effective date, duration, governing law, signatures, and referenced schedules.
- Define tenancy fields: property, rent, payment date, security deposit, utility deposit, renewal, rent review, late payment, early termination, notice, repairs, utilities, damage, inspection, subletting, pets, handover, inventory, and dispute resolution.
- Preserve page number, clause number, paragraph number, character offsets, and source text for every annotation.
- Define values for `present`, `missing`, `ambiguous`, `conflicting`, and `not_applicable`.
- Validate the schema using JSON Schema.

### 1.5 Build the document-processing pipeline

- Detect the input file type.
- Extract text from searchable PDFs.
- Extract paragraphs, tables, headers, footers, and lists from DOCX files.
- Apply OCR to scanned PDFs.
- retain page boundaries and layout coordinates.
- Remove repeated headers, footers, and page numbers without deleting contract content.
- Repair line-break hyphenation and obvious OCR errors.
- Preserve monetary values, dates, percentages, defined terms, and clause numbering.
- Extract schedule and appendix content.
- Flag unreadable pages and low-confidence OCR for manual correction.
- Generate a processing report for every document.

### 1.6 Segment and label agreements

- Segment each agreement into title, recitals, definitions, clauses, schedules, and signatures.
- Assign a clause type to each relevant clause.
- Annotate entities and values within each clause.
- Annotate the party affected by each obligation, permission, prohibition, or entitlement.
- Annotate evidence spans for every extracted value and review finding.
- Mark missing clauses at document level rather than inventing evidence spans.
- Annotate ambiguous and conflicting provisions.
- Write an annotation handbook with positive, negative, and difficult examples.
- Pilot the handbook on a small sample and revise unclear definitions.
- Double-annotate a selected portion of the corpus.
- Resolve disagreements through adjudication.
- Calculate inter-annotator agreement for clause labels and entities.

### 1.7 Build the controlled clause library

- Create reviewed clauses for the supported tenancy topics.
- Store a stable clause ID, version, topic, jurisdiction, perspective, text template, variables, dependencies, conflicts, source, and approval status.
- Identify mandatory and optional variables for each clause.
- Define which clauses can appear together.
- Define conflicts such as fixed-term no-termination language versus early-termination language.
- Define fallback clauses for missing user choices.
- Store plain-language explanations separately from contractual wording.
- Version every approved change to a clause.
- Require human approval before a clause is marked usable for generation.

### 1.8 Prepare training, validation, and test data

- Group agreements by original template family.
- Keep documents derived from the same template in the same split.
- Prevent duplicate agreements or amended versions from crossing splits.
- Balance important clause types where possible.
- Preserve a Malaysian-only held-out test set.
- Prepare manually written term sheets for generation evaluation.
- Include ordinary cases and difficult cases with missing, contradictory, or unusual terms.
- Freeze the final test set before model comparison.

## 2. Model and System Tasks

### 2.1 Implement baselines

- Implement regex and dictionary extraction for dates, money, durations, party names, and clause numbers.
- Implement a traditional clause classifier using TF-IDF and logistic regression or support vector machines.
- Implement a fixed-template tenancy generator.
- Implement a prompt-only LLM generator using the same term-sheet inputs as the proposed system.
- Implement a generic contract summary baseline.
- Ensure every baseline has reproducible inputs, configuration, and outputs.

### 2.2 Develop the extraction models

- Train or fine-tune a legal named-entity recognition model for tenancy entities.
- Train a clause-type classifier.
- Develop extraction for tables and schedules.
- Normalize dates, money, percentages, and durations.
- Link extracted values to the correct party and clause.
- Return `Not found` instead of guessing when evidence is unavailable.
- Produce confidence scores and exact evidence spans.
- Handle clauses that contain multiple values or exceptions.

### 2.3 Develop semantic clause retrieval

- Convert approved clauses and user requirements into embeddings.
- Index approved clauses by agreement type, jurisdiction, topic, perspective, and approval status.
- Retrieve candidate clauses for each requested term.
- Re-rank candidates using metadata and semantic similarity.
- Prevent unapproved or wrong-jurisdiction clauses from entering generation.
- Preserve the source and version of every selected clause.
- Return alternatives when more than one approved position is available.

### 2.4 Develop the contract rule engine

- Convert the user's questionnaire into a validated term-sheet record.
- Detect missing required inputs.
- Ask targeted follow-up questions.
- Apply dependencies between terms and clauses.
- Detect incompatible user choices.
- Select required and optional clauses.
- Insert variables without changing their values.
- Create definitions, numbering, schedules, and signature blocks.
- Detect unresolved placeholders and missing referenced schedules.
- Record every rule triggered during generation.

### 2.5 Add constrained LLM language editing

- Restrict the LLM to grammar, readability, and terminology consistency.
- Mask party names, dates, amounts, percentages, defined terms, and other protected values before editing.
- Prohibit the model from adding legal rights or obligations not present in the selected clauses.
- Generate a redline between the approved clause and the edited clause.
- Detect changes to modal words such as `shall`, `must`, `may`, and `must not`.
- Detect added or removed conditions, exceptions, negation, obligations, and time limits.
- Reject or escalate edits that change contractual meaning.
- Store the model, prompt, parameters, and output for audit purposes.

### 2.6 Build the closed-loop verification process

- Reprocess every generated agreement as though it were an uploaded agreement.
- Re-extract all requested terms.
- Compare extracted values with the original term sheet.
- Detect missing terms, changed values, duplicated clauses, and contradictions.
- Verify that every generated clause has an approved source and version.
- Block export when mandatory checks fail.
- Require human review for unresolved warnings.
- Produce a machine-readable verification report.

### 2.7 Develop party-specific review playbooks

- Create separate landlord and tenant playbooks.
- Define red, amber, green, grey, and informational findings.
- Define the criteria and evidence required for each finding.
- Distinguish a missing clause from an unfavourable clause.
- Generate bounded discussion guidance such as `ask for clarification` or `consider professional review`.
- Avoid unsupported claims that a clause is legal, illegal, safe, or enforceable.
- Attach the triggering playbook rule and exact source clause to every finding.
- Version all playbook rules.

### 2.8 Build the application interface

- Build a structured term-sheet questionnaire.
- Build document upload for PDF and DOCX.
- Allow the user to choose tenant or landlord perspective.
- Display extracted fields and confidence scores.
- Display generated clauses with their approved sources.
- Display red, amber, green, grey, and informational findings.
- Allow users to open the exact page or clause supporting a finding.
- Display redlines for LLM-edited text.
- Require explicit approval before final export.
- Export DOCX, PDF, JSON, and a review report.

### 2.9 Build the API and integration layer

- Define REST endpoints for upload, analysis, generation, review, approval, and export.
- Document the API with OpenAPI.
- Validate all requests and responses against JSON Schema.
- Implement asynchronous job status for long document processing.
- Implement completion and failure webhooks.
- Include stable document, clause, finding, and analysis IDs.
- Build one demonstration integration with a mock property-management or e-signature workflow.
- Prevent unapproved contracts from being passed to a signing step.

### 2.10 Implement security, logging, and reproducibility

- Avoid sending private contracts to external services without explicit approval.
- Remove confidential data from logs.
- Encrypt or restrict private document storage.
- Store model versions, prompt versions, clause versions, and playbook versions.
- Create deterministic seeds where applicable.
- Store experiment configurations and results.
- Add an audit log for generation, edits, review findings, approvals, and exports.

## 3. Testing and Evaluation Tasks

### 3.1 Test the data pipeline

- Test searchable PDFs, scanned PDFs, DOCX files, tables, schedules, and signature pages.
- Test missing pages, corrupted files, low-quality scans, unusual fonts, and rotated pages.
- Confirm that page and character offsets remain valid after cleaning.
- Confirm that anonymisation removes all targeted personal information.
- Confirm that duplicate and template-family detection works.

### 3.2 Evaluate extraction and classification

- Calculate precision, recall, and F1 for each entity and clause label.
- Report micro, macro, exact-span, and partial-span scores.
- Measure normalization accuracy for dates, amounts, and durations.
- Evaluate evidence-location accuracy.
- Produce confusion matrices and error categories.
- Compare the proposed models with regex and traditional machine-learning baselines.

### 3.3 Evaluate generation

- Compare fixed-template, prompt-only LLM, and proposed hybrid generation.
- Measure requested-term inclusion accuracy.
- Measure incorrect date, amount, duration, and party rates.
- Measure missing-clause, contradiction, and unresolved-placeholder rates.
- Measure clause-source traceability.
- Measure whether LLM polishing preserves contractual meaning.
- Have reviewers score completeness, readability, consistency, and usefulness.

### 3.4 Evaluate review findings

- Calculate precision, recall, and F1 for red, amber, green, grey, and informational findings.
- Measure false positive and false negative rates.
- Evaluate landlord and tenant perspectives separately.
- Verify that each finding points to the correct evidence.
- Evaluate the accuracy of `Not found` and ambiguity detection.
- Check whether suggested discussion points match the triggering rule.

### 3.5 Test closed-loop verification

- Deliberately change dates, amounts, parties, and notice periods in generated drafts.
- Remove required clauses and schedules.
- Insert contradictory clauses.
- Introduce LLM edits that change negation or obligations.
- Confirm that the verification process detects each injected defect.
- Record defects that escape detection and update the error analysis.

### 3.6 Test the software

- Write unit tests for parsers, normalizers, rules, clause selection, and exports.
- Write integration tests for the full upload and generation workflows.
- Validate API requests, responses, authentication, error handling, and webhooks.
- Test simultaneous jobs and large files.
- Test role-based access to private documents.
- Test that failed checks prevent approval and signature handoff.
- Run regression tests after every model, clause-library, or playbook change.

### 3.7 Conduct usability and human evaluation

- Prepare representative landlord and tenant tasks.
- Ask evaluators to locate key terms with and without the system.
- Measure completion time, correctness, and perceived usefulness.
- Collect ratings for clarity, trust, evidence traceability, and ease of correction.
- Ask users whether a finding helped them identify a discussion point.
- Record qualitative feedback and recurring confusion.

### 3.8 Complete error and limitation analysis

- Categorize OCR, extraction, classification, retrieval, generation, and rule errors.
- Examine performance differences between public leases and Malaysian agreements.
- Identify labels with insufficient training examples.
- Document cases requiring professional legal interpretation.
- Document privacy, licensing, generalisation, and dataset-size limitations.
- Avoid claiming legal validity or professional-equivalent performance.

## 4. Report Tasks

### 4.1 Front matter

- Prepare the cover page with the required university, school, project, student, ID, and submission information.
- Generate the table of contents.
- Generate the list of figures and list of tables where applicable.
- Check that the report is 17–25 pages excluding appendices.
- Apply 1.5 line spacing and the required citation style consistently.

### 4.2 Chapter 1: Introduction

- Explain the difficulty of reading and drafting tenancy agreements.
- Describe the risks of missing terms, conflicting clauses, and uncontrolled LLM generation.
- State the Malaysian and closed-loop research gaps cautiously.
- Write the problem statement.
- State the aim, objectives, research questions, and scope.
- Define excluded features and legal-advice limitations.

### 4.3 Chapter 2: Literature Review

- Review legal document information extraction.
- Review contract clause classification and retrieval.
- Review legal and contract summarisation.
- Review clause recommendation and AI-assisted drafting.
- Review CUAD, ContractNLI, LEDGAR, ALeaseBERT, ClauseRec, ACORD, and related work.
- Review evidence grounding, hallucination, semantic preservation, and human oversight.
- Compare datasets, methods, metrics, strengths, and limitations.
- Use at least ten relevant conference or journal references.
- End with the precise research gap addressed by ClauseCraft-MY.

### 4.4 Chapter 3: NLP Application

- Present the end-to-end architecture.
- Explain the dataset and annotation process.
- Describe preprocessing and privacy controls.
- Explain baselines, extraction models, retrieval, rule engine, LLM constraints, and verification.
- Describe landlord and tenant playbooks.
- Document the UI, API, exports, and integration demonstration.
- Include important algorithms, schemas, and selected code excerpts.
- Explain reproducibility and audit logging.

### 4.5 Chapter 4: Results, Analysis, and Discussion

- Present data statistics and annotation agreement.
- Present extraction and clause-classification results.
- Present the three-way generation comparison.
- Present closed-loop detection results.
- Present review-finding and evidence accuracy.
- Present usability results.
- Discuss whether each research question is answered.
- Analyse failure cases instead of reporting only averages.
- Compare findings with previous research.
- Discuss practical value and limitations.

### 4.6 Chapter 5: Conclusion

- Summarise the problem, method, and main results.
- State the contributions supported by evidence.
- Avoid claiming that the system replaces legal professionals.
- Describe future extensions to employment, NDA, and service agreements.
- Identify improvements to data coverage, multilingual support, and professional validation.

### 4.7 References and appendices

- Format all references consistently in IEEE or APA style.
- Verify every citation against the original source.
- Include annotation guidelines, schemas, consent materials, additional results, and key code in appendices.
- Include dataset and licence information.
- Include API examples and model configuration where useful.
- Proofread grammar, terminology, figure numbering, tables, and cross-references.
- Ensure the group writes and verifies the submitted text in accordance with the coursework academic-integrity policy.

## 5. Slides and Demonstration Tasks

### 5.1 Prepare the slide structure

- Create a title and team slide.
- Explain the problem and target users.
- Present the research gap.
- State the aim, objectives, and research questions.
- Summarise related work and datasets.
- Present the system architecture.
- Explain the controlled generation workflow.
- Explain party-specific review and evidence linking.
- Present dataset statistics and evaluation design.
- Present the most important quantitative results.
- Present one or two clear failure cases and limitations.
- End with contributions, conclusion, and future work.

### 5.2 Prepare the live demonstration

- Prepare a clean tenancy term sheet.
- Generate a draft agreement.
- Show the selected clause sources.
- Show the constrained LLM redline.
- Show the closed-loop comparison against the original term sheet.
- Upload an existing tenancy agreement.
- Switch between tenant and landlord perspectives.
- Show positive, concerning, ambiguous, and missing findings.
- Open the source evidence for a finding.
- Export the agreement and JSON review output.
- Demonstrate the API or external software handoff.
- Prepare offline example outputs in case the live system fails.

### 5.3 Prepare the recorded demonstration

- Keep the recorded demo within the assignment's required duration.
- Show input, processing, output, evidence, and practical use.
- Avoid spending excessive time on setup or code installation.
- Use readable zoom levels and clear narration.
- Show at least one generated agreement and one review finding.
- Verify audio, screen readability, and file playback before submission.

### 5.4 Prepare for questions

- Assign team members to data, NLP models, system implementation, evaluation, and limitations.
- Prepare answers about novelty, dataset licences, privacy, hallucination, and legal-advice boundaries.
- Prepare justification for the selected models and metrics.
- Prepare a concise explanation of why the proposed method is better than a prompt-only LLM.
- Ensure every member can explain the complete system at a high level.

