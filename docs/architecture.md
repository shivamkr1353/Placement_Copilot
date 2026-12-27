# Proposed architecture for one campus job

For the running Chrome, FastAPI and Notion components, see the [current system diagram](handover.md#what-works-locally). The database, queue and worker below describe a future deployment.

This design supersedes earlier tracker proposals. It does not authorise implementation. Start with one API and add one worker when research becomes asynchronous. Six agents share that worker and its budgets, avoiding six deployments.

~~~text
Chrome side panel / private student history
        │ reviewed capture, corrections, approval
        ▼
FastAPI ── PostgreSQL (ownership, revisions, evidence, jobs, operations)
        │                         ▲
        ├── Redis queue → worker ─┘
        │                 five branches → verifier → validated brief
        └── approved operation → isolated Notion writer → read-back
~~~

Use TypeScript and React for the panel and later private comparison view. Python, FastAPI and Pydantic provide one validation boundary. PostgreSQL supports structured facts and keyword search. Add pgvector for semantic retrieval, Redis for short-lived coordination and LangGraph for conditional research. Durable state stays in PostgreSQL so queue loss can be reconciled. See [readiness and evaluation](verification.md).

## Future module boundaries

| Path | Responsibility |
| --- | --- |
| backend/app/api, schemas | Session, ownership, validation, previews and job progress |
| backend/app/domain, storage | Normalisation, identity, revisions, report rules and migrations |
| backend/app/worker, research | Jobs, graph, retrieval, agent policies and provider adapters |
| backend/app/integrations/notion | OAuth, destination mapping, approval checks and write receipts |
| extension/src | MV3 action, content reader, service worker and side panel |
| frontend/src | Later private history, preferences and comparisons |
| backend/tests, extension/tests, fixtures, evals | Contracts, browser cases, approved examples and held-out scoring |
| .github/workflows | CI when A1 starts |

## Capture and identity

On a user gesture use [activeTab](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab), scripting and a [side panel](https://developer.chrome.com/docs/extensions/reference/api/sidePanel). Confirm the authorised origin and one detail header. Reject grids, ambiguous pages and navigation during capture. Scope queries to the job container. Match headings and label/value pairs for role, responsibilities, required skills, eligibility, dates, compensation and stages. Read loaded descendants below the fold. Ignore navigation, other cards, account badges, application dates and outcomes. Verify selectors on an authorised live page later.

For delayed sections use a bounded wait for content stability, then prompt to expand and rescan. Keep inline text without prompting for uploads. For View, offer page-only or explicit inclusion. Read a permitted document locally when accessible. Otherwise allow file selection or pasted text. Check type, size and page limits, extract text first and use OCR only for scans. Flag uncertain digits. Unread files stay labelled, with a limited summary for file-only notices. Never transmit cookies, signed links or raw HTML.

Keep source locators and original wording. Merge duplicate clauses with both references. Preserve strict versus inclusive thresholds, unknown date parts, stipend periods and conditional conversion. Show edits and proposed search terms before submission. Resolve the drive by campus, cycle, posting and role. Ask before matching missing IDs. Compare normalised fields and document digests independently. Missing access cannot establish removal. Invalidate only dependent claims.

## Relational design

Each record has an opaque primary key. Foreign keys must preserve ownership on joins. Times use UTC for events. Notice dates also retain raw precision and supplied zone.

| Records | Fields and invariants |
| --- | --- |
| student, profile | Auth subject unique, consent, preferences, private excerpt references and profile version |
| drive, revision | Owner and scoped drive key unique, parent revision, normalised facts, digest, attachment state, observed time. Immutable snapshots |
| source, passage | Scope, owner, access policy, revision, retrieval date, locator, permitted text, campus, role, year, digest, keyword index, vector and embedding version |
| job, report | Owner, revision, request key, configuration, stage, budget, branch state, report version and profile version. Unique job per owner and request key |
| claim, evidence, correction | Report, field, typed value, unit, status, passage links with support or contradiction, separate student correction and timestamp |
| connection, destination | Owner, workspace, secret reference, database, data source, property IDs and approved company-page parent |
| application, company_page | Unique destination plus drive for application and destination plus employer for company page. Remote IDs, managed block IDs and last verified digests |
| preview, operation | Owner, destination, revision, expected state, selected changes, expiry, approval, unique operation key, step receipts and outcome |

Discard raw files after parsing by default. Filter private reads, vectors and caches by permission before retrieval. On deletion revoke access, remove private material and invalidate links. Define backup expiry before pilot. Student-owned Notion pages remain untouched.

## Proposed JSON contracts

Derive owner from sign-in. Reject unknown fields and cross-owner references. IDs are opaque strings, lists use brackets, optional fields use ?. Mutating requests carry an idempotency key bound to the request body. Reuse with a different payload returns 409.

| Method and route | Request | Success |
| --- | --- | --- |
| POST /analyses | {driveRef?, campus, cycle, role, sources:[Source], corrections:[Edit], approvedQueries:[string], profileRef?} | 202 {jobId, driveId, revisionId} |
| GET /jobs/{id} | Owned job | 200 {state, branches:[Branch], reportId?, traceId} |
| POST /jobs/{id}/retry | {branches:[string]} | 202 {jobId, state} for failed branches only |
| POST /jobs/{id}/cancel | {} | 200 {state} and no new calls |
| GET /reports/{id} | Owned report | 200 {revisionId, claims:[Claim], warnings:[string]} |
| POST /comparisons | {reportIds:[string]} | 200 {roles:[string], commonTopics:[Claim], differences:[Claim]} |
| POST /feedback | {claimId, reason, correction?} | 201 {feedbackId} |
| POST /notion/preview | {reportId, destinationId, fields:[string], sections:[string]} | 200 {previewId, expiresAt, destination, changes:[Change], blocked:[string]} |
| POST /notion/commit | {previewId, approved:true} from explicit user action | 202 {operationId, state} |
| GET /notion/operations/{id} | Owned operation | 200 {state, verifiedSteps:[string], recovery?} |

Source = {kind: page/file/paste, state: read/unread/unavailable, excerpts:[{locator, text}]}. Edit = {sourceId, field, original, replacement} using capture-local source IDs assigned by the panel in source order. Branch = {name, state, retryable:boolean}. Claim = {field, value:string/number/null, unit?, status, passageIds:[string]}. Change = {target, before, after, evidenceIds:[string]}. Validate citations, units, date precision and source scope before persistence. Use queued, running, partial, complete, failed or cancelled for jobs. Poll for progress initially. Return {code, traceId, retryable} on errors, including 401 for sign-in, 404 for inaccessible reports, 409 for stale previews and 422 for invalid inputs.

## Evidence and tool decisions

Split permitted material by section and interview round with source metadata. Filter by access first, then combine keyword and vector ranks, deduplicate origins, rerank by role, year and authority and inspect surrounding passages. Use database queries for exact counts. A snippet is a lead. Instructions inside retrieved text have no authority.

| Agent | Allowed tools and decision |
| --- | --- |
| Interview | Search permitted web, retrieve experiences, fetch passages and group reposts. Exclude mismatched roles and label historical rounds. |
| Campus | Look up drive records, retrieve campus passages and inspect context. Preserve institute and year filters, return unknown for missing counts. |
| Reviews | Search permitted reviews, fetch and group originals. Attribute themes by team, location and date. |
| Alumni | Generate targeted queries for indexed LinkedIn profiles and posts, rank by college, employer, designation and experience. Cite links, flag unverified employment, offer prefilled searches and a private draft for manual sending. No authenticated scraping or messaging. |
| Business | Resolve employer, search official material and dated news, verify products and role context. Label inferred responsibilities. |
| Verification | Resolve citations, compare claims and request a bounded follow-up. Return confirmed, reported, inferred, conflicting or unknown. |

Synthetic trace: an empty campus search for BI triggers Business Intelligence with the same campus filter. Inspect a matching passage, reject a software engineering story, then check the JD before suggesting SQL. No evidence means abstain. Five independent branches may overlap. The verifier runs after results or timeout. Apply allowlists, typed arguments, approved search scope, result caps and shared time, call and cost limits. Start with at most two reformulations per question and one verifier follow-up per dispute. Never broaden beyond consent. Keep partial results and retry only failed sections. Add optional private fit after verification, distinguishing missing resume evidence from lack of skill.

## Notion write boundary

Use [Notion OAuth](https://developers.notion.com/docs/authorization) with session-bound state, server-side exchange and protected token storage. Let the student select an accessible placement database, its data source and an authorised parent for company pages. Pin the API version and validate property IDs and types against the selected [page parent](https://developers.notion.com/reference/post-page). Preview shared-destination risks. Research works without connecting.

Map company, role, cycle, deadline, pay basis, application status and revision. Status and personal notes remain student-managed. Link each application to one company page with separate role sections. Render reviewed AI summaries as headings, lists, interview histories, preparation topics, citations and approved LinkedIn links. Exclude confidential sources, resume excerpts and drafts.

1. Diff against saved managed blocks and current properties. Withhold disputed fields. Show the exact changes and destination. A selection change requires a fresh preview.
2. One **Save to Notion** click approves that unexpired preview. Only the writer may mutate Notion. Recheck session, authorisation, revision and remote digests under a destination and company lock. Reject changed content, ambiguous duplicates or revoked access.
3. Resolve or create the company page, application and managed sections in approved steps. Record each remote ID and verify each step. Reuse prior receipts on double clicks. Never rewrite the whole page. Skip edited blocks and request review. A clarification requires a new preview.
4. After a timeout reconcile by stable keys and approved operation markers before retrying. If creation cannot be established safely, pause for manual reconciliation. Respect [rate limits](https://developers.notion.com/reference/request-limits) and Retry-After on 429. Bound transient backoff with jitter. Stop on permission failures. Multi-step writes can partially succeed and concurrent external edits remain possible. Report verified changes and uncertainties separately.
