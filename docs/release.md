# Public release

## AWS backend

Use a dedicated Ubuntu EC2 instance with Node.js 22 and a stable DNS name. Install the app in `/opt/recruitsage` and run `backend/deploy/ec2_setup.sh` from the checkout to set up Nginx and the existing systemd service. The script configures the default Nginx site, so use it on the dedicated application host.

- Use a valid HTTPS certificate for the backend DNS name. Serve the API through Nginx and keep the Node.js port private. Keep proxy buffering off for streaming chat and allow uploads up to the backend's 25 MB PDF limit.
- Set a private `ADMIN_SECRET_KEY` in `backend/.env` before making the API public. Store that file with permissions restricted to the service operator.
- Use the user-supplied Gemini key flow or configure a server-side `GEMINI_API_KEY` with appropriate quota controls. Leave `POSTHOG_API_KEY` and the Langfuse keys unset for the default public deployment described by the listing.
- To offer Ollama in production, run the configured model on suitable infrastructure reachable from the backend and set `OLLAMA_BASE_URL` and `OLLAMA_MODEL`. Keep the Ollama service private. A successful Gemini check does not verify Ollama.
- Run the existing GitHub Actions workflow after setting `EC2_HOST`, `EC2_USER`, `EC2_SSH_KEY`, and `ENV_FILE_CONTENT` as repository secrets. The workflow assumes the instance and systemd service are already configured. The build runs independently when deployment is disabled.
- Verify the HTTPS certificate and `GET /api/health`. Verify `POST /api/analyze` and an entire `POST /api/chat` stream with a fictional company and a configured provider. Check the PDF flow with a sample job notice and confirm the expected privacy behavior.

Never put provider keys, SSH keys, or an admin key in the extension archive or the listing.

## Build the Chrome Web Store ZIP

From the repository root, substitute the verified public HTTPS origin in the following command. Use a version higher than the previous Store upload if this is an update.

```sh
python scripts/package_extension.py --backend-url "$PLACEMENT_BACKEND_URL" --version 1.4.0 --output dist/placement-copilot-1.4.0.zip
```

The ZIP contains the manifest at its root, the bundled extension scripts and assets, and the exact backend origin in its host permissions. The public build uses a first-run data disclosure and consent prompt and excludes client PostHog analytics. The development build retains the original behavior.

For local release testing, start the backend and package a separate preview build.

```sh
python scripts/package_extension.py --local-preview --backend-url http://localhost:8000 --version 1.4.0 --output dist/placement-copilot-local-preview.zip
```

Extract the ZIP into a folder and load it from `chrome://extensions/` in Chrome 116 or later. Run the browser checks against the actual public ZIP before uploading it to the Store. Keep the localhost ZIP for local testing.

## Chrome Web Store draft

**Name**  
Placement Copilot

**Short description**  
AI-Powered Placement Portal & Career Assistant

**Single purpose**  
Help students research campus placement opportunities and prepare for interviews from a Chrome side panel.

**Listing description**

Placement Copilot helps students turn a Thapar campus placement notice into a company research and interview-preparation brief. Open the side panel from a supported placement notice to capture job details, or enter a company and role by hand.

Review salary estimates, hiring history, company risks, employee sentiment, and interview preparation in one place. Explore campus question records, search for Thapar alumni, and ask follow-up questions about the company you analyzed. You can attach a placement PDF and use demo privacy mode to blur compensation in the side panel.

After you agree to the data disclosure, relevant notice text, job information, URLs, PDFs, and questions are sent to the Placement Copilot backend. The backend sends task-relevant context to the selected AI provider and may use company or role details for web research. Gemini availability depends on the host's setup or a Gemini key you supply. The Thapar portal requires your existing university access. Manual company entry works outside the portal.

**Support and privacy URLs**

- [Support](https://github.com/shivamkr1353/Placement_Copilot/issues)
- [Privacy policy](https://github.com/shivamkr1353/Placement_Copilot/blob/main/PRIVACY_POLICY.md)

Publish the updated privacy policy on `main` before submitting the listing.

**Permission justifications**

| Permission | Reason |
| --- | --- |
| `sidePanel` | Displays the placement brief, report tabs, and chat alongside the current page. |
| `activeTab` | Lets the extension interact with the active notice or PDF when invoked. |
| `scripting` | Reads the current supported notice when the content script cannot provide the data. |
| `storage` | Saves consent, preferences, recent notice context, and optional Gemini settings in the browser. |
| Thapar hosts | Detects and reads supported placement notices and related documents. |
| Exact backend host | Sends analysis, extraction, and streaming chat requests to the deployed Placement Copilot service. |

In the **Privacy practices** form, disclose the site content and URLs, PDFs and questions, optional authentication information, and operational identifiers the deployed service handles. Check the published policy and the actual server settings before making the developer certifications.

**Reviewer test instructions**

1. Open Placement Copilot from the Chrome toolbar and review the first-run disclosure.
2. Use manual entry to test outside the TIET portal. Enter a sample company and job role, click **Analyze Company**, and open the Salary, Prep Guide, and Ask AI tabs.
3. Ask a question in **Ask AI** and verify the answer streams. Add a sample placement PDF to exercise PDF extraction. If the public deployment uses bring-your-own Gemini keys, arrange private reviewer credentials or a suitably restricted server-side test configuration.
4. To test automatic extraction, use approved access to a supported TIET placement notice. Keep any reviewer access details in the private testing instructions.

Use the included listing icon and screenshots with the Store ZIP. The reviewer submission and public visibility are managed in the [Chrome Web Store Developer Dashboard](https://chrome.google.com/webstore/devconsole). [Publishing guide](https://developer.chrome.com/docs/webstore/publish)
