# Placement Copilot

**AI-Powered Placement Portal & Career Assistant**

Placement Copilot is a Chrome extension for students using the Thapar Institute of Engineering and Technology (TIET) placement portal. Its side panel reads a placement notice or accepts manual job details, then brings company research, campus history, and interview preparation into one brief.

## Current status

| Status | Evidence |
| --- | --- |
| **Done locally** | Backend build and health endpoint, campus matching, and sample PDF upload and text extraction. Simulated reports and streaming chat passed browser checks. The unpacked Chromium release preview displayed first-run data disclosure and had client analytics disabled. |
| **Pending AWS access** | AWS HTTPS deployment is paused while access is restored. The remaining HTML-parser advisories must be addressed before public exposure. Live AI provider verification, the production HTTPS extension ZIP, and Chrome Web Store submission are pending. |
| **Pending submission evidence** | Proxy or mentor confirmation after a product walkthrough, measured v1/v2 eval results, and the two-minute demo recording. |

## Submission Pack Checklist

| Artifact | Status or link |
| --- | --- |
| 1. Public GitHub repo and local setup | [Public repo](https://github.com/shivamkr1353/Placement_Copilot) · [Local setup](#local-setup). Target under 10 minutes after prerequisites are installed. Setup time has not been measured. |
| 2. Live cloud URL or screen recording | **Pending AWS access** for the live URL. **Local demo available** through the unpacked preview and [simulated screenshots](assets/store-listing/README.md). Screen recording pending. |
| 3. Two-minute demo video | **TBD** — add the shareable video URL after recording. |
| 4. One-page case study | [Case study](docs/case-study.md) |
| 5. Discovery notes | [Two anonymized student responses](docs/discovery-notes.md), including the reported practical-task baselines. |
| 6. Eval report | [Labeled case catalogue, rubric, and v1/v2 slots](docs/eval-report.md). Measured results pending. |
| 7. Architecture diagram | [Architecture](docs/architecture.md) |
| 8. Runbook and known limitations | [Runbook](docs/runbook.md) · [AWS and Store release guide](docs/release.md) |
| 9. Proxy customer or mentor confirmation | **TBD** — add an anonymized confirmation note or approved link. [Confirmation record](docs/discovery-notes.md#single-success-metric) |

The three-week submission plan uses week 1 for discovery and metric agreement, week 2 for the side panel and backend workflow, and week 3 for comparative evals, the demo, and handoff. See the status table for the evidence completed so far.

## Features

- Auto-fill company, role, compensation, and eligibility from placement notices, with PDF extraction for attached job descriptions.
- Review a 17-point risk audit, estimated take-home pay, and company culture signals.
- Look up previous campus drives, hiring outcomes, and past interview questions.
- Open pre-filtered LinkedIn searches for TIET alumni and compare campus questions with web-researched interview prep.
- Ask follow-up questions in a streaming AI chat. The side panel supports light and dark themes and can blur compensation figures for demos.

## Tech stack

| Layer | Technology |
| --- | --- |
| Side panel | Chrome Extensions Manifest V3, JavaScript, HTML, CSS, Marked, DOMPurify, Mermaid |
| Backend | Node.js, TypeScript, Express, Cheerio, and PDF Parse |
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
