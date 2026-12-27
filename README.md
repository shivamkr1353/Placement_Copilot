# Placement Intelligence Copilot

**Local prototype.** A Chrome side panel captures one job for review. FastAPI turns the approved excerpts into a source-backed brief using rules. The page-only workflow has been checked on one live RecruitSage listing.

Start with the [handover, demo and recovery guide](docs/handover.md). The project runs locally. Live Notion, cloud deployment and a participant demonstration remain unverified.

The project explores whether students can spend less time researching a campus job while keeping deadlines, eligibility and pay traceable to their sources.

The current brief stays in memory unless you save a private report. The extension can compare two saved reports offline and check a revised listing on request.

The [local alumni preview](docs/alumni.md) offers prefilled LinkedIn searches and a private draft. Optional public search adapters have been tested with simulated responses. This preview runs separately from the extension.

The mentor selected Notion for the external integration. The [Notion setup and rehearsal](docs/notion.md) covers the optional OAuth connection, read-only preview, explicit approval and recovery. The panel and API have been tested together with a simulated workspace. Live authorization, live writes and usefulness to students remain unverified.

## Discovery

1. Read the [problem statement](docs/discovery/problem-statement.md) for the assumptions to test.
2. Use the [interview template](docs/discovery/interview-template.md) to observe a recent application.
3. Follow the [baseline checklist](docs/discovery/baseline-measurement.md) to time the manual task and check accuracy.

Keep completed forms and private materials out of Git. No pilot results are available yet.

The [discovery record](docs/discovery/validation.md) separates reported experience from measured outcomes. See the [system design](docs/architecture.md) and [verification plan](docs/verification.md) for the proposed product.

The [synthetic evaluation dataset](evals/README.md) contains 50 development notices and 85 evaluation cases. The [A9 baseline](evals/results/a9/report.json) and [T4 checkpoint](evals/results/t4/report.json) produced identical predictions on 25 cases. Field F1 was 0.4889 across 15 notices. Conflict detection F1 was 0.8333 across 10 cases. The scorer run did not cover the other 60 cases. Draft labels need independent review. These offline checks do not measure student time savings or live portal accuracy.

## Run the backend on Windows

From the repository root with Python 3.13 and uv installed, run in PowerShell.

```powershell
Set-Location backend
uv sync --locked
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [Swagger UI](http://127.0.0.1:8000/docs) or [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). Stop with Ctrl+C. The app logs route templates and request IDs. Keep Uvicorn access logging off to avoid recording raw URLs.

Defaults work without a file. For overrides, copy [backend/.env.example](backend/.env.example) to `backend/.env` if absent. Process variables take precedence. Set `COPILOT_ENVIRONMENT` to development, test or production, `COPILOT_DOCS_ENABLED` to true or false and `COPILOT_REQUEST_TIMEOUT_SECONDS` to a positive number up to 120. Production always disables documentation. Use the exact paths below without trailing slashes. Restart after changes.

In another PowerShell window, check the running service.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/ready
curl.exe -i http://127.0.0.1:8000/missing
```

Health returns 200 with `ok` if the process responds. Readiness returns 200 with `ready` after startup or 503 while unavailable. It does not check optional external services.

## Try the Chrome side panel

Leave the local backend running. From the repository root in another PowerShell window, use Node 22.17 and desktop Chrome.

```powershell
Set-Location extension
npm.cmd ci
npm.cmd test
```

The test command builds the unpacked extension and runs synthetic checks. For a build alone use `npm.cmd run build`.

