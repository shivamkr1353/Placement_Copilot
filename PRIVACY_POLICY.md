# Placement Copilot Privacy Policy

Placement Copilot helps students research companies and prepare for campus placements. The extension can read placement notices on supported Thapar websites, analyze a company and role, and answer follow-up questions using placement and research context.

## Data the extension uses

- **Placement notices and PDFs.** After you give consent in the Chrome Web Store build, opening the side panel can extract information from a supported Thapar notice or an open placement PDF. You can also upload a PDF. The extension sends relevant notice text, job fields, the notice URL, or the document itself to the configured Placement Copilot backend for extraction and analysis.
- **Questions and job details.** The extension sends the company, role, and other details you enter, along with chat questions and the messages needed to answer them, to the backend.
- **Gemini key and browser settings.** Your theme, demo-privacy preference, consent choice, optional Gemini API key, and recently extracted placement context can be saved in your browser. If you supply a Gemini key, it is sent in an HTTPS request header to the backend, which uses it to call Google Gemini.
- **Operational identifiers.** The extension sends random installation and session identifiers to the backend. The backend can use request information, including IP addresses, for rate limiting, troubleshooting, and service operation.

Placement Copilot does not ask for a university password or use your browsing activity to construct a browsing history. Use placement notices and job-related information and avoid including credentials or unrelated personal information in notes, chats, or uploads.

## Where data goes

- **Placement Copilot backend.** The backend extracts notice details, creates company reports, and answers questions. Results and related data can be stored temporarily in its configured cache.
- **AI providers.** The backend sends task-relevant context to the selected provider, Google Gemini or the configured Ollama service. For Gemini requests, Google handles the data it receives under the applicable Gemini terms.
- **Google Sheets.** When you authorize Google Sheets and confirm a save, the extension sends the company, stated CTC, posting date, deadline, and location you reviewed directly to Google for your personal tracker. The extension remembers the tracker ID locally in Chrome. The Sheets request does not include the PDF, private notes, or Gemini key.
- **Research and retrieval services.** Company and role details may be used with the backend's web research providers, including Tavily or DuckDuckGo. If configured, Upstash can be used for caching, rate limiting, or retrieving relevant context.

The Chrome Web Store package does not send client analytics to PostHog. The development build loaded directly from the repository can send diagnostics and usage events to PostHog. The hosted service's operational logging and optional integrations depend on its deployment configuration.

## Use and controls

Data is used for placement research, interview preparation, and operating those features. It is not sold or used for advertising. The use of information received from Google APIs adheres to the Chrome Web Store User Data Policy, including the Limited Use requirements.

You can clear the Gemini key in Settings and clear locally stored extension data by removing the extension. For privacy questions or requests involving deployment data, contact the maintainers through the issue tracker without posting any keys, job notice contents, or other private information. [Placement Copilot issue tracker](https://github.com/shivamkr1353/Placement_Copilot/issues)
