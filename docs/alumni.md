# Alumni research for one job

In a private interactive PowerShell terminal at the repository root, run

```powershell
Set-Location backend
uv sync --locked
uv run --locked python -m app.alumni_preview
```

Enter only the public college, employer and designation for the selected job. Exclude student names, identifiers, resume content and private portal details. Review the two links and open either search yourself. A draft is optional. Enter a short approved introduction, review the text and edit it yourself on LinkedIn. Nothing is sent automatically. Avoid terminal recording and clear scrollback after use.

## Optional provider setup

Use process environment variables from your secret manager. The preview does not read a dotenv file. Leave keys unset for manual mode.

| Variable | Purpose |
| --- | --- |
| `BRAVE_SEARCH_API_KEY` | Authorized [Brave Web Search](https://api-dashboard.search.brave.com/documentation/services/web-search) account |
| `ALUMNI_SEARCH_CENTS` | Conservative whole-cent upper bound per search under your plan |
| `OPENAI_API_KEY` | Optional [Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) access for one filtered designation revision |
| `ALUMNI_REVISION_CENTS` | Required with the model key. Round up the full call cost including input, tool schema and up to 64 output tokens |

Check account terms and rates before enabling. Type `SEARCH` to approve one run. The five-cent estimate cap depends on those configured bounds. The preview makes at most four searches and one model call within eight seconds, with two seconds per call. An empty section can retry once with an approved title synonym. Provider failures leave the manual links and completed results available. After a rate limit, wait for the provider's reset before running again.

The preview checks public search snippets for matching terms and shows up to five links per section. Mentions alone cannot confirm employment, attendance or an interview process. Open the source to verify the author and context. No LinkedIn page is fetched by the program.

For an offline check, run `uv run --locked pytest tests/test_alumni.py -q` from `backend`. Synthetic responses demonstrate an empty BI post search followed by a tool-selected Business Intelligence query. Live provider behavior remains unverified.
