# Placement Copilot

**AI-Powered Placement Portal & Career Assistant**

Placement Copilot is a Chrome extension for students using the Thapar Institute of Engineering and Technology (TIET) placement portal. Its side panel reads a placement notice or accepts manual job details, then brings company research, campus history, and interview preparation into one brief.

**[Download Placement Copilot v1.4.5 for Chrome](https://github.com/shivamkr1353/Placement_Copilot/releases/download/v1.4.5/placement-copilot-1.4.5-google-sheets.zip)**. This package connects to the hosted AWS backend and includes Gemini access. Saving to Google Sheets requires a Google account on the OAuth test-user list.

1. Extract the ZIP. In Chrome, open `chrome://extensions/` and turn on **Developer mode**.
2. Click **Load unpacked** and select the folder containing `manifest.json`.
3. Open **Placement Copilot** from the Extensions menu and review the data disclosure. Enter a company and role or upload a sample PDF, then choose **Analyze Company** and **Ask AI**. Automatic notice capture requires your own access to the Thapar placement portal.

[Step-by-step screenshot walkthrough](docs/extension-walkthrough.md) · [Watch the full demo video on Google Drive](https://drive.google.com/file/d/1mKNde2FKi8KLraFxSrwGW0QtGl41donM/view?usp=drive_link)

[Run locally](#local-setup) · [Architecture](#architecture) · [Submission checklist](#submission-pack-checklist)

![Placement Copilot results with compensation estimates and interview preparation tabs](assets/store-listing/placement-results-light.png)

*Local preview with a fictional company and simulated results.* [More screenshots](assets/store-listing/README.md)

## Why this exists

A placement notice tells a student when to apply and whether they qualify. Deciding whether to apply and how to prepare can still mean searching through past interview accounts, alumni profiles, company reviews, and salary reports. In two discovery replies, students reported spending 45 minutes and about 60 minutes on separate manual research tasks. Both found campus-specific evidence difficult to verify. [Anonymized discovery notes](docs/discovery-notes.md)

## From notice to placement brief

1. Open a supported TIET notice, attach a placement PDF, or enter the company and role manually.
2. Check the extracted role, eligibility, and compensation before running the analysis.
3. Review the salary estimate, hiring history, interview preparation, alumni searches, and risk flags. Use **Ask AI** for follow-up questions and check the available evidence before making a decision.

In a Sheets-enabled build, use **Save to Google Sheets** to review five placement fields and explicitly save them to a personal tracker. [Google Sheets setup and usage](docs/google-sheets.md)

| Role | Responsibility |
| --- | --- |
| AI | Extracts notice details, synthesizes a company brief, and streams answers using the available context. |
| Application | Handles browser consent in the release preview, request limits, campus lookups, and document parsing. |
| Student | Corrects the extracted details, checks supporting evidence, and decides how to use the brief. |

## What we’ve verified

| Check | Evidence |
| --- | --- |
| Backend | The TypeScript build, health endpoint, and campus matching passed. [GitHub Actions build](https://github.com/shivamkr1353/Placement_Copilot/actions/runs/52285039905) · [Local checks](docs/runbook.md#local-verification-steps) |
| PDF extraction | Gemini filled the employer and role from a fictional PDF on the AWS backend. [PDF endpoint](backend/src/main.ts) |
| Extension preview | The unpacked Chromium preview loaded, displayed its first-run disclosure, and kept client analytics disabled. Reports and streaming chat were checked with simulated responses. [Preview evidence](assets/store-listing/README.md) |
| Student walkthroughs | Two students completed work using Placement Copilot in 4 minutes and 3 minutes. A matched comparison with their earlier manual tasks is pending. [Walkthrough evidence](docs/discovery-notes.md#product-walkthrough-timings) |
| Evaluation | On the same 56 labeled notices, the revised local Qwen prompt raised whole-notice passes from 26/56 to 38/56 and correctly withheld 19/23 unknown fields, up from 3/23. Separate local API checks reached 50/50. [Dataset, scorer, and saved results](evals/README.md) |

## Tech stack

| Layer | Technology |
| --- | --- |
| Side panel | Chrome Extensions Manifest V3, JavaScript, HTML, CSS, Marked, DOMPurify, Mermaid |
| Backend | Node.js, TypeScript, Express, parse5, and PDF Parse |
| AI and web research | Google Gemini, Ollama, Tavily (optional), and DuckDuckGo |
| Campus data | JSON and CSV datasets plus the placement workbook in `data/` |
| Optional services | Redis or Upstash REST for caching, Upstash Vector for retrieval, Langfuse and PostHog for observability |

## Architecture

```mermaid
flowchart LR
    A["Student in Chromium"] --> B["TIET portal<br/>University sign-in"]
    A --> C["Use synthetic or manually redacted<br/>inputs for evals and recordings"]
    B --> D["Chrome side panel<br/>Supported portal extractor and PDF input"]
    C --> D
    E["Release preview consent"] --> D
    D --> F["Review or edit company<br/>and role before analysis"]
    F --> G["Express API<br/>Extraction, analysis and streaming chat"]
    H["Optional Gemini key<br/>Local settings or backend environment"] --> G
    I["Administrative credential<br/>Cache-clear route check"] --> G
    G --> J["Campus records and question bank<br/>Optional retrieval and cache"]
    G --> K["Company research<br/>Web search and reviews"]
    G --> L["Selected AI provider<br/>Gemini or configured Ollama"]
    G -.-> M["Operational logs<br/>Optional server telemetry"]
    G --> N["Evidence, estimates and streamed replies"]
    N --> O["Human review<br/>Check sources and decide next steps"]
    N --> P["Demo Privacy<br/>Blur displayed compensation"]
```

[Architecture details and trust boundaries](docs/architecture.md#data-and-trust-boundaries)

## Local setup

Quick-start target is under 10 minutes with Node.js 22, npm, Python 3, and Chrome or compatible Chromium 116 or later already installed. Network and model downloads can affect setup time. The backend smoke check and extension loading need no AI credentials.

1. Start the backend from the repository root.

   ```sh
   npm ci --prefix backend
   npm run dev --prefix backend
   ```

   Open `http://localhost:8000/api/health` and check for `status: healthy`.

2. In a second terminal at the repository root, build the localhost preview ZIP.

   ```sh
   python scripts/package_extension.py --local-preview --backend-url http://localhost:8000 --version 1.4.0 --output dist/placement-copilot-local-preview.zip
   ```

3. Extract the ZIP. Open `chrome://extensions/`, enable **Developer mode**, click **Load unpacked**, and select the extracted directory containing `manifest.json`. Pin the extension, open its side panel, and review the first-run data disclosure.
4. For a live local provider check, enter a private Gemini key in **Settings** or set `GEMINI_API_KEY` in `backend/.env` and restart. The side panel currently requests Gemini. Enter fictional company and role details and click **Analyze Company**. Automatic portal extraction requires an existing TIET login. To exercise Ollama separately, start the configured Ollama service with the model named by `OLLAMA_MODEL` and select `ollama` in a direct API request.

For the compiled backend, use `npm run build --prefix backend` then `npm start --prefix backend`. The existing `npm test --prefix backend` suite requires a working server-side Gemini key for its live paths. Use the [runbook](docs/runbook.md#local-verification-steps) for smoke checks, or the [listing assets](assets/store-listing/README.md) to see the simulated report and chat without configuring a model.

See the campus data guide for the expected dataset formats. [Campus data guide](data/README.md)

## Reviewer walkthrough

1. Use the [local setup](#local-setup) to start the backend and load the unpacked extension. Check `/api/health` and `/api/campus/match?name=Optum` to verify the service and campus lookup. These checks run without an AI key.
2. Open the [analysis](assets/store-listing/placement-results-light.png) and [chat](assets/store-listing/placement-chat-dark.png) screenshots to see the simulated reviewer flow.
3. If you have a private Gemini key, enter a fictional company and role, run an analysis, and ask a follow-up in chat. [Provider setup](#local-setup)

Known limits include scanned PDFs without selectable text and gaps in campus evidence. The extension’s demo privacy toggle blurs displayed compensation. Use synthetic or manually redacted data in recordings. [Runbook and known limitations](docs/runbook.md)

## Submission Pack Checklist

| Artifact | Status or link |
| --- | --- |
| 1. Public GitHub repo and local setup | [Public repo](https://github.com/shivamkr1353/Placement_Copilot) · [Local setup](#local-setup). Target under 10 minutes after prerequisites are installed. Setup time has not been measured. |
| 2. Live cloud URL or screen recording | [Installable Chrome demo connected to AWS](https://github.com/shivamkr1353/Placement_Copilot/releases/tag/v1.4.5) · [Step-by-step screenshot walkthrough](docs/extension-walkthrough.md) |
| 3. Two-minute demo video | [Full demo recording on Google Drive](https://drive.google.com/file/d/1mKNde2FKi8KLraFxSrwGW0QtGl41donM/view?usp=drive_link) (7:00). Two-minute cut pending. |
| 4. One-page case study | [Case study](docs/case-study.md) |
| 5. Discovery notes | [Two anonymized student responses](docs/discovery-notes.md), including the reported practical-task baselines. |
| 6. Eval report | [56 labeled notices, scoring script, and two saved version reports](evals/README.md). [Failure details](docs/eval-report.md). Live Gemini report and chat evaluation is pending. |
| 7. Architecture diagram | [Architecture](docs/architecture.md) |
| 8. Runbook and known limitations | [Runbook](docs/runbook.md) · [AWS and Store release guide](docs/release.md) |
| 9. Proxy customer or mentor confirmation | Two students completed walkthroughs. Written confirmation is pending. [Confirmation record](docs/discovery-notes.md#single-success-metric) |

## Environment variables

The backend reads `backend/.env` before the repository-root `.env`. Existing process environment values take precedence.

| Variable | Default or purpose |
| --- | --- |
| `PORT` | `8000` |
| `DEFAULT_LLM_PROVIDER` | `gemini`. Set to `ollama` for the local backend default. |
| `GEMINI_API_KEY` | Server-side key for Gemini requests. |
| `OLLAMA_BASE_URL` | `http://localhost:11434` |
| `OLLAMA_MODEL` | `qwen2.5:7b` |
| `TAVILY_API_KEY` | Optional Tavily search key. |
| `CACHE_ENABLED`, `CACHE_TTL_SECONDS` | `true` and `21600` |
| `REDIS_URL`, `UPSTASH_REDIS_URL` | Optional Redis connection URL. `UPSTASH_REDIS_URL` is the fallback alias. |
| `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN` | Optional Upstash Redis REST credentials. |
| `RAG_ENABLED` | `true` |
| `UPSTASH_VECTOR_REST_URL`, `UPSTASH_VECTOR_REST_TOKEN` | Optional Upstash Vector credentials. |
| `ADMIN_SECRET_KEY` | Key for administrative cache clearing. Set a private value for deployments. |
| `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_BASE_URL` | Optional tracing credentials. The default host is `https://cloud.langfuse.com`. |
| `POSTHOG_API_KEY`, `POSTHOG_HOST`, `DEBUG_TELEMETRY` | Optional telemetry configuration. The default host is `https://us.i.posthog.com`. Set `DEBUG_TELEMETRY=true` for debug logging. |

## Brand assets

The SVG source, favicon, Chrome toolbar icons, and bundled Inter font are in `extension/public/assets/`. To regenerate the icons after editing the SVG, install `sharp-cli@5` and run `python scripts/generate_icons.py` from the repository root.

[Privacy policy](PRIVACY_POLICY.md)

Keep real placement notices, personal data, credentials, local database files, and raw research notes out of submission evidence. The [architecture](docs/architecture.md#data-and-trust-boundaries) explains manual redaction and the limits of demo masking.
