# Placement Intelligence Copilot

Build this project with the student one reviewable change at a time. Read BUILD_PLAN.md if present. Treat the plan as a backlog. Work on the requested item only. If asked to begin without a selected task, start with the first unmet discovery item.

## Before making changes

- Inspect the current directory, repository status, active branch, existing instructions, recent history and relevant tests. Protect unrelated edits. In a new repo with no commits, handle the empty history normally.
- State the student problem, the expected observable behaviour, and the check that will establish it. Explain one meaningful design choice in plain language.
- Before product implementation, check for anonymised notes from at least two discovery sessions, an agreed success metric and a documented problem score of at least 12/16. If missing, work on discovery materials only. Never invent a participant, quote, score, observation or timing. Distinguish synthetic examples from pilot data.
- Prefer the smallest implementation that proves the behaviour. Do not scaffold future features just to populate the repository.

## Product boundaries

- A student opens a single RecruitSage job. Capture loaded job sections, including below the fold. Ignore list pages, account identifiers, application outcomes and other listings.
- Analyse inline JDs without an upload. Offer an optional linked document when present. If it cannot be read with permission, support an explicit file selection or pasted text. Label unread sources. Keep original facts and corrections separate.
- Build an evidence-backed brief, private resume fit, saved comparisons and change detection. Notion is the mentor-mandated external integration. Document existing tools independently, test usefulness with students and keep the FDE existing-system requirement open until supported by evidence.
- Use Notion OAuth and a student-selected placement database. Preview the destination, properties and research content. Require explicit approval for each save or revision. Update only approved, managed content, preserve student notes and reconcile uncertain writes before retrying. Keep credentials and private content out of logs.
- Keep interview history, campus evidence, employee reviews, alumni lookup, business research and verification scoped to the job. Use authorised inputs, cited claims and bounded tool calls. Keep permissions and side effects outside model control.
- Agent 4 may use permitted web search APIs for publicly indexed LinkedIn profiles and posts, offer prefilled searches and draft personalised connection requests for manual use. Cite sources and flag unverified current employment. Never scrape authenticated pages, store unnecessary personal data or send requests or messages.
- Exclude practice assessments, voice interviews, scheduling, automatic applications, in-app messaging and placement-cell dashboards.
- Never commit credentials, session cookies, signed URLs, raw portal pages, personal resumes, student identifiers, private interview records or sensitive logs. Use synthetic or approved redacted fixtures. Validate privacy before the first push.

## Graceful fallback and error handling

Every feature must define and test its failure and recovery paths before acceptance. Apply these rules to the layers the feature touches, including the extension and private web interface. Use the simplest handling that protects the student's work.

- Backend: catch exceptions at service boundaries. Return an appropriate HTTP status and a structured error with a stable code, safe message, retryable flag and trace ID. Log the failure and recovery outcome without private payloads. Never expose stack traces to students.
- Set timeouts and an overall deadline. Retry only safe, transient failures with capped attempts and exponential backoff. Respect provider retry delays. Reconcile uncertain writes before retrying and use idempotency keys to prevent duplicates.
- If an agent, LLM, API or other dependency fails, keep supported results and label missing sections. If nothing usable remains, explain how to recover. Block unsafe actions when access, verification or approval is uncertain.
- Frontend: distinguish loading, empty, offline, partial and error states. Handle rendering and asynchronous failures. End loading on success, failure, timeout or cancellation. Keep inputs and successful results visible within the authorised session. Explain what happened and offer a safe retry or alternative. Never leave a blank screen, unhandled error or endless loader.
- Test relevant failures and recovery alongside the successful path. Verify what survives, what the student can do next and which side effects must never occur.

## Each work session

1. Establish a relevant test or reproducible manual check. For a bug, show the failure first where feasible. For documentation, validate accuracy, links and absence of sensitive details.
2. Implement the requested behaviour and its tests together. Keep existing tests meaningful. Update setup instructions when they change. Run the relevant checks and record actual results. Never claim an unavailable live integration passed on the basis of a mock.
3. Inspect the diff. Explain the main logic, a limitation, why the design was chosen, and how the student can reproduce it. Include one short question that checks understanding. Do not automatically implement the next item.
4. If review is requested before committing, leave the changes uncommitted until approval. If the user has authorised commits, stage only reviewed paths, inspect the staged diff and run git diff --cached --check. Commit a coherent, working change with its tests. Use the actual change as the subject.
5. Push only to the authorised remote and branch. Check the target first. Do not force-push, alter authorship or dates, split finished work into artificial commits, or create empty commits. Never discard user changes to make a check pass.
6. Report what changed, actual tests, skipped checks, commit ID if created, push status, CI status if observed, and one next task. Keep local commits, remote pushes and passing CI distinct.

## Evidence for the evaluator

- Keep the same labelled evaluation set and scorer for two real checkpoints. Record source revision, data version, model configuration, quality, failure cases, latency and cost. Retain regression tests for feedback-driven fixes.
- Use the project's truthfully measured outcomes in the README. Document AI assistance and human decisions accurately. Be prepared to explain any function.
- The demonstration should show a conflicting deadline, a withheld update, a corrected notice and an approved write that preserves the student's notes.
