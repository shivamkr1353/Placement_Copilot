# Notion setup and rehearsal

The extension and local FastAPI server support an optional Notion connection. The default backend does not register the Notion routes. The only automated evidence here uses synthetic data and simulated provider responses. No live workspace or participant result has been recorded.

## Run the rehearsal without an OAuth app

Use Python 3.13, uv, Node 22.17 and desktop Chrome. From the repository root in PowerShell, run

```powershell
Set-Location backend
uv sync --locked
uv run --locked pytest tests/test_notion.py -q
Set-Location ../extension
npm.cmd ci
npm.cmd test
node --test tests/notion-demo.mjs
```

The last command runs the built panel in headless Chrome and routes its requests through a Python FastAPI test client. It uses a synthetic listing, simulated Chrome identity and tab APIs, and an in-memory Notion simulator with a temporary SQLite journal. No server port or provider key is needed.

The automated test first supplies a file with an unmatched role. After both tracks match, the page gives 29 Dec at 9 am and the file gives 27 Dec at 9 am. The preview withholds the deadline. The first decline leaves the simulator empty. The test approves only the remaining content, simulates a lost page-creation response and checks the resulting page count. It then adds a synthetic personal note, changes the notice to 29 Dec and approves the new preview. The final checks require one company page, one application, the corrected deadline and the untouched note.

## Configure an optional live check

Use a controlled workspace without real student records. Run a single backend process on loopback. Keep the same backend working directory and receipt database across restarts. This local pilot has no distributed locking or hosted identity service.

1. Build the extension using the [README](../README.md#try-the-chrome-side-panel). Load or reload `extension/dist` at `chrome://extensions` and copy the extension ID. The extension needs Chrome's [identity permission](https://developer.chrome.com/docs/extensions/reference/api/identity) for the interactive consent window.
2. Configure a Notion [public OAuth connection](https://developers.notion.com/guides/authorization/overview) for the controlled test. Request read, insert and update content capabilities. Register `https://<extension-id>.chromiumapp.org/notion` with the actual ID and no trailing slash. Keep the client secret exclusively on the backend.
3. Create two dedicated databases. Give each one a clearly named data source. Use the following property names to preselect mappings, or choose distinct compatible properties manually. Notion's [data-source model](https://developers.notion.com/reference/query-a-data-source) distinguishes a database container from the source that defines its columns.

| Data source | Title | Text | URL |
| --- | --- | --- | --- |
| Applications | company | role, cycle, key, deadline, stipend, compensation, source, revision | research |
| Companies | company | key | None |

4. Each listed Text name is a separate Notion text property. Keep notes and application status in their own student-managed columns. Use text for dates and pay so incomplete dates, units and conversion conditions survive. Reserve the key columns for the app. Grant the connection access to both destinations during consent.
5. Create `backend/.env` from [the example](../backend/.env.example) only if the file does not exist. Set these values locally. Never commit the file or paste the secret in chat.

```dotenv
COPILOT_EXTENSION_ID=<32-letter Chrome extension ID>
COPILOT_NOTION_CLIENT_ID=<OAuth client ID>
COPILOT_NOTION_CLIENT_SECRET=<OAuth client secret>
COPILOT_REQUEST_TIMEOUT_SECONDS=30
```

6. From `backend`, run `uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log`. The Notion client pins API version `2025-09-03`. The server validates the extension origin, consumes a short-lived OAuth state once, and holds the provider token in memory. It never sends that token back to the panel. Reconnect after a restart, revoked access or a 30-minute session expiry.

## Review and decide

Open one stable job, include linked material and confirm the brief. A settled capture with a posting fingerprint, supported employer and role, and no unread source can show the Notion section. Local saving and resume comparison remain independent.

1. Choose **Connect Notion**. Verify the workspace and select distinct application and research sources. Choose **Load properties**, check all mappings and enter a cycle such as `2026-27`. Keep that cycle spelling consistent on later scans.
2. Optional public references can include up to three LinkedIn profile URLs without tracking parameters and one dated public interview source. Review consent, campus, role and topic yourself. The topic must match a listed skill. The service does not fetch or verify the supplied URLs. The research page labels employment uncertainty. Never include private notes, a resume or a connection draft.
3. Choose **Preview Notion changes**. The backend reads schema, matching rows and relevant blocks. Review the old and proposed values, company section, citations, withheld fields and sharing risk. The link placeholder refers only to the company page about to be created. Check that employer, role, posting and cycle identify this application. Do not proceed if the portal reuses a path for multiple listings or distinguishes them only by query string.
4. **Decline** cancels the preview. **Save to Notion** approves the displayed changes once for five minutes or until the session expires. The server rechecks the destination before writing. A later revision always requires a fresh preview. One company page can hold separate role sections. The panel exports the reviewed brief and explicitly supplied public references. It does not automatically publish separate research runs.
5. **Disconnect** ends the local session. Use Notion's own connection settings to revoke workspace access. A private local snapshot is separate from the Notion copy.

## Recovery and limits

| Situation | What to do |
| --- | --- |
| Notion controls are missing after an extension update | Reload the existing unpacked extension in chrome://extensions, reopen its panel and scan the individual job again. Keeping the same extension ID preserves the registered redirect URI. |
| The brief withholds company or role | Review the cited portal and document lines. Check the actual employer and whether the role headings belong to one posting. Use the official listing or an updated document and create a new brief. |
| A preview is ready for the first live test | Check the workspace, both destinations, company, role and cycle. A preview reads the workspace. Stop there if you only want to verify the connection and mappings. |
| No destinations or missing columns | Check access to both sources and the property types. Reconnect after changing access. |
| A disputed deadline | Leave the existing deadline untouched. Obtain the corrected source, rescan and approve a fresh preview. |
| Timeout or interrupted save | Use **Check save status**. Inspect verified steps. Open a fresh preview to reconcile remote values. Never manually repeat a create while its outcome is unclear. |
| Ownership conflict, edited block or duplicate key | Stop and review the destination. Preserve student edits. Do not clear the journal or delete markers to force an update. |
| Throttling | Wait for the [provider delay](https://developers.notion.com/reference/request-limits). Safe reads have at most three attempts. Mutations have no automatic replay. |

The ignored `backend/.notion-local/receipts.sqlite3` stores operation IDs, remote IDs, fingerprints and pending flags. Protect this file and keep it with the same installation. It contains no OAuth tokens or raw report text. The journal marks intent before dispatch. A later matching read can confirm the step after a restart. If the outcome cannot be established, writes remain blocked pending manual reconciliation. Operation status itself is session-local.

This pilot bounds individual rich text values to 2,000 UTF-16 units, searches and child listings to three pages, and each request to 50 provider calls and the configured deadline. A manual edit to managed content can block a whole preview. Omitted fields and older sections are never automatically deleted. Notion does not provide a transaction across all these steps, so concurrent remote edits remain a risk. The standard Docker example does not configure Notion or mount a persistent receipt directory. Use the loopback setup above for the pilot.
