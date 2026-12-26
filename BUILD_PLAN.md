# Placement Intelligence Copilot — build and commit plan

A work item is a student-visible improvement, an engineering change or a piece of evidence. Combine inseparable items. Split an item when it contains independently testable behaviour. The FDE guidelines specify no minimum number of commits.

## Getting started

Put AGENTS.md and BUILD_PLAN.md in the repository root. If the repository already has instructions, merge relevant guidance and preserve existing rules. Start a new Codex task there. Keep the actual project specification and private discovery material outside the public repository unless verified safe for release.

### First Codex prompt

> Read AGENTS.md and BUILD_PLAN.md. Start with D1 only. Check the repo, branch and remote. Draft a short project README, a privacy-safe discovery template and a manual timing checklist. Include the two cases where a JD is on the page or available through View. Leave evidence fields blank. Do not implement the app, invent findings, commit or push. Show me the diff and ask me one question about the work.

### Prompt for each later item

> Read AGENTS.md, inspect the current state and work on [item ID] only. State the acceptance check, implement the smallest complete change, run its tests and review the diff for sensitive information. Explain the logic and one trade-off. Leave it for my review without committing or starting another item.

### After reviewing and testing a change

> Commit only the reviewed changes for [item ID] together with their tests. Check the staged diff. Push to the existing authorised feature branch on origin if configured, without force. Show the commit ID and report whether the push and CI actually succeeded. Stop after this item.

For a first push, explicitly identify your GitHub repository and branch. If the environment can only create a pull request, use that workflow. When preserving branch commits on main, choose a merge method that retains them. Avoid one squash of the entire project.

## Acceptance criteria for every feature

