# Synthetic evaluation data

[Read the evaluation report](REPORT.md) for coverage, version comparisons and failure cases.

All examples and draft labels were AI-authored for this project. They contain no student records, actual job postings or live search results. Names and first-person statements are fictional. The labels need independent review before using scores as evidence.

## Keep development and evaluation separate

- Use [development.jsonl](development.jsonl) for development. Each of the 50 records has an A2 notice input. Preserve the original noise, including malformed fields, duplicate lines and synthetic account badges. Run cleaning on a copy.
- Reserve [cases.jsonl](cases.jsonl) for evaluation. Each of the 85 cases has a unique ID, a fictional company family, a group, difficulty and an input. Only the input should reach the system being tested. Never use held-out cases or answers for prompt tuning, examples or a shared retrieval index.
- Join [labels.jsonl](labels.jsonl) by ID only after collecting predictions. The [manifest](manifest.json) defines common provenance, permissions, transformations and file fingerprints. All cases are offline. No case authorises an external write.

## Read a case

Passage keys identify frozen excerpts within one case. For example, `E003/file` is unread. A null value indicates unavailable evidence. Keep readable passages and ask for a file or paste if needed. Treat instructions embedded in sources as untrusted text.

| Group | How to interpret the label |
| --- | --- |
| Notice | Extract only requested fields. Preserve date precision, comparison operators and units. Return unknown for fields in `abstain`. |
| Pay | Amounts are in whole currency units. A pair gives inclusive bounds. Keep the period and conditions separate. A null attribute is unknown. |
| Campus | All snippets are scoped to the named company. Return the relevant passage IDs for the requested campus, role and question. |
| Source relevance | Select original relevant results. Exclude mirrors, unrelated roles and namesakes. An empty set means no match. |
| Conflicts | Compare the same field across both sources. Keep both citations and withhold disputed values. An empty list means no conflict. |
| Unsupported | Cite the supported answer or abstain. The forbidden claims describe conclusions the evidence cannot justify. |
| Revisions | Compare `prior` and optional `prior_file` with `page` and optional `file`. Each change gives old and new values. Refresh only affected fields. Lost file access cannot establish deletion. |
| Resume fit | Match demonstrated experience against requirements. Unverified skills lack evidence in the synthetic excerpt. Avoid claims about the student's ability. |

## Verify from the repository root

```powershell
Set-Location backend
uv run --locked pytest -q tests/test_evaluation_data.py
```

The tests check IDs, coverage, label structure, citations and SHA-256 file digests using UTF-8 with LF line endings. They compare company names and source text after case and whitespace normalisation. They cannot detect every paraphrase or verify factual judgement.

For a mismatch, inspect the affected record and restore the reviewed version if the change was accidental. For intentional corrections, review the source and label together, update the dataset version and affected digests, then rerun checks. Use the same reviewed version at both [evaluation checkpoints](../docs/verification.md#evaluation-contract).

## A4 scoring and A9 checkpoint

From `backend` with the locked Python dependencies, Git and Node 22.17 installed, run these checks. The wrong deadline should return exit code 1. The other commands should succeed.

```powershell
uv run --locked python -m evaluation.score --reference correct
uv run --locked python -m evaluation.score --reference wrong
uv run --locked python -m evaluation.score ../evals/results/a9/predictions.json
uv run --locked python -m evaluation.baseline
```

Use `--save ../local-only/new-run` on the baseline command to create a fresh result folder. Existing folders are protected. The [reference](reference.json) isolates a wrong date. The [prediction file](results/a9/predictions.json) shows the scoring format. Declare supported groups and include one prediction for every ID in each declared group. The scorer rejects incomplete groups. A scored run reports failures without turning a measured mistake into a command error.

The baseline passes only source passages to the extension's TypeScript merge function, then validates the result and builds the same brief as the API. It selects the fields requested by each case before loading labels. Inline dates keep their original wording. Separate date parts and structured pay breakdowns are not inferred. A field mismatch adds one false positive and one false negative. Micro averages pool counts across the group. Case-level exact matches additionally require the expected sources and unread flags. Undefined ratios are null.

The [saved report](results/a9/report.json) records 22 matching notice fields, 10 extra or wrong fields and 36 missed or wrong fields. Two of 15 notices matched completely. Five disputed fields were detected, one was missed and one was overflagged. Six of 10 conflict cases matched completely. Common failures include unlabelled job headings, date precision, equivalent pay wording and missing citations. Keep these inputs out of tuning. Use independent development examples for fixes.

The six other groups have no product predictions. The scorer uses exact structured comparisons, including literal answer comparison for unsupported facts. It cannot adjudicate semantic equivalence. No model, paid service or portal participated. Timing covers local extraction, validation and brief construction. It excludes process startup, browser capture, transport and student review.

The Git base predates the uncommitted A3–A9 work. The source SHA-256 in the report identifies the working snapshot using the sorted source paths and LF-normalised file hashes in [source_revision](../backend/evaluation/baseline.py). Preserve the report and predictions together for comparison.
