# Placement Copilot | One-page case study

## User and proxy customer

The target user is a TIET student deciding whether to apply to a campus drive and preparing for its assessments. Two students contributed discovery responses and expressed interest in trying the project. A follow-up product-use confirmation is pending. [Discovery notes](discovery-notes.md)

## Problem

A placement notice can establish eligibility and deadlines. A student may still need to compare compensation terms, prior campus drives, company research, and interview topics across several sources. The project tests whether a brief next to the notice can make that review easier while preserving source context and marking gaps.

## Discovery summary

Two students described a workflow that starts with the placement notice and branches into searches for interview accounts, alumni, and compensation details. Both struggled to verify campus-specific information across platforms. They reported spending approximately 60 minutes and 45 minutes on separate manual research tasks. These are self-reported baselines. Comparable timings with Placement Copilot and agreement on the success metric are pending. [Discovery notes](discovery-notes.md)

## Solution

A Chromium side panel captures a supported placement notice or accepts manual company and role details. The TypeScript backend combines campus records and company research into a brief covering compensation, risks, hiring history, and interview preparation. Students can check the extracted details, inspect available sources, and ask follow-up questions in streaming chat.

## Current measured results

| Evidence | Status |
| --- | --- |
| Local verification | Backend health, campus matching, and a sample PDF upload passed. Reports and streaming chat rendered with simulated responses. An unpacked release preview showed the first-run data disclosure and had client analytics disabled. |
| Grounded task completion rate | `TBD — pending live eval` for both v1 and v2. |
| Live response latency, operating cost, adoption, and time saved | `TBD — pending live eval` for each. |

## Next steps

Follow up with the participants to confirm the success metric and observe them using the side panel. Run the labeled comparison, record a two-minute demo with synthetic data, and obtain proxy customer or mentor confirmation. AWS deployment is paused while access is restored. HTML-parser advisories, live AI verification, the production extension ZIP, and Chrome Web Store submission remain pending. [Eval report](eval-report.md) · [Runbook](runbook.md)