Apply the [graceful fallback and error handling rules](AGENTS.md#graceful-fallback-and-error-handling) to every current and future feature. Before building, identify likely failures, what remains usable and the student's next action. Include failure and recovery tests in the same work item. Reuse existing checks where they cover the risk.

- **Backend.** Simulate relevant exceptions, timeouts and unavailable services. Check structured errors, redacted logs, bounded retries with exponential backoff and a definite stopping point. Verify that partial results are labelled and recovery cannot duplicate work or bypass approval.
- **Frontend.** Exercise loading, empty, offline, partial and error states where applicable. Check that a failed request or render leaves a usable screen, preserves permitted edits and results, stops the spinner and explains how to retry or continue another way.
- **Recovery.** Restore the dependency and verify the student can finish without repeating successful steps. If the outcome of a write is unclear, show what was verified and reconcile before offering another save.

## D. Discover and validate

| ID | Change | Ready when |
|---|---|---|
| D1 | Describe the student problem and prepare observation notes | The form records steps, time, tools, risk and consent without collecting identifiers. |
| D2 | Record the first actual student workflow | An anonymised observation shows how a student researched a recent drive and where they kept research and application details, if anywhere. |
| D3 | Validate with a second session | Compare independent accounts, document the agreed metric, checklist and justified score, and separate existing tools from the mandated Notion pilot. Record unresolved integration evidence. |

Suggested metric: median paired minutes saved from opening a listing to saving a factually correct, source-backed brief. Report errors and incomplete attempts separately. The problem must reach the programme's 12/16 gate before implementation. Keep a private record of the real participant and their permission.

During D2 and D3, ask what the student did when a source or tool failed, what work they lost and which fallback helped. Distinguish reported examples from observed recovery.

## A. Establish data and a first working path

| ID | Change | Acceptance check |
|---|---|---|
| A1 | Add a minimal service, local setup, ignore rules and CI | A clean checkout runs a smoke test. A forced exception returns a safe structured error with a trace ID. CI is configured for every push. |
| A2 | Add the notice schema, redaction and cleaning rules | Dates, ranges, stipends and unknown fields survive normalisation. |
| A3 | Assemble permitted examples and a labelled test set | At least 50 messy examples and 50 labelled cases, with provenance and leakage checks. The detailed specification proposes 85 cases. |
| A4 | Add a repeatable scoring command and reference fixtures | A known wrong deadline fails. Labels and test inputs are versioned. |
| A5 | Build click-to-scan for one inline JD | A full job page includes content below the fold, while the jobs grid is rejected. |
| A6 | Handle the View link and file-only notices | Failed reads retain page text and label the file unread. Verify recovery by file selection or paste. |
| A7 | Merge the page and attachment | Duplicate clauses appear once, conflicts retain both sources and personal badges are omitted. |
| A8 | Display an editable capture preview | Nothing is submitted before confirmation. A corrected value retains the original excerpt. An offline submission keeps edits and offers retry after reconnection. |
| A9 | Produce the first source-backed brief and save the baseline | Run the scorer on applicable cases. Record missing features as unsupported, keep denominators explicit and save the code revision. |

## R. Research and verification

| ID | Change | Acceptance check |
|---|---|---|
| R1 | Index permitted campus passages and structured drive records | Retrieval enforces scope, campus, year and role. Exact counts come from records. |
| R2 | Add interview research and keyword plus vector retrieval | Wrong-role results are excluded. An empty query can trigger a bounded reformulation. |
| R3 | Add business research and attributed review themes | Official product facts and employee opinions have different labels. Reposts count once. |
| R4 | Research alumni and public LinkedIn posts for one job | Show why a result matches, link to evidence, flag uncertain employment and let the student open a prefilled search or review a draft. Test the cases below. |
| R5 | Orchestrate parallel research and conditional tool calls | Trace a tool result that changes the next query. On agent timeout or invalid LLM output, show completed sections and retry only the failed branch. Test total failure separately. |
| R6 | Verify each claim against its source | Conflicts block disputed writes. Unsupported conclusions become unknown. |
| R7 | Match optional private resume evidence | Missing evidence is labelled. No private text crosses accounts or enters public search. |

### R4 acceptance checks for Agent 4

- **Search.** Use permitted web search APIs for publicly indexed LinkedIn profiles and public posts about interviews, internships and placements. Given an empty result, demonstrate an LLM tool call that revises the designation using a relevant synonym. Enforce query, time and cost limits in code. Keep private student details out of queries.
- **Match.** Explain which details support a match by college, target company, designation and relevant experience. Link each result to its source. A former internship or stale snippet cannot establish a current job. Show “Current employment unverified” when current evidence is insufficient. Treat posts as attributed experiences and never infer an interview process from a snippet alone.
- **Fallback.** Offer one-click, student-opened LinkedIn searches prefilled for people or posts, including when the API returns no usable results. Label unavailable evidence. Never scrape signed-in pages or bypass access restrictions.
- **Draft.** On request, draft a personalised connection note using student-approved context and supported details. Omit uncertain affiliations. The student reviews, edits and sends manually on LinkedIn. Provide no sending tool or automatic submission. Keep drafts and profile details transient and exclude them from logs. Retain only necessary, permitted citations.

## T. Turn research into action

| ID | Change | Acceptance check |
|---|---|---|
| T1 | Save private reports and compare two roles | Current stipend and conditional annual pay remain separate. Common topics cite their sources. |
| T2 | Rescan a revised notice | A changed deadline produces a difference. Formatting alone does not. A failed rescan retains the last reviewed version and flags freshness as unknown. |
| T3 | Connect Notion and preview changes | Test OAuth, database selection, property mapping, revoked access and a read-only preview in a controlled workspace. |
| T4 | Save approved application details and research | Test first save, revised JD, rejection, stale approval, duplicate clicks and recovery using the checks below. |
| T5 | Demonstrate the complete workflow to a participant | Record what they actually tried, where they got stuck and the improvement requested. |

### T3–T4 proposed Notion workflow

The mentor selected Notion. Test whether the student can authorise a destination and finds it useful against their current workflow. A controlled demonstration alone cannot establish prior use. Keep research available privately if access is unavailable.

1. **Connect and preview.** After OAuth, the student selects an accessible placement database and maps properties such as company, role, hiring cycle, deadline, pay basis, source and JD revision. Flag missing or incompatible properties. Show the destination, sharing risks, old and proposed values and page content before any write.
2. **Organise research.** Link each application to a dedicated company research page. Keep role-specific sections distinct. Format the AI-generated report with headings, lists and citations. Link preparation topics to dated interview experiences with role and campus labels. Include only approved LinkedIn alumni links with employment uncertainty. Exclude private resume details and connection drafts.
3. **Approve once.** A single **Save to Notion** click on the reviewed preview authorises exactly those changes. Bind approval to the student, destination, revision and proposed changes. Recheck access and destination state before writing. Declined, expired or stale previews write nothing.
4. **Update selectively.** Match applications by student, destination and stable drive identity, including role and cycle. On rescan, preview only changed properties and affected report sections. Withhold disputed deadlines until clarified and approved. Preserve student notes, status, other roles and edits to generated text. If ownership or a match is ambiguous, pause for review.
5. **Recover safely.** Track each operation and completed step. Repeated clicks must reuse the same result. Test a timeout after page creation and a partial report update. Reconcile remote state before resuming, verify by reading back and stop if the outcome is unclear. Prevent duplicate applications, company pages and report sections.
6. **Observe failures.** Respect rate-limit retry delays and use bounded backoff for transient failures. Request reconnection for revoked access. Test throttling and retry exhaustion. Log a pseudonymous operation ID, stage, latency, retry count, error category and verified outcome. Exclude tokens, personal details and page contents.

## P. Prove reliability and measured impact

| ID | Change | Acceptance check |
|---|---|---|
| P1 | Trace model calls and tool failures | A redacted trace shows latency, tokens, cost, errors and retries. Unpriced calls are labelled. |
| P2 | Cache authorised research and selectively refresh | Benchmark cold, warm and revised requests. Check isolation and factual quality. |
| P3 | Verify recovery across the UI, API and worker | Repeat timeout, throttling, duplicate request and worker restart tests end to end. Confirm the UI stops waiting, shows verified progress and resumes safely. |
| P4 | Deploy authenticated Docker services | A real cloud URL works from another machine. A clean setup and rollback are documented. |
| P5 | Pilot with students and fix one observed issue | Link anonymised feedback to a regression test and a real fix. Never invent a bug for the history. |
| P6 | Repeat the evaluation and paired student task | Compare the same labelled cases across two revisions. Include coverage, failures, quality and timing. |
| P7 | Complete the handover | Verify setup under ten minutes. Include a two-minute demo, case study, notes, evaluation, diagram, runbook, limitations and participant confirmation. |

## Review before every push

- Can I explain the input, transformation, output and main failure mode without reading an AI answer?
- Did I personally check the behaviour or review the actual test output?
- Which failure did I reproduce, what stayed usable and how did I verify safe recovery?
- Does the diff contain only this change, its tests and necessary documentation?
- Does the commit subject describe what actually changed?
- Have I checked staged content for private files, screenshots, tokens, logs and confidential material?

Example subjects when the corresponding changes really exist

- docs: define the placement research timing checklist
- feat: capture inline job details without application badges
- feat: flag conflicting deadlines across the page and attached JD
- fix: preserve student notes when a job description changes
- perf: reuse company research for deadline-only revisions

## Interview evidence

For important decisions, write down the observed problem, your reasoning, the commit ID, verification command, outcome and limitation. Keep a real baseline from the first suitable implementation. There is no need to build a deliberately weaker product. A commit is a local checkpoint. A push publishes one or more commits. If you use pull requests, check how the merge preserves those checkpoints.

References: the supplied FDE-style project guidelines, especially Mandatory requirements and Submission pack. [Codex project instructions](https://developers.openai.com/codex/guides/agents-md/) and [GitHub pull request merge methods](https://docs.github.com/en/pull-requests/reference/pull-request-merges).