1. Open `chrome://extensions`, enable Developer mode and choose **Load unpacked**. Select `extension/dist`. Reload the extension after rebuilding.
2. Open one job at [RecruitSage](https://recruit.thapar.edu/), expand its sections, click the extension icon and select **Scan job**. A jobs grid should be rejected. If the reader cannot identify a single job, it stops.
3. Review the page alone or choose **Read View link**. The optional request accepts a direct, same-origin text or PDF link without credentials, redirects or query parameters. For restricted links, select a permitted local file or paste the text. The limits are 2 MB, 20 PDF pages and 50,000 characters per source. Scanned images require manual transcription.
4. Check each excerpt against the notice and remove private material at the source before scanning. Edits preserve originals. Discard a preview containing sensitive text. **Confirm & create brief** sends the reviewed excerpts and corrections to `POST /api/v1/briefs` on loopback. Conflicts stay visible with their citations and no decided value.
5. If the brief has a verified required skills list, select **Compare resume lines**. Paste up to 12,000 characters of relevant experience without identifiers and select **Check evidence**. Use this separate input only. The job document and job text controls above are for notices and their contents can be submitted with the brief.

The comparison runs locally, even offline. It looks for literal skill names in sentences describing work and can miss synonyms or misunderstand context. Check the suggested line numbers against the lines you pasted. An unmatched skill means the excerpt lacked clear evidence. The input clears after comparison. **Clear private fit**, switching tabs or changing the brief removes the private results. Use a separate browser profile on shared devices. This prototype has no authenticated student accounts.

### Save and compare two roles

Under **Private reports**, choose **Open saved reports**. Set a unique passphrase of at least 12 characters, then select **Save this report**. The first save creates an encrypted collection in the extension's local storage for this Chrome profile. Keep the passphrase safe. There is no recovery, account sync or backup. Clearing extension data or removing the extension can erase the collection.

Use **Discard & start over** to leave the current preview and scan the second job. Previously saved reports remain available. Unlock again after switching tabs. Save the second brief, then choose two different reports. Shared required skills use exact case-insensitive terms with a citation for each job. Stipend and compensation retain their original units and conditions. Missing or disputed amounts are never counted as zero.

Only supported brief fields and their source references are saved. A verified employer and role are required. Unread documents are flagged. Resume comparisons and unsupported corrections stay out. Use **Lock reports** before stepping away and discard any active job preview separately. No Notion write is performed.

### Check a revised notice

Open the original job and expand the details. Unlock the collection, select the saved role as **Report A** and choose **Rescan report A**. Include the same document sources, review the capture and select **Confirm & create brief**. The panel compares cited values and ignores case, extra whitespace, trailing periods and line number changes. Check **Saved** and **Rescan** for any changed fields.

New reports include a fingerprint of the job URL path. The path can be shared by multiple listings and older reports lack a fingerprint. Verify the posting and placement cycle yourself before approving **Review replacement**. Approval replaces only the selected encrypted snapshot. There is no version history. Choose **Keep saved version** to leave it as is.

If the read fails or evidence is missing, disputed or incomplete, freshness remains unknown. The saved facts stay available. Reopen the original listing, restore any missing sources and choose **Retry rescan**. A missing field is never treated as a confirmed deletion.
5. If submission fails, keep the original tab and panel open, restore connectivity or restart the backend and retry. Closing the panel loses the draft. There is no external save.

The reader uses the active tab after a toolbar click. If Chrome requests temporary tab access, click the extension icon while viewing the job and scan again. Automated browser tests use synthetic pages and simulated Chrome extension APIs. The reader cannot see unloaded sections. Line numbers refer to extracted text, and the rules may miss or misclassify facts. Check dates and conditions manually.

### Error contract

The missing route returns 404. Example body with a placeholder ID:

```json
{"code":"not_found","message":"Check the requested address.","retryable":false,"traceId":"<request-id>"}
```

Match `traceId` to the response's `X-Request-ID` and the log's `request_id`. Use `code` for UI decisions and `message` for display. End loading and keep edits. Correct invalid input (422) or a wrong method (405). For a retryable read (503 or 504), offer retry and respect Retry-After when present. For unexpected errors (500), display the request ID for support. Never replay an uncertain write automatically.

### Clean a notice locally

Run this synthetic example from `backend` in PowerShell.

```powershell
uv run --locked python -c "from app.notice import clean_notice; print(clean_notice(dict(source='page', company='Example Labs', role='Data Intern', deadline='19 Aug', stipend='INR 20000-25000/month', account_id='synthetic')).model_dump_json(exclude_none=True))"
```

Pass one job's separated fields to `clean_notice`, never a raw portal page. Use `page`, `file` or `paste` for the source. The function cleans spacing and preserves date precision, pay ranges, eligibility wording and conditional terms as text. Missing values and placeholders such as TBD become null. It does not infer amounts or validate calendar dates.

Unexpected keys are dropped. Recognised private lines and personal badges are removed, and common email addresses, phone numbers and web links are masked. Check `warnings` for `ignored_fields`, `redacted` or `invalid:<field>`. Non-text or oversized optional fields (over 50,000 characters) are omitted. Missing or invalid source, company or role raises `NoticeError` with code `invalid_notice`. Correct the input before retrying.

Pattern matching cannot reliably identify every name, identifier or contact format. Inspect results before sharing. Use only synthetic or approved redacted test inputs.

### Tests and lint

Run from `backend` without starting a server.

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest -q
```

### Docker alternative

With Docker Desktop running Linux containers, stop any local server on port 8000. From the repository root run:

```powershell
docker compose up --build --wait
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/api/v1/ready
docker compose down
```

Compose enables documentation for local development. The standalone image defaults to production with documentation disabled and requires a service bearer token for private endpoints. See the [production runbook](docs/handover.md#production-and-rollback). The [CI workflow](.github/workflows/backend.yml) defines lint, format, test, synthetic rehearsal, container build and readiness checks for pushes and pull requests.
