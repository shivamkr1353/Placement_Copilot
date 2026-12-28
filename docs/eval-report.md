# Evaluation report

## Notice extraction benchmark

The same [56 labeled notices](../evals/notice-cases.jsonl) were run against two TypeScript versions. The [scoring script](../evals/notice.mjs) compares the API response with the expected fields. A case passes only when every labeled field matches. Both versions used the same local Qwen model and dataset. Each saved report includes the dataset hash and all 56 individual outcomes.

| Measurement | Baseline `ae8acd1` | Current `1bdcf05` |
| --- | --- | --- |
| Exact notice cases passed | [26/56](../evals/runs/notice56-v1.json) | [26/56](../evals/runs/notice56-v2.json) |
| Labeled fields matched | 159/202 | 159/202 |
| Request errors | 0 | 0 |

The two published versions produced the same per-case outcomes because they used the same Ollama extraction prompt. Exact-match scoring counts formatting differences as misses alongside omissions and incorrect values. This result measures notice extraction. Live Gemini report and chat quality, production latency, and operating cost are still unmeasured.

### Prompt change | Leave unsupported fields unknown

The [revised Ollama prompt](../backend/src/services/ollama_service.ts) asks for `null` when a field is missing, withheld, or unclear, and an empty list when skills are missing. It also says how to handle conflicting notices and distinguishes stated compensation from fees and allowances. The rerun used the same model, 56-case dataset, scoring script, and generation settings as the [before run](../evals/runs/notice56-v2.json). [Saved after run](../evals/runs/notice56-unknown-prompt.json)

| Measure | Before | After |
| --- | --- | --- |
| Whole notices passed | 26/56 | **38/56** |
| All labeled fields correct | 159/202 | **180/202** |
| Unknown fields correctly left unknown | 3/23 | **19/23** |
| Known fields correctly extracted | 156/179 | **161/179** |
| Notices in the missing-details group passed | 1/8 | **6/8** |
| Request errors | 0 | 0 |

Fifteen previously failing notices passed, and three previously passing notices regressed (`E004`, `E011`, and `N031`). The results reflect one run per prompt on this synthetic benchmark.

### Gemini | Leave unsupported fields unknown

The [updated Gemini prompt](../backend/src/services/gemini_service.ts) applies the same missing-field rules to the same 56 notices and 202 labeled fields. It asks for `null` when information is missing, withheld, or unclear, and `[]` when no skills are stated. The extractor also accepts an explicitly unknown employer while preserving any fields Gemini could extract.

| Measure | Gemini before | Gemini after | Revised Ollama reference |
| --- | --- | --- | --- |
| Whole notices passed on the first pass | [36/56](../evals/runs/notice56-gemini.json) | [44/56](../evals/runs/notice56-gemini-unknown-prompt.json) | [38/56](../evals/runs/notice56-unknown-prompt.json) |
| Whole notices passed after provider retries | [39/56](../evals/runs/notice56-gemini-retried.json) | **[45/56](../evals/runs/notice56-gemini-unknown-prompt-retried.json)** | 38/56 |
| All labeled fields correct | 182/202 | **191/202** | 180/202 |
| Missing fields correctly left unknown | 14/23 | **20/23** | 19/23 |
| Known fields correctly extracted | 168/179 | **171/179** | 161/179 |

The field scores use the Gemini results after retries. The first pass returned the app's fallback for six cases before the change and five after it. Only those cases were retried, and all received live responses. Both runs used the app's Gemini model fallback order, with successful responses from `gemini-3.5-flash-lite` and `gemini-flash-lite-latest`. Eight previously failing notices passed and two regressed. The benchmark covers synthetic notice extraction, and all 50 local API checks passed after the change.

## Local API checks

The separate API suite uses fixed responses at the model and web-search boundaries. Browser smoke checks for reports and streaming chat also use simulated model responses. [Runners and fixtures](../evals/README.md)

| Measurement | Baseline `ae8acd1` | Current `1bdcf05` |
| --- | --- | --- |
| Local API checks passed | [46/50](../evals/runs/baseline-local.json) | [50/50](../evals/runs/current-local.json) |

All four baseline API failures were valid PDF uploads that returned HTTP 500. They passed after the byte-range fix. The [baseline](../evals/runs/baseline-ollama-notice.json) and [current](../evals/runs/current-ollama-notice.json) results from the earlier 15-notice pilot are retained separately.

The earlier Python evals covered 25 of the original 85 synthetic cases. Their [historical results](../evals/history/README.md) verify that implementation separately.

## Coverage and broader task catalogue

The [85 original labeled cases](../evals/cases.jsonl), [labels](../evals/labels.jsonl), and separate [50 development examples](../evals/development.jsonl) are available. The current benchmark retains the 15 original notice cases and adds 41 new labeled notices for fields the TypeScript API returns. The other original workflows need adapters to the current implementation.

The catalogue below describes 56 scenarios for the broader workflow evaluation. Its end-to-end fixtures and source excerpts still need to be captured or written, frozen, and reviewed. Keep each case as one JSONL row with `case_id`, `workflow`, `fixture_id`, `input`, `allowed_evidence`, `required_facts`, `expected_action`, `must_not_claim`, and `expected_outcome`. Use outcome labels `answer`, `abstain`, `reject`, or `review_required`. Use fictional notice details and approved aggregate data. The notes, prompts, receipts, screenshots, and model outputs must be free of real PII and credentials before sharing.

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

## Full-workflow scoring and comparison protocol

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
- **Observed and repaired locally** — The older PDF path returned HTTP 500 for four valid upload cases. Passing the exact byte range through a `Uint8Array` restored extraction in all four cases.
- **Observed in local Qwen extraction** — After the prompt change, 18 of the 56 notices still had at least one mismatch. Company names, deadlines, and eligibility each accounted for five mismatched fields.
- **Known limitation** — Scanned-only PDFs can return no readable text. The PDF flow has no OCR stage.
- **Coverage gaps** — Ambiguous campus matches, thin research evidence, and provider interruptions require labeled live runs. The simulated chat and report fixtures do not establish performance in those cases.

The repository also includes an [existing benchmark script](../scripts/evaluate_system.py) and [end-to-end suite](../backend/test/e2e.test.ts). See the [runbook](runbook.md) for provider setup and remaining live checks.
