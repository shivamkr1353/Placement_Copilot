# Placement Intelligence Copilot

**Under development · Discovery complete.** The backend exposes service checks and local API documentation. Notice cleaning is available as a Python function. No placement data or external credentials are required.

The project explores whether students can spend less time researching a campus job while keeping deadlines, eligibility and pay traceable to their sources.

The proposed Chrome extension would help a student review one RecruitSage listing, check supporting evidence and compare saved roles. If a notice changes, the student could inspect the differences before approving any update to a personal tracker.

Planned LinkedIn research includes finding relevant alumni and public posts, linking to sources and flagging uncertain employment. Students could open a prefilled search or review a personalised connection note and send it themselves on LinkedIn.

The project mentor selected Notion for the external integration. Students would review application details and linked company research before choosing **Save to Notion**. Updates would preserve personal notes. Whether this improves on existing tools remains a pilot question.

## Discovery

1. Read the [problem statement](docs/discovery/problem-statement.md) for the assumptions to test.
2. Use the [interview template](docs/discovery/interview-template.md) to observe a recent application.
3. Follow the [baseline checklist](docs/discovery/baseline-measurement.md) to time the manual task and check accuracy.

Keep completed forms and private materials out of Git. No pilot results are available yet.

The [validation plan](docs/discovery/validation.md) separates reported experience from measured outcomes. The [system design](docs/architecture.md) and [verification plan](docs/verification.md) describe proposed work only.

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

Health returns 200 with `ok` if the process responds. Readiness returns 200 with `ready` after startup or 503 while unavailable. There are no downstream dependencies to probe yet.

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

Compose enables documentation for local development. The standalone image defaults to production with documentation disabled. The [CI workflow](.github/workflows/backend.yml) defines lint, format, test, container build and readiness checks for pushes and pull requests.
