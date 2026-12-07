# Team 2: Model and System

## Team Objective

Team 2 owns the NLP models and the end-to-end application logic. The team must build extraction and clause-classification baselines, develop party-specific review, retrieve approved clauses, generate agreements from structured terms, constrain LLM editing, verify generated drafts, and evaluate the complete system.

Both members can begin before Team 1 finishes by using public datasets, small mock JSONL records, and synthetic test fixtures that match the agreed schemas. Final training and evaluation must use Team 1's versioned train, validation, and hidden test releases.

## Member 1: Information Extraction and Agreement Review

Member 1 is the primary owner of understanding uploaded agreements and producing evidence-linked tenant or landlord findings.

### Create development fixtures

- Agree with Team 1 on the document and annotation schemas.
- Create small mock JSONL records with the same fields and IDs.
- Create public or synthetic agreement fixtures for unit tests.
- Do not treat mock data as final evaluation data.
- Update fixtures when Team 1 publishes an approved schema version.

### Implement extraction baselines

- Write regular expressions for dates, amounts, percentages, durations, and clause numbers.
- Create dictionaries or heading rules for common tenancy sections.
- Implement a TF-IDF plus logistic-regression or support-vector-machine clause classifier.
- Store baseline predictions using the same output schema as the proposed model.
- Record baseline configuration and results reproducibly.

### Develop named-entity and value extraction

- Train or fine-tune a legal-domain token-classification model.
- Extract parties, property, dates, duration, rent, deposits, payment date, and other defined fields.
- Normalise amounts, dates, percentages, and durations.
- Preserve the exact source span for every extracted value.
- Link extracted values to the correct clause and party.
- Return `Not found` rather than guessing when evidence is unavailable.
- Include confidence scores.

### Develop clause classification

- Train a clause classifier using Team 1's clause labels.
- Compare the trained model with the traditional baseline.
- Support clauses containing more than one relevant topic when the schema permits it.
- Analyse confusion between similar labels such as repairs and maintenance.
- Return clause label, confidence, and source location.

### Develop party and obligation extraction

- Identify landlord and tenant obligations.
- Identify permissions, prohibitions, entitlements, exceptions, and conditions.
- Link each relation to the affected party.
- Preserve evidence spans.
- Detect clauses whose effect changes based on conditions or exceptions.

### Build tenant and landlord review playbooks

- Define red, amber, green, grey, and informational findings.
- Create separate tenant and landlord playbook rules.
- Define the evidence required for each rule.
- Distinguish missing information from unfavourable information.
- Attach the playbook rule ID and exact clause evidence to every finding.
- Generate bounded discussion guidance such as `ask for clarification`.
- Do not state that a clause is legally valid, illegal, safe, or enforceable.
- Version every playbook rule.

### Develop agreement summarisation

- Implement a generic summary baseline.
- Produce a structured party-specific summary using verified extracted fields.
- Cover rent, deposits, duration, renewal, termination, repairs, utilities, restrictions, and dispute resolution.
- Do not include unsupported values.
- Link summary items to source clauses.
- Use `Not found` for missing important information.

### Evaluate extraction and review

- Measure entity precision, recall, F1, exact span, and partial span scores.
- Measure clause-classification micro and macro F1.
- Measure value-normalisation accuracy.
- Measure evidence-location accuracy.
- Measure finding precision, recall, and F1.
- Evaluate tenant and landlord perspectives separately.
- Measure `Not found` accuracy and false reassurance.
- Produce confusion matrices and error analysis.

## Member 2: Clause Retrieval, Generation, and Verification

Member 2 is the primary owner of generating controlled tenancy agreements and checking that generated drafts match the user's requested terms.

### Define the term-sheet interface

- Agree with Team 1 and Member 1 on the term-sheet schema.
- Define required and optional fields.
- Validate dates, values, party roles, and permitted choices.
- Detect missing required values.
- Generate targeted follow-up questions.
- Detect contradictory user choices before generation begins.

### Build the approved clause library

- Define a clause schema containing clause ID, version, topic, jurisdiction, perspective, text template, variables, dependencies, conflicts, source, and approval status.
- Create initial reviewed clauses for supported tenancy topics.
- Store contractual wording separately from plain-language explanations.
- Define required and optional variables for every clause.
- Define which clauses can and cannot appear together.
- Allow generation to use only approved clauses.
- Preserve clause source and version in generated output.

### Implement semantic clause retrieval

- Create embeddings for user requirements and approved clauses.
- Filter clauses by agreement type, jurisdiction, topic, perspective, and approval status before retrieval.
- Retrieve and rank candidate clauses.
- Return clause ID, version, source, similarity score, and required variables.
- Provide alternatives when multiple approved positions exist.
- Create retrieval tests for common and unusual requests.

### Build the rule engine

- Convert validated term sheets into required clause topics.
- Apply dependencies such as requiring deposit-return conditions when a deposit is included.
- Detect conflicts such as fixed-term no-termination language and early-termination language.
- Insert variables without changing their values.
- Create definitions, clause numbering, schedules, and signature blocks.
- Detect unfilled placeholders and missing referenced schedules.
- Record every rule triggered during generation.

### Implement generation baselines

