const byId = (id) => document.getElementById(id);
const geminiKey = byId("gemini-key");
const company = byId("company");
const role = byId("role");
const notice = byId("notice");
const analyze = byId("analyze");
const send = byId("send");
const analysisStatus = byId("analysis-status");
const chatStatus = byId("chat-status");
let report;
let busy = false;
let conversation = [];

async function request(path, payload, { requiresKey = true } = {}) {
  const key = geminiKey.value.trim();
  if (requiresKey && !key) throw new Error("Enter your Gemini API key to continue.");
  const headers = key ? { "X-Gemini-API-Key": key } : {};
  if (!(payload instanceof FormData)) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {
    method: "POST",
    headers,
    body: payload instanceof FormData ? payload : JSON.stringify(payload)
  });
  if (!response.ok) {
    if (response.status === 429) throw new Error("Too many requests. Try again in a moment.");
    if (path === "/api/extract-pdf") {
      if (response.status === 413) throw new Error("The PDF is larger than 25 MB.");
      const error = await response.json().catch(() => null);
      if (error?.detail?.startsWith("No readable text found")) {
        throw new Error("This PDF has no selectable text. Upload a text-based PDF or paste the notice into the form.");
      }
      throw new Error("Could not read this PDF. Try opening it and saving an unlocked copy, or paste the notice into the form.");
    }
    throw new Error("The request failed. Check your Gemini key and try again.");
  }
  return response;
}

function setBusy(value) {
  busy = value;
  analyze.disabled = value;
  byId("pdf-file").disabled = value;
  send.disabled = value || !report;
}

byId("pdf-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file || busy) return;
  if (!/\.pdf$/i.test(file.name) || file.size > 25 * 1024 * 1024) {
    analysisStatus.textContent = "Choose a PDF up to 25 MB.";
    event.target.value = "";
    return;
  }
  setBusy(true);
  analysisStatus.textContent = "Reading the PDF…";
  try {
    const payload = new FormData();
    payload.append("file", file);
    payload.append("auto_parse", String(Boolean(geminiKey.value.trim())));
    const response = await request("/api/extract-pdf", payload, { requiresKey: false });
    const data = await response.json();
    notice.value = data.extracted_text;
    company.value = data.parsed_fields?.company_name ?? "";
    role.value = data.parsed_fields?.role ?? "";
    report = undefined;
    conversation = [];
    byId("messages").replaceChildren();
    byId("report").textContent = "Run an analysis to see the placement brief.";
    byId("topics").replaceChildren();
    byId("topics").hidden = true;
    chatStatus.textContent = "";
    analysisStatus.textContent = "PDF loaded. Confirm the company and role before analyzing.";
  } catch (error) {
    analysisStatus.textContent = error.message;
  } finally {
    event.target.value = "";
    setBusy(false);
  }
});

byId("analysis-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) return;
  setBusy(true);
  analysisStatus.textContent = "Analyzing the notice…";
  try {
    const response = await request("/api/analyze", {
      company_name: company.value.trim(),
      role: role.value.trim(),
      jd_text: notice.value.trim(),
      raw_page_text: notice.value.trim(),
      provider: "gemini"
    });
    const result = await response.json();
    if (result.active_provider !== "gemini") throw new Error("Gemini did not complete the report. Check your key or try again.");
    report = result;
    conversation = [];
    byId("messages").replaceChildren();
    byId("report").textContent = report.verdict_summary;
    const topics = (report.prep_guide?.topic_matrix ?? []).slice(0, 5);
    byId("topics").replaceChildren(...topics.map(({ category }) => {
      const item = document.createElement("li");
      item.textContent = category;
      return item;
    }));
    byId("topics").hidden = !topics.length;
    analysisStatus.textContent = "Analysis ready. You can ask a follow-up below.";
  } catch (error) {
    analysisStatus.textContent = error.message;
  } finally {
    setBusy(false);
  }
});

function addMessage(text) {
  const item = document.createElement("p");
  item.className = "message";
  item.textContent = text;
  byId("messages").append(item);
  return item;
}

async function readChat(response, answer) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let text = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) throw new Error("The chat stream ended early. Try again.");
      buffer += value;
      const events = buffer.split("\n\n");
      buffer = events.pop();
      for (const event of events) {
        if (!event.startsWith("data: ")) continue;
        const payload = event.slice(6);
        if (payload === "[DONE]") return text;
        text += JSON.parse(payload).delta ?? "";
        answer.textContent = text;
      }
    }
  } finally {
    await reader.cancel();
    reader.releaseLock();
  }
}

byId("chat-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = byId("question").value.trim();
  if (!report || !question || busy) return;
  setBusy(true);
  chatStatus.textContent = "Waiting for Gemini…";
  addMessage(question);
  const answer = addMessage("");
  const messages = [...conversation.slice(-10), { role: "user", content: question }];
  try {
    const response = await request("/api/chat", {
      company_name: report.company_name,
      context: report,
      messages,
      provider: "gemini"
    });
    const text = await readChat(response, answer);
    if (!text || text.includes("temporarily unavailable") || text.trimStart().startsWith("[Error:")) {
      throw new Error("Gemini did not complete the answer. Try again.");
    }
    conversation = [...messages, { role: "assistant", content: text }];
    chatStatus.textContent = "Answer complete.";
  } catch (error) {
    chatStatus.textContent = error.message;
  } finally {
    setBusy(false);
  }
});
