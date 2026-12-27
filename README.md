# Placement Intelligence Copilot

[![Build and tests](https://github.com/shivamkr1353/Placement_Copilot/actions/workflows/backend.yml/badge.svg?branch=main)](https://github.com/shivamkr1353/Placement_Copilot/actions/workflows/backend.yml)

A student opens a campus job. The listing says **29 Dec**, the attachment says **27 Dec**, and the student needs to save the role today. Copilot shows both sources, leaves the disputed date out of the tracker, and asks for fresh approval when a corrected notice arrives.

**[Watch the two-minute demo](docs/demo/placement-copilot.mp4)** · [Run it locally](#run-the-rehearsal) · [Case study](docs/case-study.md) · [Evaluation](evals/REPORT.md) · [FDE submission guide](docs/submission.md)

[![The Chrome panel cites two conflicting application deadlines in a synthetic job. The simulated tracker is still empty.](docs/demo/deadline-conflict.png)](docs/demo/placement-copilot.mp4)

*The recording uses the built Chrome panel, local FastAPI service, synthetic listings and a simulated Notion workspace. Download the MP4 if GitHub shows a file page.*

## What students need to decide

For one RecruitSage job, a student has to reconcile the notice and job description, distinguish a monthly stipend from pay conditional on conversion, and decide what to prepare. When the notice changes, a tracker can silently go stale.

Two discovery accounts informed the [problem statement](docs/discovery/problem-statement.md). The agreed measure is **median minutes saved per student** on paired research tasks, subject to the same factual checks. A paired pilot is still needed. [Discovery record](docs/discovery/validation.md) · [Timing protocol](docs/discovery/baseline-measurement.md)

## From listing to approved update

```mermaid
flowchart LR
    job["One job + optional file"] --> review["Student reviews excerpts"]
    review --> brief["Local API checks evidence"]
    brief --> private["Private fit and comparison"]
    brief --> gate{"Verified employer and role?"}
    gate -->|No| check["Review the sources"]
    gate -->|Yes| preview["Preview mapped Notion fields"]
    preview -->|Decline| stop["No write"]
    preview -->|Approve| save["Recheck, save and read back"]
    classDef human fill:#fff1cc,stroke:#92620c,color:#38280b
    classDef local fill:#e2f4ed,stroke:#157359,color:#113f36
    classDef remote fill:#e3edff,stroke:#36568d,color:#172f58
    class review,check,preview human
    class job,brief,private,gate,stop local
    class save remote
```

| Student action | What Copilot does | Where to inspect it |
| --- | --- | --- |
| Scan one listing | Reads loaded sections below the fold. Offers a file or paste fallback for an inaccessible job description. | [Reader](extension/src/reader.ts) · [Document tests](extension/tests/document.test.mjs) |
| Check a claim | Keeps source line numbers and corrections. Withholds disputed fields. | [Extraction](extension/src/evidence.ts) · [Verification](backend/app/brief.py) |
| Compare roles | Matches selected resume lines locally and encrypts saved reports in the browser profile. A rescan proposes a replacement. | [Private fit](extension/src/fit.ts) · [Report tests](extension/tests/reports.test.mjs) |
| Save to Notion | Shows the workspace, mapped properties and proposed changes. Rechecks approval and reconciles uncertain writes. | [OAuth and preview](docs/notion.md) · [Write tests](backend/tests/test_notion.py) |

### Where AI enters the workflow

The browser brief uses extraction rules and schema validation. The resume check matches literal skill evidence. Both run without a model key. These choices keep a disputed deadline traceable to its source, but rules miss unfamiliar wording.

The separate [research coordinator](backend/app/research.py) combines permitted campus, interview and business evidence. In the [alumni preview](docs/alumni.md), an optional model can propose a permitted role synonym after an empty search. Code bounds the calls and controls permissions. Provider tests use simulated responses. The extension does not run these research branches automatically.

## Measured results

Both saved checkpoints scored **25 of 85** labelled synthetic cases. The same eight cases passed every check at both checkpoints. The remaining 60 cases have no predictions from this runner.

| Measure | A9 baseline | T4 checkpoint |
| --- | ---: | ---: |
| Notice field F1 across 15 notices | 0.4889 | 0.4889 |
| Conflict F1 across 10 cases | 0.8333 | 0.8333 |
| Exact cases, including source checks | 8/25 | 8/25 |

The scorer found one missed conflict and one false alarm at each checkpoint. The [evaluation report](evals/REPORT.md) explains the failures, label quality and the latest reproduction. The [case study](docs/case-study.md) follows a separate real capture issue through its synthetic regression test.

## Run the rehearsal

Use Python 3.13, uv, Node.js 22.17 and desktop Chrome. From a fresh checkout in PowerShell, run the following commands. The rehearsal supplies its own FastAPI test client and simulated workspace.

```powershell
Set-Location backend
uv sync --locked
Set-Location ../extension
npm.cmd ci --no-audit --no-fund
npm.cmd run build
node --test --test-reporter=dot tests/notion-demo.mjs
```

A single dot and exit code 0 mean the browser test passed. It checks a mismatched role, a declined preview, a lost create response and a corrected notice. It verifies one application, one company page and a preserved personal note. [Browser steps](extension/tests/notion-demo.mjs) · [Workspace checks](backend/tests/notion_demo.py)

## Try the Chrome side panel

After the build, run the local API from the repository root in a second PowerShell window.

```powershell
Set-Location backend
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

1. Check [readiness](http://127.0.0.1:8000/api/v1/ready). In `chrome://extensions`, enable Developer mode and load `extension/dist` unpacked.
2. Open an authorised [RecruitSage](https://recruit.thapar.edu/) job. Click the extension icon, select **Scan job**, review the excerpts and choose **Confirm & create brief**.
3. To try a real workspace, follow the [Notion configuration guide](docs/notion.md). Check the two destinations and stop at **Preview Notion changes** to inspect the proposal.

[Full setup and troubleshooting](docs/local-setup.md) · [Architecture and runbook](docs/handover.md) · [Test workflow](.github/workflows/backend.yml)

## Scope and release status

This is a local prototype. GitHub Actions runs the browser rehearsal, backend tests and Docker readiness check. Live Notion consent and write-back, authenticated cloud access and student impact still need verification. The mentor selected Notion. Whether students already use it for this task remains open.

Source documents can contain sensitive information. Review each excerpt before submission. Resume evidence belongs in the private fit control. If a save times out, use **Check save status** before considering a retry. [Recovery guide](docs/notion.md#recovery-and-limits) · [Submission evidence and gaps](docs/submission.md)
