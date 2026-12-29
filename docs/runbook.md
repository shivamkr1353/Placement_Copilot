# Runbook and known limitations

## Current verification

| Check | Status |
| --- | --- |
| TypeScript build, backend health, and campus matching | Passed locally |
| PDF upload and text extraction | Passed locally with a generated sample PDF |
| Reports, tab navigation, and streaming Markdown chat | Passed in browser checks with simulated backend responses |
| Release preview disclosure and analytics behavior | Verified first-run consent and disabled client analytics in the packaged preview |
| Unpacked Chromium extension | Preview loaded locally with its service worker and side panel |
| v1/v2 evaluation | Local API checks and model-backed Qwen notice extraction run on both revisions. Live Gemini report and chat evaluation is pending. [Results](eval-report.md) |
| Private AWS demo | PDF upload, live analysis, and streaming chat passed with a fictional notice. Access requires an SSH tunnel. |
| GitHub Chrome package | The full extension connects to the public HTTPS API on the same Mumbai instance. PDF auto-fill, live analysis, and streaming chat passed without a visitor Gemini key. [Chrome package](https://github.com/shivamkr1353/Placement_Copilot/releases/tag/v1.4.2) |
| Chrome Web Store | Submission paused. |

## Local verification steps

1. Use Node.js 22, Python 3, and Chrome or compatible Chromium 116 or later. From the repository root, run `npm ci --prefix backend`, `npm run build --prefix backend`, then `npm start --prefix backend`.
2. Open `http://localhost:8000/api/health`. Verify the status is `healthy` and the campus data loads. Check the campus match with `GET /api/campus/match?name=Optum`.
3. Upload a synthetic, selectable-text PDF to `POST /api/extract-pdf` as multipart field `file`. Check `num_pages` and `extracted_text`. Use a PDF you generated for the check.
4. Build and unpack the localhost release preview following the [README quick start](../README.md#local-setup). Load it from `chrome://extensions/`. Check the disclosure before continuing, then verify the side panel connects to the local backend.
5. Review the [listing screenshots](../assets/store-listing/README.md) for the simulated report and chat flow. Reproducing analysis and chat against the real API requires a configured provider. If you have a private Gemini key, use Settings or `backend/.env` and run a fictional manual-entry case. Run `npm test --prefix backend` with a working server-side Gemini key for the existing end-to-end suite.
6. Run `node evals/local.mjs --revision <commit>` from the repository root after compiling the backend. Use a configured provider for the [notice evaluator](../evals/README.md) or the [full-workflow eval protocol](eval-report.md). Record the code revision, provider, fixture revision and timestamp, and retain only de-identified outputs.

## Private AWS demo

The private backend runs on one Mumbai EC2 instance and listens on loopback. An authorized operator can forward local port 8000 to port 8000 on the instance over SSH and use the unpacked preview described in the [README](../README.md#local-setup).

The downloadable extension uses a separate loopback backend behind Nginx on the same instance. Its Gemini key is stored in a service-only environment file. Public requests use the host’s Gemini quota and the backend’s existing request limits.

## AWS release steps

1. Connect to the dedicated EC2 instance. Confirm the intended account, region, host, and access method.
2. Re-run the production dependency audit and review or remediate the applicable HTML-parser advisories before public exposure. Confirm a private admin key and approved server configuration.
3. Follow the [AWS release guide](release.md#aws-backend) for the service, Nginx, certificate, and existing GitHub Actions configuration. Keep secrets in the deployment environment or repository secrets. Verify HTTPS, health, a fictional analysis, a full chat stream, and PDF extraction through the public endpoint.
4. Record the verified public URL and the provider checks in the submission pack. Use the previous known-good revision if a deployment health check fails.

## Chrome Web Store | Pending

1. Point a production package at the verified HTTPS backend using the [release guide](release.md#build-the-chrome-web-store-zip). Test that exact ZIP unpacked, including data consent, supported notice extraction, manual entry, PDF extraction, and chat.
2. Prepare the listing assets, public privacy-policy URL, single-purpose disclosure, and permission justifications. [Listing assets](../assets/store-listing/README.md) · [Listing draft](release.md#chrome-web-store-draft)
3. Upload the production ZIP in the Chrome Web Store Developer Dashboard. Complete the Store privacy form and private reviewer instructions. Submit for review when the owner authorizes publication. Record the listing URL after it becomes public.

## Known limitations and troubleshooting

| Issue | What to check |
| --- | --- |
| Dependency audit | The release check reported zero production audit findings after the HTML and PDF parser updates. Run `npm audit --omit=dev --prefix backend` again before future deployments. |
| Provider is offline or unconfigured | Health can be healthy with no provider available. Check `/api/llm/status`. Use a working Gemini key or a reachable Ollama instance with the configured model, then retry using fictional input. Never capture keys in the submission. |
| Unsupported portal or no signed-in session | Use manual entry and a synthetic PDF for review. Automatic notice extraction depends on the supported Thapar portal and the student's existing access. |
| PDF contains scanned images | Try a selectable-text fixture. OCR is outside the current PDF path. |
| Sparse campus or research evidence | Verify company identity and source dates. Treat figures as estimates and record unsupported fields as evidence gaps. |
| Privacy during review | Use synthetic or manually redacted inputs. Demo Privacy masks displayed compensation. It does not redact request payloads or recordings of other fields. |

The release guide retains the paths and service identifiers used by existing deployments. Keep those identifiers aligned with the workflow during any migration. [Architecture](architecture.md)
