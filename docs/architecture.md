# Architecture

Placement Copilot uses a Manifest V3 side panel and a TypeScript Express API. The repository supports local operation. AWS HTTPS is a planned deployment target, paused while access is restored.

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

## Data and trust boundaries

| Boundary | Current behavior |
| --- | --- |
| University authentication | The student signs into TIET in the browser. The extension can read supported placement notices with browser permission. The backend has no TIET account login integration. Manual company entry can be used outside the portal. |
| Extension to API | The side panel submits notice text, uploaded documents, or form and chat context to the configured backend. The public release configuration requires consent before auto-fill and network activity, limits portal extraction to supported origins, and excludes client analytics. The local backend defaults to HTTP. A public release requires an HTTPS origin. |
| API authorization | The side panel requests Gemini, using an optional user key passed in a request header or the backend's configured key. Direct API requests can select Ollama, which uses the server's configured service endpoint. Administrative cache clearing checks the configured admin credential with a local-development exception. Ordinary analysis and chat routes are rate-limited and do not implement end-user accounts. |
| Research and retrieval | Aggregate campus data and a question bank inform the brief. Cache, vector retrieval, search providers, and server telemetry depend on configuration. The API streams chat updates to the side panel. |
| Human review | The student can correct the target details, inspect supporting sources and estimates, and decide how to use the brief. Analysis produces research and preparation guidance. Placement submissions and decisions remain with the student. |
| PII masking | The reviewer uses synthetic inputs or manually masks student and private company details before an eval, upload, or recording. Demo Privacy mode blurs compensation in the UI. It does not redact request payloads or provide automatic PII masking. Avoid exposing raw notices, file contents, key fields, and chat logs in evidence. |
| Observability | Operational logs and identifiers support troubleshooting and rate limiting. PostHog is configurable on the backend and is present in the unpacked development build. The release preview disables client analytics. Keep optional server analytics and tracing keys unset for the default public setup. |

[API implementation](../backend/src/main.ts) · [Privacy policy](../PRIVACY_POLICY.md) · [Runbook](runbook.md)
