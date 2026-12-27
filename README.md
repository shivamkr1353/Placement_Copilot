# Placement Copilot

[![Build and tests](https://github.com/shivamkr1353/Placement_Copilot/actions/workflows/backend.yml/badge.svg?branch=main)](https://github.com/shivamkr1353/Placement_Copilot/actions/workflows/backend.yml)

**Placement Copilot is a Chrome extension that analyses job postings on [RecruitSage](https://recruit.thapar.edu/), TIET’s placement portal.** It helps students decide which opportunities to pursue, what to prepare for each role and how to keep their applications up to date in Notion.

The goal is to bring **multiple AI agents and agentic retrieval-augmented generation (RAG)** into the job page. The [multi-agent design](docs/architecture.md#evidence-and-tool-decisions) covers company research, past interview experiences, campus hiring trends and employee reviews. It uses the job description and the student’s resume to guide personalised preparation recommendations.

[Try the extension](#try-the-chrome-side-panel) · [Research architecture](#research-architecture) · [Watch the demo](docs/demo/placement-copilot.mp4) · [Evaluation](evals/REPORT.md) · [Local setup](docs/local-setup.md)

## What you can do in Chrome

| Task | How it works |
| --- | --- |
| **Analyse a posting** | Scan one open job, including loaded sections below the fold. Review the inline description and optionally include a linked file or pasted notice. Trace the brief back to individual source lines. |
| **Check resume fit** | Compare selected project or experience lines with verified requirements. See which skills have supporting examples and which ones need a closer look. Resume text stays in the panel. |
| **Compare opportunities** | Save encrypted reports and compare shared skills, locations, deadlines, monthly stipends and compensation on conversion. |
| **Detect changes** | Rescan a saved job and inspect changes before replacing the previous report. Missing evidence stays visible. |
| **Track applications in Notion** | Choose application and company databases, preview mapped fields and approve each save or revision. Copilot checks the destination again before writing. |

[![Comparison of two synthetic roles, including required skills, monthly stipends and pay on conversion](docs/demo/compare-roles.png)](docs/demo/placement-copilot.mp4)

*The demo compares two fictional roles. Both require Rust. The analyst role also lists Lua, while the engineering role lists Kotlin. The panel cites the source of each shared skill.*

## Research architecture

The current prototype runs the **research coordinator separately from the Chrome panel**. It can search approved records in parallel, retry an unsuccessful branch and retain the evidence that other branches found. Connecting those results to the panel and generating personalised preparation recommendations are still in development. The current resume check uses literal skill matching.

```mermaid
flowchart TD
    job["Employer, role, campus and hiring cycle"] --> coordinator["Research coordinator"]
    coordinator --> company["Company products and employee reviews"]
    coordinator --> interviews["Past interview rounds"]
    coordinator --> campus["Campus hiring records"]
    coordinator --> alumni["Approved public alumni search"]
    company --> verify["Check claims against cited sources"]
    interviews --> verify
    campus --> verify
    alumni --> verify
    verify --> report["Job-specific research with gaps flagged"]
    report -. planned integration .-> plan["Personalised preparation in Chrome"]
    fit["Private resume fit"] -.-> plan
```

- **Company research** groups employee opinions by theme, distinguishes them from official product information and counts reposts once. [Business research](backend/app/business.py)
- **Interview research** ranks relevant rounds using keywords and topic similarity. It can reformulate an empty query while retaining the job and access filters. [Interview retrieval](backend/app/interviews.py)
- **Campus hiring** looks up permitted records for an employer, campus, year and role. It reports a hiring count only when the available totals agree. Cross-year trends need comparable historical data. [Campus evidence](backend/app/campus.py)
- **Alumni research** offers manual LinkedIn searches. With approved provider access, a model can suggest a permitted role synonym after an empty search. The student reviews any connection draft and sends it manually. [Alumni setup](docs/alumni.md)

[Research coordinator](backend/app/research.py) · [Verification tests](backend/tests/test_verification.py) · [Current extension architecture](docs/handover.md#what-works-locally)

## Demo and case study

The [two-minute walkthrough](docs/demo/placement-copilot.mp4) shows the built panel and local FastAPI service using fictional jobs and a simulated Notion workspace. Follow a student checking resume evidence, comparing roles, reviewing a revised notice and preserving a personal note. Download the MP4 if GitHub opens a file page.

The [case study](docs/case-study.md) explains a capture bug that prevented a two-track posting from reaching the Notion preview. It includes a comparison of the parser before and after the fix.

## Job extraction results

Both saved checkpoints scored **25 of 85** labelled synthetic cases. The same eight cases passed every check at both checkpoints. The remaining 60 cases have no predictions from this runner.

| Measure | A9 baseline | T4 checkpoint |
| --- | ---: | ---: |
| Notice field F1 across 15 notices | 0.4889 | 0.4889 |
| Conflict F1 across 10 cases | 0.8333 | 0.8333 |
| Exact cases, including source checks | 8/25 | 8/25 |

The scorer found one missed conflict and one false alarm at each checkpoint. The [evaluation report](evals/REPORT.md) explains the failures, label quality and the latest reproduction.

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

## Privacy and current limits

Copilot runs locally. The automated workflow uses simulated OAuth and Notion responses. Live workspace updates, live search providers and authenticated cloud access still need verification. Review excerpts before sending them to the local API and keep resume content in the private fit control. If a save times out, use **Check save status** to avoid duplicates. [Recovery guide](docs/notion.md#recovery-and-limits)

The project measures usefulness by comparing how long students take to research and save a role while meeting the same accuracy checks. Paired student trials are still pending. [User research](docs/discovery/problem-statement.md) · [Measurement method](docs/discovery/baseline-measurement.md)
