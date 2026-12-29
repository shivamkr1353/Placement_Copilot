# Save placement details to Google Sheets

1. Analyze a company in a Sheets-enabled Placement Copilot build.
2. Select **Save to Google Sheets** in the report. Review or edit the company, stated CTC, posting date, application deadline, and location. Leave unknown fields blank.
3. Select **Yes, save**. Approve Google access when asked. The first save creates a **Placement Copilot Tracker** spreadsheet in your Google account. Later saves add rows to its **Placements** tab.

Select **No** to close the confirmation without saving. Only the five displayed fields go to Sheets. The integration does not send PDFs, notes, chat history, or Gemini credentials to Sheets.

## Enable the integration for an unpacked build

The standard build runs without Google OAuth. A maintainer enables Sheets once for an extension ID. Each user then authorizes their own Google account from Chrome.

Generate a public identity key for a new unpacked extension ID, or reuse the public key for an existing registered extension. The private part of the temporary key generated below is discarded.

```powershell
node -e "console.log(require('node:crypto').generateKeyPairSync('rsa',{modulusLength:2048}).publicKey.export({type:'spki',format:'pem'}))" | Set-Content -Encoding ascii .\placement-extension-public.pem
python scripts/package_extension.py --backend-url https://15.252.13.8 --version 1.4.5 --extension-public-key .\placement-extension-public.pem --output dist/placement-copilot-id-preview.zip
```

1. Extract the ID preview ZIP and load it with **Load unpacked**. Copy the ID displayed at `chrome://extensions/`. Keep the public key for future builds using that ID.
2. In Google Cloud, enable the **Google Sheets API**, configure the OAuth consent screen, and create an OAuth client of type **Chrome Extension** using that ID. If the app is in testing mode, add the Google accounts that will try it as test users. [Chrome OAuth setup](https://developer.chrome.com/docs/extensions/how-to/integrate/oauth)
3. Build the Sheets-enabled ZIP with the same public key and the resulting client ID. The client ID and the extension public key are public configuration. Keep private keys and credentials out of release ZIPs.

```powershell
python scripts/package_extension.py --backend-url https://15.252.13.8 --version 1.4.5 --extension-public-key .\placement-extension-public.pem --google-sheets-client-id "<client-id>.apps.googleusercontent.com" --output dist/placement-copilot-sheets.zip
```

4. Extract the enabled ZIP into the preview folder, reload it in Chrome, and try saving two fictional company reports. Verify the first save creates the tracker and the second adds one row. Chrome uses the account signed into the browser profile.

The extension requests Google’s file-specific Drive scope for its tracker. No AWS or Gemini configuration is needed to enable Sheets. [Google Sheets permissions](https://developers.google.com/workspace/sheets/api/scopes)
