# Placement Copilot | One-page case study

## User and proxy customer

The target user is a TIET student deciding whether to apply to a campus drive and preparing for its assessments. Two students contributed discovery responses and later completed work using Placement Copilot. A written participant confirmation is pending. [Discovery notes](discovery-notes.md)

## Problem

A placement notice can establish eligibility and deadlines. A student may still need to compare compensation terms, prior campus drives, company research, and interview topics across several sources. The project tests whether a brief next to the notice can make that review easier while preserving source context and marking gaps.

## Discovery summary

Two students described a workflow that starts with the placement notice and branches into searches for interview accounts, alumni, and compensation details. Both struggled to verify campus-specific information across platforms. They reported spending approximately 60 minutes and 45 minutes on separate manual research tasks. Agreement on the success metric is pending. [Discovery notes](discovery-notes.md)

## Solution

A Chromium side panel captures a supported placement notice or accepts manual company and role details. The TypeScript backend combines campus records and company research into a brief covering compensation, risks, hiring history, and interview preparation. Students can check the extracted details, inspect available sources, and ask follow-up questions in streaming chat.

## Current measured results

| Evidence | Status |
| --- | --- |
| Local verification | Backend health, campus matching, and a sample PDF upload passed. Reports and streaming chat rendered with simulated responses. An unpacked release preview showed the first-run data disclosure and had client analytics disabled. |
| Product walkthroughs | Student A completed their task in 4 minutes, observed by the project owner. Student B completed their task in 3 minutes, as reported by the project owner. [Evidence and comparison limits](discovery-notes.md#product-walkthrough-timings) |
| Grounded task completion rate | `TBD — pending live eval` for both v1 and v2. |
| Live response latency, operating cost, and adoption beyond the walkthroughs | `TBD — pending live eval` for each. |
| Time saved | TBD pending confirmation that the earlier manual tasks and product walkthroughs are comparable. |

## Next steps

Follow up with the participants to confirm the success metric, document what they completed, and obtain written feedback. Run the labeled comparison and record a two-minute demo with synthetic data. AWS deployment is paused while access is restored. HTML-parser advisories, live AI verification, the production extension ZIP, and Chrome Web Store submission remain pending. [Eval report](eval-report.md) · [Runbook](runbook.md)
