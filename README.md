# Placement Copilot

**AI-Powered Placement Portal & Career Assistant**

Placement Copilot is a Chrome extension for students using the Thapar Institute of Engineering and Technology (TIET) placement portal. It opens a side panel beside a placement notice, extracts the job details, and builds a company research and interview-preparation report. You can also enter a company and role manually.

## Features

- Auto-fill company, role, compensation, and eligibility from placement notices, with PDF extraction for attached job descriptions.
- Review a 17-point risk audit, estimated take-home pay, and company culture signals.
- Look up previous campus drives, hiring outcomes, and past interview questions.
- Open pre-filtered LinkedIn searches for TIET alumni and compare campus questions with web-researched interview prep.
- Ask follow-up questions in a streaming AI chat. The side panel supports light and dark themes and can blur compensation figures for demos.

## Tech stack

| Layer | Technology |
| --- | --- |
| Side panel | Chrome Extensions Manifest V3, JavaScript, HTML, CSS, Marked, Mermaid |
| Backend | Node.js, TypeScript, Express, Cheerio, and PDF Parse |
| AI and web research | Google Gemini, Ollama, Tavily (optional), and DuckDuckGo |
| Campus data | JSON and CSV datasets plus the placement workbook in `data/` |
| Optional services | Redis or Upstash REST for caching, Upstash Vector for retrieval, Langfuse and PostHog for observability |

## Local setup

1. Install Node.js 22 and npm. Use a Chromium browser that supports Manifest V3 side panels, such as Chrome.
2. Create `backend/.env` with the settings you need. For Gemini, set `GEMINI_API_KEY` there or enter a key in the extension’s **Settings**. For Ollama, install and start Ollama, run `ollama pull qwen2.5:7b`, and select Ollama in the side panel.
3. From the repository root, install dependencies and start the development server.

   ```sh
   cd backend
   npm ci
   npm run dev
   ```

   The server defaults to `http://localhost:8000`. Check `/api/health` for backend and campus data status. With Bash, `./run_backend.sh` starts the same development server from the repository root after dependencies are installed.

4. To connect the extension to your local server, switch `BACKEND_URL` in `extension/sidepanel/sidepanel.js` to the existing localhost value. Add `"http://localhost/*"` to `host_permissions` in your local copy of `extension/manifest.json`. If you use a different port, update `BACKEND_URL` to match.
5. Open `chrome://extensions/`, enable **Developer mode**, click **Load unpacked**, and select `extension/`. Reload the extension after local manifest or script edits.
6. Sign in to the TIET placement portal, open a company drive, and click **Placement Copilot** in the portal or the Chrome toolbar. Confirm the extracted details, choose a provider, and click **Analyze Company**.

From `backend/`, use `npm run build` and `npm start` for a compiled server. Run `npm test` for the end-to-end suite, which requires a working `GEMINI_API_KEY` for drive extraction, analysis, and chat.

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
