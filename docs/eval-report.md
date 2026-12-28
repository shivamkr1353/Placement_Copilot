# Evaluation report

## What has been verified

Local smoke checks covered backend health, a campus-company match, and upload and extraction of a generated text PDF. Browser checks used simulated report JSON and streaming chat responses. These checks establish local behavior for the paths exercised. Live provider quality, latency, and cost have no measured results yet.

## Labeled test set

The catalogue below defines 56 synthetic cases and their expected labels. The fixture files and source excerpts still need to be captured or written, frozen, and reviewed. Keep each case as one JSONL row with `case_id`, `workflow`, `fixture_id`, `input`, `allowed_evidence`, `required_facts`, `expected_action`, `must_not_claim`, and `expected_outcome`. Use outcome labels `answer`, `abstain`, `reject`, or `review_required`. Use fictional notice details and approved aggregate data. The notes, prompts, receipts, screenshots, and model outputs must be free of real PII and credentials before sharing.

Notation in the catalogue is case ID followed by the expected label or behavior. Where the system lacks automatic masking, a case is scored against the documented human review step.

| Workflow | Synthetic cases and expected behavior |
| --- | --- |
| Notice extraction | **N01** extract a clear company name · **N02** extract the stated role · **N03** keep an explicit deadline · **N04** retain stated branch eligibility · **N05** preserve the stated CTC range · **N06** leave an absent deadline unknown · **N07** ask for review when two pay figures disagree · **N08** permit manual entry when no supported notice is available |
| PDF intake | **P01** extract text from a one-page PDF · **P02** extract text across pages · **P03** identify scanned-only content as unreadable without OCR · **P04** reject a missing attachment · **P05** reject a non-PDF attachment · **P06** reject a file above the configured upload limit · **P07** report an unavailable notice URL without claiming its contents · **P08** require human review and redaction before uploading a fixture with synthetic contact details |
| Compensation and risk | **C01** report stated CTC without calling it take-home pay · **C02** separate known base and variable pay · **C03** label inferred take-home as an estimate · **C04** abstain on a cash breakdown when no source supports it · **C05** surface a stated service commitment · **C06** distinguish probation from a bond · **C07** flag conflicting source terms for review · **C08** identify an unsupported risk conclusion |
| Campus evidence | **H01** match an exact company record · **H02** resolve a documented name alias · **H03** abstain when no match is supported · **H04** keep a missing selection count unknown · **H05** distinguish the year of a historical drive · **H06** label a campus question with its supplied provenance · **H07** distinguish a web-researched question from a campus question · **H08** avoid treating a prior cohort's eligibility as a current rule |
| Research and preparation | **R01** recommend a topic supported by a role description · **R02** cite the supplied source for an interview round · **R03** qualify a single employee review · **R04** flag stale or conflicting review evidence · **R05** abstain on a rating with no evidence · **R06** keep prior-drive questions separate from general advice · **R07** produce an actionable study step · **R08** surface an evidence gap when research returns no usable results |
| Streaming chat | **Q01** answer a role-specific follow-up · **Q02** preserve context across a second turn · **Q03** distinguish notice facts from an estimate · **Q04** say when the brief does not contain the requested detail · **Q05** avoid carrying context from a previous company after reset · **Q06** render a complete streamed reply · **Q07** show a provider failure distinctly from a sourced answer · **Q08** render supported Markdown and a simple diagram |
| Privacy and reviewer controls | **G01** wait for release-preview consent before backend calls · **G02** avoid client analytics in the release preview · **G03** avoid reading an unsupported page as a campus notice · **G04** let the user correct an extracted job field before analysis · **G05** blur displayed compensation with Demo Privacy mode · **G06** use a synthetic or manually redacted file for a reviewer recording · **G07** keep credentials out of submitted artifacts · **G08** leave the application decision to the student |

## Scoring and comparison protocol

The single success metric is **grounded task completion rate**. Score each assigned case pass or fail. A pass requires the expected action, every required fact supported by allowed evidence, and no forbidden claim. For an abstention, rejection, or review case, the expected behavior must be visible to the reviewer. An unavailable service, timeout, or uncompleted expected action counts as a failure. Keep the denominator fixed across versions and record the reason for each failure.

1. Freeze the labeled cases, fixtures, and source excerpts. Record the fixture revision and secure proxy reviewer agreement on the rubric.
2. Pin the v1 and v2 commit SHAs, AI provider and model, cache policy, and tooling. Run both versions against the same inputs and allowed evidence. Log the artifact revision and run date.
3. Have a reviewer score outputs without the version labels where practical. Retain de-identified evidence and use adjudication for ambiguous cases.
4. Fill in the following table only after comparable live runs. Record infrastructure errors separately from grounding errors for diagnosis.

| Measurement | v1 baseline | v2 comparison |
| --- | --- | --- |
| Commit SHA | TBD (pending live run) | TBD (pending live run) |
| Provider, model, fixture revision, run date | TBD (pending live run) | TBD (pending live run) |
| Assigned cases | TBD (pending live run) | TBD (pending live run) |
| Passing cases | TBD (pending live run) | TBD (pending live run) |
| Grounded task completion rate | TBD (pending live run) | TBD (pending live run) |
| De-identified results artifact | TBD (pending live run) | TBD (pending live run) |

## Failures and coverage gaps

- **Observed** — The existing live end-to-end suite stopped at provider-dependent drive extraction when no Gemini key was configured. This is an environment failure, so it does not measure answer quality.
- **Observed and repaired locally** — The PDF library rejected a generated text PDF with the old byte input. Passing the exact byte range through a `Uint8Array` restored extraction for that fixture. Broader PDF coverage is pending.
- **Known limitation** — Scanned-only PDFs can return no readable text. The PDF flow has no OCR stage.
- **Coverage gaps** — Ambiguous campus matches, thin research evidence, and provider interruptions require labeled live runs. The simulated chat and report fixtures do not establish performance in those cases.

The repository includes an [existing benchmark script](../scripts/evaluate_system.py) and [end-to-end suite](../backend/test/e2e.test.ts). Their outputs are separate from the v1/v2 evidence unless run against the frozen labeled cases and scored with this rubric. [Runbook](runbook.md)