- Build a fixed-template generator.
- Build a prompt-only LLM generator using the same input term sheet.
- Keep prompts, model version, parameters, and outputs reproducible.
- Ensure baseline and proposed systems receive equivalent input information.

### Implement constrained LLM editing

- Restrict the LLM to grammar, readability, and terminology consistency.
- Protect names, dates, amounts, durations, percentages, and defined terms before editing.
- Prevent the LLM from adding new clauses or obligations.
- Generate a redline between the approved clause and edited text.
- Detect changes to `shall`, `must`, `may`, `must not`, negation, conditions, exceptions, dates, amounts, and time limits.
- Reject or escalate edits that may change contractual meaning.
- Record model, prompt, parameters, and output for audit purposes.

### Build closed-loop verification

- Send every generated agreement through Member 1's extraction pipeline.
- Compare re-extracted values with the original term sheet.
- Detect missing terms, changed values, duplicated clauses, and contradictions.
- Verify that every generated clause has an approved clause ID and version.
- Block final approval when mandatory checks fail.
- Produce a machine-readable verification report.
- Create injected-defect tests for changed values, missing clauses, and conflicting clauses.

### Build exports and integration interfaces

- Generate DOCX and PDF draft agreements.
- Export structured JSON containing terms, selected clauses, verification results, and findings.
- Provide endpoints for generation, review, approval, status, and export.
- Document endpoints with OpenAPI.
- Implement asynchronous processing for long operations.
- Implement completion and failure webhooks.
- Prevent unapproved agreements from being passed to a signing step.

### Evaluate generation and verification

- Compare fixed-template, prompt-only LLM, and proposed hybrid generation.
- Measure requested-term inclusion accuracy.
- Measure incorrect date, amount, duration, and party rates.
- Measure missing-clause, contradiction, and unresolved-placeholder rates.
- Measure approved-clause traceability.
- Measure semantic preservation after LLM editing.
- Measure injected-defect detection rate.
- Collect human ratings for completeness, consistency, readability, and usefulness.

## Shared Team 2 Tasks

Both members must work together on:

- Agreeing on model input and output schemas with Team 1.
- Maintaining mock data that matches the current schema.
- Building a single end-to-end pipeline.
- Connecting generated agreements to the extraction and review pipeline.
- Implementing the application interface or model-service API.
- Writing unit, integration, and regression tests.
- Running final experiments only on Team 1's frozen splits.
- Keeping the hidden test set unavailable during development.
- Recording model, dataset, prompt, clause-library, and playbook versions.
- Producing architecture diagrams, experiment tables, and error examples for the report.
- Preparing the live and recorded demonstrations.

## Parallel Work Before the Dataset Is Finished

Member 1 can start:

- Regex extraction.
- Traditional clause-classification baseline.
- Model interfaces.
- Playbook structure.
- Evidence-linked output schema.
- Mock review examples.

Member 2 can start:

- Term-sheet schema.
- Clause-library schema.
- Fixed-template generator.
- Retrieval prototype using public clauses.
- Rule-engine structure.
- LLM redline and semantic-change checks.
- API endpoint definitions.

The team must replace mock data with Team 1's versioned release before final training and evaluation.

## Team 2 Input Required from Team 1

- Dataset version identifier.
- Document and annotation schemas.
- Annotation handbook.
- Train and validation data.
- Hidden test-evaluation procedure.
- Label frequencies.
- Template-family and duplicate information.
- Processing warnings.
- Generation development cases.
- Final hidden generation test cases.
- Dataset statistics and known limitations.

## Suggested Repository Ownership

Member 1 primarily owns:

```text
src/extraction/
src/classification/
src/relations/
src/review/
playbooks/tenant/
playbooks/landlord/
tests/unit/extraction/
tests/unit/review/
```

Member 2 primarily owns:

```text
schemas/term_sheet.schema.json
schemas/clause.schema.json
schemas/verification.schema.json
clause_library/
src/retrieval/
src/rules/
src/generation/
src/verification/
src/export/
tests/unit/generation/
tests/unit/verification/
```

Shared ownership:

```text
src/api/
src/ui/
tests/integration/
tests/regression/
experiments/
docs/model/
demo/
```

## GitHub Workflow

- Member 1 suggested branch: `team2/extraction-review`.
- Member 2 suggested branch: `team2/generation-verification`.
- Agree on schemas before implementing incompatible interfaces.
- Use small pull requests and descriptive commit messages.
- Each member reviews changes that affect the shared pipeline.
- Add tests with every model-interface, rule, or schema change.
- Do not commit API credentials, external-model keys, private documents, or large model weights.
- Store experiment configuration separately from result summaries.
- Record dataset and model versions for every reported result.
- Do not inspect or tune against the final hidden test set.

## Team 2 Completion Criteria

- Extraction and clause-classification baselines work.
- Proposed extraction and review models are evaluated.
- Tenant and landlord findings contain evidence or `Not found`.
- Approved clause retrieval works.
- The rule engine detects missing inputs and conflicts.
- Fixed-template and prompt-only baselines are implemented.
- Constrained LLM editing produces visible redlines.
- Closed-loop verification compares generated terms with requested terms.
- Injected defects are tested.
- The complete pipeline works through the UI or API.
- Exports and one integration demonstration work.
- Final experiments use Team 1's frozen dataset version.
- Results, errors, and limitations are documented for the report and presentation.

