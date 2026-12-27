# Placement Intelligence Copilot handover

## What works locally

A student reviews a single RecruitSage job and controls which additional material to include. The panel keeps the notice usable if a document cannot be read. The brief separates reported values, corrections and disputes. The student can compare selected resume lines, save private reports, compare two roles, rescan and optionally review a Notion update.

```mermaid
flowchart TD
    J[Open job and optional document] --> P[Chrome review panel]
    P -->|Confirmed excerpts| F[Loopback FastAPI]
    F --> V[Brief and verification]
    V --> P
    P --> L[Private resume check]
    P --> S[Encrypted local reports]
    S --> R[Compare or rescan]
    R --> P
    P -->|Optional consent| O[Server-side Notion OAuth]
    O --> N[Read-only destination preview]
    N -->|Explicit approval| W[Recheck and write managed fields]
    W --> D[Local receipt journal]
    W --> C[Company and application data sources]
```

The research coordinator is a separate Python workflow. It supports authorized campus records, interview excerpts, approved product material, attributed opinions and optional public search. The extension does not fetch campus data, run live web research or automatically publish the coordinator's results. Current Notion research consists of cited brief sections and manually selected public links.

## Two-minute synthetic demonstration

Watch the [recorded walkthrough](demo/placement-copilot.mp4) or run the [automated rehearsal](notion.md#run-the-rehearsal-without-an-oauth-app). The video uses pasted text. The test uses a file and adds a two-track identity check and a decline. The [setup measurement](submission.md#clean-setup-check) covers installation through rehearsal. Student task time still requires a pilot.

| Time | Show | Check |
| --- | --- | --- |
| 0–30 seconds | Compare the 29 Dec listing with the 27 Dec pasted notice. | Both citations remain visible and the deadline is withheld. |
| 30–60 seconds | Check resume evidence, save an encrypted report and review the first proposed changes. | The simulator is empty before approval. |
| 60–90 seconds | Watch the first approval, simulated timeout, corrected source and revised preview. | The [workspace checks](../backend/tests/notion_demo.py) verify one application and one company page. |
| 90–120 seconds | Check the saved date and personal note, compare two roles and rescan. | The later 31 Dec proposal leaves the approved 29 Dec value in place. |

This is an automated case study with simulated Chrome tab and OAuth APIs and a simulated Notion provider. It cannot establish that a real student liked the workflow or that Notion was already in use.

## Measurements

The [A9](../evals/results/a9/report.json) and [T4](../evals/results/t4/report.json) reports include distinct source fingerprints, scorer 1.0, dataset 1.0.0, failure categories and compute timings. Both refer to the same base commit because the work was uncommitted. Each measured 25 of 85 synthetic cases with local rules, zero provider calls and zero provider charges.

| Metric | A9 | T4 |
| --- | ---: | ---: |
| Notice field F1, 15 cases | 0.4889 | 0.4889 |
| Conflict F1, 10 cases | 0.8333 | 0.8333 |
| Exact cases | 8/25 | 8/25 |
| Median compute, ms | 0.0897 | 0.1059 |
| p95 compute, ms | 1.7202 | 1.8892 |

The prediction files match byte for byte. Missing fields and citation errors remain. The timing excludes browser interaction, server startup and student review. The ten reserved resume inputs were viewed during development and are unsuitable for a blind resume claim. No participant timing or independent label review is included.

From `backend`, run `uv run --locked python -m evaluation.baseline --checkpoint T4` to check the same two groups. Add `--save` with a new directory to keep another result. Keep the frozen cases, labels, scorer and previous results unchanged.

### Research and recovery

Run `uv run --locked python -m evaluation.research_benchmark`. The synthetic fixture has 100 interview passages, one product and one drive record. Each of 30 repetitions checks exact counts, five relevant results and absence of denied evidence. The local run measured these times with external calls disabled.

| Scenario | Median ms | p95 ms |
| --- | ---: | ---: |
| Cold | 0.8702 | 8.3509 |
| Same permitted inputs | 0.1066 | 0.1854 |
| Changed interview query | 0.6881 | 0.9151 |
| Different access snapshot | 0.4130 | 0.8048 |

The optional cache holds up to 32 local results for 120 seconds per authorized session. A new index invalidates earlier results. Rebuild the index on evidence or access changes and discard the session cache on sign-out. Changing the interview query reuses only the other local readers. No public profile results or resume data enter this cache.

Provider traces record an operation or trace ID, call stage, latency, retry and outcome. Model usage is retained only for numeric token counts. Unknown prices remain unpriced, and budget ceilings are not billed amounts. Keep credentials, request bodies and raw provider responses out of diagnostics.

For a partial research run retain successful branches and request one retry with fresh public-search approval. For a failed Notion write follow [reconciliation](notion.md#recovery-and-limits). The restart test builds a fresh server instance against the same receipt file. It does not simulate a multi-host worker queue.

## Production and rollback

The [Compose override](../compose.production.yaml) is a single-service staging configuration. It retains the loopback binding. The [CI smoke test](https://github.com/shivamkr1353/Placement_Copilot/actions/runs/52148252433) verified the default Docker configuration. Cloud deployment and the production override remain unverified. Keep the extension on its local development backend. It does not contain the service credential or a cloud endpoint.

1. Supply a unique, high-entropy `COPILOT_SERVICE_TOKEN` of at least 32 bytes from the deployment secret manager. Keep it out of source, shell history, screenshots, CI output and browser bundles. Limit access to the Docker host. Use a TLS access gateway before considering network exposure.
2. Build a candidate from a reviewed revision. Keep the last working image tag and its configuration. Run `docker compose -f compose.yaml -f compose.production.yaml up --build --wait` in a controlled environment. The override requires the token. Production disables API documentation and rejects private operations without valid [bearer authorization](https://fastapi.tiangolo.com/reference/security/).
3. Check `/api/v1/health` and `/api/v1/ready`. These are process probes. Verify an unauthenticated brief request fails and an authenticated synthetic one succeeds. Use `uv run --locked pytest tests/test_api.py -k production` from `backend` for the local API checks.
4. On failure, stop the candidate, restore the previous reviewed image and configuration, and repeat the probes and authorized smoke check. The example container does not mount a persistent Notion journal. Keep Notion disabled for that configuration. For local Notion, stop the server before backing up its receipt file, keep backups private, and reconcile against remote pages before resuming. Never roll the journal back independently of remote changes.

This is service authentication for a trusted caller. Multi-student hosted identity, remote deployment, cross-machine access and a real recovery drill remain open. A real deployment requires an authorized hosting target and managed secrets.

## Evidence still needed

The [discovery record](discovery/validation.md) covers two earlier accounts. The mentor selected Notion. The [case study](case-study.md) records owner feedback. A participant demonstration, paired trial and confirmation of use remain open. The next evaluation priority is a controlled OAuth and save check using synthetic material.

Codex assisted with implementation, tests, the synthetic rehearsal and these notes. The local encrypted collection, two-source Notion design and conservative recovery rules are implementation choices for review. No student endorsement is implied.
