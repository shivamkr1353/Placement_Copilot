# Placement Intelligence Copilot · FDE submission guide

[Watch the workflow](demo/placement-copilot.mp4) · [Run the rehearsal](../README.md#run-the-rehearsal) · [Read the case study](case-study.md) · [Inspect the scores](../evals/REPORT.md)

**Current status — local prototype.** A reviewer can run the panel, reproduce the synthetic workflow and inspect the evidence. The programme requires a public deployment with user login. A local recording covers the demonstration item only. The project still needs live integration evidence and measured student outcomes.

## Three-week review gates

| Week | First gate | Second gate |
| --- | --- | --- |
| 1 · Discovery and data | [14/16](discovery/validation.md) clears the 12-point threshold. Initial infrastructure preceded formal sign-off. | [Baseline saved](../evals/results/a9/report.json) for 25 cases. Scoring coverage remains incomplete. |
| 2 · First workflow and deployment | A participant still needs to see the workflow with their own tool. | A student still needs to try the hosted version with login. |
| 3 · Iteration and handover | The paired metric needs a measured result after feedback. | The recorded mock interview and its outcome are pending. |

## Submission materials

| Item | Available evidence | Remaining work |
| --- | --- | --- |
| 1. Public repository and local setup | [History](https://github.com/shivamkr1353/Placement_Copilot/commits/main/) · [Quick start](../README.md#run-the-rehearsal) · [Setup check](#clean-setup-check) | Repeat on a second machine with a fresh dependency cache. |
| 2. Live access or private-data recording | [Local recording using synthetic notices](demo/placement-copilot.mp4) | Authenticated cloud URL and demo account. |
| 3. Two-minute demo | [MP4 with on-screen explanations](demo/placement-copilot.mp4) | The portal and Notion are simulated. |
| 4. One-page case study | [One job, two deadlines](case-study.md) | Add measured student outcomes after the pilot. |
| 5. Discovery material | [Decision record](discovery/validation.md) · [Problem statement](discovery/problem-statement.md) | Provide consent-cleared, anonymised session notes in the submission folder. Private originals stay outside Git. |
| 6. Evaluation report | [Versions, metrics and failures](../evals/REPORT.md) | Extend the scored sample to at least 50 cases per version and independently review labels. |
| 7. Architecture | [Running system diagram](handover.md#what-works-locally) · [Future design](architecture.md) | The diagram in the handover describes the current runtime. |
| 8. Runbook and limitations | [Local operation](local-setup.md) · [Notion recovery](notion.md#recovery-and-limits) · [Rollback](handover.md#production-and-rollback) | Rehearse recovery on the deployed service. |

The submission also needs proxy customer confirmation or an accurate account of mentor participation. The mentor selected Notion. A student trial, confirmation of use and the recorded mock interview remain outstanding.

## Ten requirements and their evidence

| Requirement | What a reviewer can verify | Status |
| --- | --- | --- |
| 1. Discovery | [Two written accounts and a 14/16 assessment](discovery/validation.md) informed the agreed time and quality measure. Initial infrastructure work preceded formal discovery closure. | Documented with a sequencing caveat |
| 2. Realistic data | [50 development notices](../evals/development.jsonl), [provenance](../evals/manifest.json), [cleaning rules](../backend/app/notice.py) and [input tests](../backend/tests/test_api.py). | Synthetic examples available |
| 3. Existing system | [RecruitSage capture](../extension/src/reader.ts) uses active-tab access. [Notion OAuth](notion.md) includes mapping, retries and reconciliation. | Verify live consent and the students' existing workflow |
| 4. AI component | [Structured research](../backend/app/research.py) and a [bounded role-revision tool](../backend/app/alumni.py) with [adapter tests](../backend/tests/test_alumni.py). | Separate command-line workflow, live provider path unverified |
| 5. Evaluations | [85 labelled cases and two recorded checkpoints](../evals/REPORT.md). Both scored the same 25 cases. | Partial coverage |
| 6. Guardrails | [Client review](../extension/src/NotionPanel.tsx), [approval checks](../backend/app/notion_routes.py) and [uncertain-write tests](../backend/tests/test_notion.py). | Tested locally with simulated writes |
| 7. Deployment | [CI](../.github/workflows/backend.yml) runs on pushes and pull requests. [Passing run at 24c3a3b](https://github.com/shivamkr1353/Placement_Copilot/actions/runs/52148252433) includes Docker readiness. | Public login and hosting open |
| 8. Observability | [Structured logging](../backend/app/observability.py), [provider events](../backend/app/alumni.py) and [Notion retries](../backend/app/notion_api.py). | Actual model pricing and a live error tally open |
| 9. Iteration | [Capture problem and regression tests](case-study.md#what-changed-after-a-real-capture). | Owner feedback recorded. Participant feedback and paired results open |
| 10. Impact and handover | [Timing protocol](discovery/baseline-measurement.md), [demo and operations](handover.md). | No paired time-saving claim yet |

## Review rubric

| Review area | Weight | Start here |
| --- | ---: | --- |
| AI quality and evaluations | 20 | [Failure analysis](../evals/REPORT.md#where-the-system-fails) and [tool behaviour](alumni.md) |
| Discovery and framing | 15 | [Who needs the brief](discovery/problem-statement.md) |
| Iteration and impact | 15 | [What changed](case-study.md) and [how to measure time saved](discovery/baseline-measurement.md) |
| Data handling | 10 | [Provenance and leakage checks](../evals/README.md) |
| Integration | 10 | [Notion setup and simulation](notion.md) |
| Guardrails and safety | 10 | [Approval and recovery tests](../backend/tests/test_notion.py) |
| Deployment and observability | 10 | [Container configuration](../compose.production.yaml) and [operations](handover.md#production-and-rollback) |
| Communication | 10 | [Video](demo/placement-copilot.mp4) and [case study](case-study.md) |

Weights come from the three-week programme rubric. The reviewer assigns the score.

## Clean setup check

A Windows run took **30.194 seconds** from extracting a tracked project archive through a passing synthetic rehearsal. It used the 24c3a3b archive with the simulator readiness change, a new virtual environment, locked dependency installation, extension build and headless Chrome. Python, uv, Node, Chrome and local package caches were already available. Cloning, installing prerequisites, loading the unpacked extension manually and authorising a workspace were outside the timer.

The initial trial timed out waiting for the first brief. An immediate retry passed. The [simulator](../backend/tests/notion_demo.py) now reports startup explicitly and the [test](../extension/tests/notion-demo.mjs) waits for it before opening the browser. The original timeout cause remains unconfirmed.

## Ownership and assistance

The project owner supplied the placement workflow and reported the capture problem. The mentor specified Notion. Codex assisted with code, synthetic examples, regression tests, documentation and the recording. The developer is responsible for explaining the evidence checks, approval boundary and recovery path during review.
