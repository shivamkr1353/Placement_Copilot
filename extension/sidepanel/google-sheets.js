const PlacementSheets = (() => {
  const api = "https://sheets.googleapis.com/v4/spreadsheets";
  const trackerKey = "placement_google_sheets_tracker";
  const tab = "Placements";
  const columns = ["Company", "Stated CTC", "Posting date", "Application deadline", "Location"];
  let trackerId = null;

  function isConfigured() {
    return Boolean(chrome.runtime.getManifest().oauth2?.client_id && chrome.identity?.getAuthToken);
  }

  function findPostingDate(...notices) {
    const label = /(?:^|\r?\n)[ \t]*(?:[•*-][ \t]*)?(?:date[ \t]+(?:of[ \t]+posting|posted)|posting[ \t]+date|posted(?:[ \t]+on)?|published(?:[ \t]+on)?|notice[ \t]+date)[ \t]*[:–—-]?[ \t]*(?:\r?\n[ \t]*)?/i;
    const month = "(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)";
    const date = new RegExp(`^(?:\\d{4}-\\d{1,2}-\\d{1,2}|\\d{1,2}[./-]\\d{1,2}(?:[./-]\\d{2,4})?|\\d{1,2}\\s+${month}(?:[ ,]+\\d{4})?|${month}\\s+\\d{1,2}(?:[ ,]+\\d{4})?)\\b`, "i");
    for (const notice of notices) {
      const field = label.exec(notice || "");
      if (!field) continue;
      const value = date.exec(notice.slice(field.index + field[0].length));
      if (value) return value[0];
    }
    return "";
  }

  async function write(token, path, body) {
    const response = await fetch(api + path, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (response.status === 401) {
      await chrome.identity.removeCachedAuthToken({ token });
      throw new Error("Google authorization expired. Click Yes to reconnect and try again.");
    }
    if (response.status === 403) {
      throw new Error("Google denied access. Check your account permissions or ask the extension maintainer to check the Sheets setup.");
    }
    if (response.status === 404) {
      throw new Error("Your tracker is unavailable. Check that it still exists and that its Placements tab has not been renamed.");
    }
    if (!response.ok) throw new Error(`Google Sheets could not confirm the save (HTTP ${response.status}). Check the tracker before retrying.`);
    return response.json();
  }

  async function save(values) {
    if (!isConfigured()) throw new Error("Google Sheets is not configured for this extension build.");
    let authorization;
    try {
      authorization = await chrome.identity.getAuthToken({ interactive: true });
    } catch {
      throw new Error("Google authorization did not complete. Check that you are signed into Chrome and try again.");
    }
    const { token } = authorization;
    if (!token) throw new Error("Google did not authorize access to the tracker.");

    const stored = await chrome.storage.local.get(trackerKey);
    trackerId ||= stored[trackerKey];
    if (trackerId) {
      const range = encodeURIComponent(`${tab}!A:E`);
      await write(token, `/${encodeURIComponent(trackerId)}/values/${range}:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS`, {
        values: [values],
      });
      return `https://docs.google.com/spreadsheets/d/${encodeURIComponent(trackerId)}/edit`;
    }

    const spreadsheet = await write(token, "", {
      properties: { title: "Placement Copilot Tracker" },
      sheets: [{
        properties: { title: tab, gridProperties: { frozenRowCount: 1 } },
        data: [{
          rowData: [columns, values].map(row => ({
            values: row.map(stringValue => ({ userEnteredValue: { stringValue } })),
          })),
        }],
      }],
    });
    trackerId = spreadsheet.spreadsheetId;
    if (!trackerId) throw new Error("Google did not return a tracker link. Check your Drive before retrying.");
    await chrome.storage.local.set({ [trackerKey]: trackerId }).catch(() => {});
    return `https://docs.google.com/spreadsheets/d/${encodeURIComponent(trackerId)}/edit`;
  }

  function init(getReportRow) {
    const dialog = document.getElementById("sheets-dialog");
    const form = document.getElementById("sheets-form");
    const saveButton = document.getElementById("btn-sheets-save");
    const closeButton = document.getElementById("btn-sheets-close");
    const status = document.getElementById("sheets-status");
    const link = document.getElementById("sheets-tracker-link");
    const fields = [...form.querySelectorAll("input")];
    let saving = false;

    document.getElementById("btn-google-sheets").addEventListener("click", () => {
      const row = getReportRow();
      if (!row || dialog.open) return;
      fields.forEach((field, index) => { field.value = row[index]; });
      saveButton.hidden = false;
      saveButton.disabled = !isConfigured();
      closeButton.textContent = "No";
      link.hidden = true;
      status.textContent = isConfigured() ? "" : "Google Sheets needs to be enabled by the extension maintainer.";
      dialog.showModal();
    });
    closeButton.addEventListener("click", () => dialog.close());
    dialog.addEventListener("cancel", event => {
      if (saving) event.preventDefault();
    });
    dialog.addEventListener("keydown", event => event.stopPropagation());

    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (saving || saveButton.disabled || saveButton.hidden) return;
      const values = fields.map(field => field.value.trim());
      if (!values[0]) {
        status.textContent = "Enter the company name.";
        fields[0].focus();
        return;
      }

      saving = true;
      saveButton.disabled = true;
      closeButton.disabled = true;
      status.textContent = "Saving to Google Sheets…";
      try {
        link.href = await save(values);
        link.hidden = false;
        saveButton.hidden = true;
        closeButton.textContent = "Close";
        status.textContent = "Saved to Google Sheets.";
      } catch (error) {
        status.textContent = error.message || "Google Sheets could not confirm the save. Check the tracker before retrying.";
      } finally {
        saving = false;
        saveButton.disabled = false;
        closeButton.disabled = false;
      }
    });
  }

  return { findPostingDate, init };
})();
