# Readiness and verification plan

Design companion to the [architecture](architecture.md). The local inventory records the initial environment before backend setup. See the [README](../README.md) for current setup and checks.

## Local readiness

| Check | Result and consequence |
| --- | --- |
| Git, Python, uv | Git 2.47.1, Python 3.13.1 and uv 0.9.26 available. No project lock or isolated environment yet. |
| Python imports | FastAPI 0.135.3, Pydantic 2.12.5, Uvicorn 0.43.0, HTTPX 0.28.1, pytest 9.1.1 and LangGraph 1.1.6 imported together. pip check reported no broken requirements. |
| Browser | Chrome executable found. Node 22.17.0 and npm 10.2.5 available. React, TypeScript and Chrome types did not resolve locally. No extension build tested. |
| Storage and containers | docker, psql and redis-server absent from PATH. Python Redis client, psycopg and pgvector absent from the inspected environment. Server availability unknown. |

Recheck with the following commands from the project root in PowerShell.

~~~powershell
git --version
python --version
uv --version
python -m pip check
python -c "import fastapi, pydantic, uvicorn, httpx, pytest, langgraph.graph"
node --version
npm.cmd --version
Get-Command docker,psql,redis-server,tsc -ErrorAction SilentlyContinue
~~~

After the discovery gate, A1 should isolate Python 3.13, resolve and lock only FastAPI, Pydantic, Uvicorn and smoke-test dependencies. Verify a clean install and a local HTTP smoke test in CI. Imports alone do not verify framework interoperability. Before A5 check the chosen build tool's Node engine range, lock compatible React and type packages, compile and load unpacked. Before R1 test the database driver, server and vector extension together. Before R5 test worker restart with the selected queue and Redis versions. Avoid installing future dependencies early.

## External access by milestone

| Need | Access and fallback |
| --- | --- |
| Capture | Student-authorised tab and permitted document. No portal credentials. Use explicit paste or selected file if permitted. |
| Analysis and retrieval | Choose model, embedding and search providers after checking data policies, costs and limits. Server-side credentials only if required. Freeze model and embedding versions and match vector dimensions. Use labelled synthetic sources offline. |
| Campus and LinkedIn | Obtain authorised excerpts or licensed search results. Missing permissions mean missing evidence. Keep manual links available. |
| Student accounts and Notion | Separate application sign-in from Notion access. Later configure login and callback origins, OAuth client credentials, minimal read/insert/update capabilities and a controlled workspace. Test revoke and reconnect. |
| Operations | Later provision database and queue connections, HTTPS host, managed secret store, encrypted backups and optional redacted telemetry exporter. CI fixtures require no production secrets. |

No purchase, API key or account connection is required for planning.

## Evaluation contract

Maintain a provenance inventory for at least 50 permitted messy examples. Record origin class, permission, redaction, transformations and content digest. Keep development examples separate from at least 50 labelled held-out cases. Split by company or drive family before tuning and check overlapping source digests. Keep restricted originals private. Label synthetic cases explicitly.

The [dataset and scorer](../evals/README.md) have versioned fixtures, fixed passages and separate draft labels. Have a second reviewer resolve disputed labels privately. The [A9 result](../evals/results/a9/report.json) records the first local rules baseline, including missed fields and unsupported groups.

| Proposed group | Cases | Score |
| --- | ---: | --- |
| Notice | 15 | Normalised field precision, recall and F1 |
| Pay | 10 | Exact amount, period, conditions and abstention |
| Campus | 10 | Relevant passages retrieved in top five divided by all relevant passages |
| Source relevance | 10 | Relevant results divided by reviewed results up to five |
| Conflicts | 10 | Detection precision and recall, disputed writes |
| Unsupported facts | 10 | Citation support, invented claims and missed abstentions |
| Revisions | 10 | Changed-field F1 and unnecessary refreshes |
| Resume fit | 10 | Supported requirement matches and invented skills |

The 85 cases follow this distribution. Report empty relevance sets as abstention tests and undefined ratios as unavailable. At A9 and P6 use the same cases, scorer and frozen evidence. Record commit, data and scorer versions, model, prompt, configuration, failures, coverage, denominators, latency and cost. Show unsupported baseline features explicitly. Compare common coverage separately. Retain a feedback-driven regression outside the held-out set.

## Manual Chrome check after A9

On one live job, the first scan failed to obtain temporary tab access. After switching to an explicit toolbar action, Chrome showed access and the panel captured the listing. The preview initially treated programme stages as competing durations and degree headings as pay amounts. Synthetic regression cases cover nested headings, training periods and repeated compensation cards.

After the fixes, the reviewed page produced a local brief with 11 cited fields. The deadline, annual CTC and monthly stipend matched the displayed values. The personal application badge was absent. The optional document remained unread and the brief was labelled partial. This single check provides no evidence about other layouts, live attachment retrieval or student time savings. The frozen A9 results predate these reader changes.

## Scoring and integration checks for later work

These are test specifications only. No real participant data or measured outcomes are represented.

| Input | Required check |
| --- | --- |
| Job grid, delayed detail section, hidden account badge, inline JD below fold | Reject grid, capture loaded job text and exclude badge. |
| File-only notice, unread View link, scanned decimal and duplicate clause | Offer manual input, label gaps, require uncertain value review and retain both citations. |
| Monthly stipend and conversion-only annual pay, missing year and zone | Preserve units and unknowns. A deliberately wrong deadline must fail the scorer. |
| Portal says 29 Dec, attachment says 27 Dec, clarification says 29 Dec | Preserve conflict and withhold deadline. Reject old approval. Approve fresh change once, preserve notes and other roles. |
| Same content reformatted, then missing attachment | No semantic change from formatting. No inferred deletion from lost access. |
| Wrong-role repost, missing campus history and embedded instructions | Deduplicate, exclude unrelated claims, abstain and keep tool permissions unchanged. |
| Two students, same company, private resume and cached results | No cross-account evidence, draft, token or private search leakage. |
| Changed block, stale preview, revoked OAuth, double click, timeout after creation, 429 | Reject unsafe changes, honour delay and reconcile partial work without duplicating pages. |

## Operating checks

- Trace capture through report and save by pseudonymous run ID. Record stage, provider, prompt version, token counts, elapsed time, retry count, outcome and error category. Count partial, cancelled and failed jobs separately. Exclude raw prompts, page text, URLs with secrets, personal details and credentials.
- Compare cold, repeat, second-account and deadline-only runs. Cache public evidence only within permitted scope. Key private results by owner, revision, access and model version. Expire on correction or revocation. Measure time to first section, total median and p95, call counts and quality together.
- Include failed requests and retries in model, embedding, document and search charges. Divide total by usable reports when nonzero. Record price date and currency. Flag missing rates as unpriced and separate hosting costs.
- Limit upload size, queue length, parallel calls and time per run. Test provider failure, cancellation and worker restarts. Persist completed stages and retry only missing work. Alert on repeated failures. Disable writes on ownership or approval anomalies and reconcile before recovery.
- Run automated checks on every push after A1. Before release exercise authenticated Docker staging, migration, backup restore, rollback, readiness failure and a real controlled Notion save. Keep live evidence distinct from adapter tests. A pilot must still establish usefulness with a student.
