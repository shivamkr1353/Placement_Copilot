import assert from "node:assert/strict";
import { once } from "node:events";
import { mkdir, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join, resolve } from "node:path";
import { parseArgs } from "node:util";

const { values } = parseArgs({ options: {
  backend: { type: "string", default: "backend/dist/main.js" },
  revision: { type: "string" },
  save: { type: "string" }
} });
assert.ok(values.revision, "Supply --revision with the backend build or commit identifier.");

// Patch only model and search boundaries in this evaluation process.
Object.assign(process.env, {
  GEMINI_API_KEY: "", POSTHOG_API_KEY: "", LANGFUSE_SECRET_KEY: "", LANGFUSE_PUBLIC_KEY: "",
  REDIS_URL: "", UPSTASH_REDIS_URL: "", UPSTASH_REDIS_REST_URL: "",
  UPSTASH_VECTOR_REST_URL: "", RAG_ENABLED: "false", CACHE_ENABLED: "true",
  OLLAMA_BASE_URL: "http://127.0.0.1:1", DEFAULT_LLM_PROVIDER: "gemini"
});
const require = createRequire(import.meta.url);
const backend = resolve(values.backend);
const services = join(dirname(backend), "services");
const app = require(backend).default;
const { llmRouter } = require(join(services, "llm_router.js"));
const { searchService } = require(join(services, "search_service.js"));
const { alumniService } = require(join(services, "alumni_service.js"));
const { ragService } = require(join(services, "rag_service.js"));

const source = { title: "Synthetic interview notes", url: "https://example.invalid/interview", snippet: "The role uses SQL." };
searchService.getRedditDiscussions = async () => [source];
searchService.getGlassdoorAmbitionboxReviews = async () => [];
searchService.huntRedFlags = async () => [source];
searchService.getInterviewAndPrepIntel = async () => [source];
alumniService.findSeniors = async () => [
  { title: "Sample alumni search", search_query: "Fictional role", url: "https://example.invalid/alumni" }
];
ragService.indexInterviewExperience = () => {};
llmRouter.synthesizeDossier = async () => [{
  verdict_summary: "Fixture: compare the advertised terms.",
  red_flags: [{ category: "Terms", severity: "LOW", finding: "Confirm terms.", advice: "Read the offer." }]
}, "fixture"];
llmRouter.evaluateDossier = async () => [{ overall_score: 79, grade: "B" }, "fixture"];
llmRouter.streamChat = async function* (company, context, messages) {
  const last = messages.at(-1)?.content;
  if (last === "simulate provider failure") throw new Error("Fixture provider unavailable");
  if (!last || last === "empty stream fixture") return;
  if (last === "show role context") yield context.role;
  else {
    yield `${company}: `;
    yield last;
  }
};

const server = app.listen(0, "127.0.0.1");
await once(server, "listening");
const origin = `http://127.0.0.1:${server.address().port}`;
const get = path => fetch(origin + path);
const post = (path, body) => fetch(origin + path, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
});
const status = async (response, expected) => {
  assert.equal(response.status, expected);
  return response;
};
const json = async (response, expected = 200) => (await status(await response, expected)).json();
const tests = [];
const test = (name, check) => tests.push({ name, check });

for (const [input, expected] of [
  ["Optum Global Solutions", "Optum"], ["UnitedHealth Group", "Optum"], ["jpmc", "J.P. Morgan"],
  ["jp morgan chase", "J.P. Morgan"], ["amex", "American Express"], ["Ernst and Young", "EY"],
  ["Microsoft India", "Microsoft"], ["Deloitte USI", "Deloitte"]
]) {
  test(`campus alias: ${input}`, async () => {
    const result = await json(get("/api/campus/match?name=" + encodeURIComponent(input)));
    assert.equal(result.matched_company_name, expected);
    assert.equal(result.confidence_score, 100);
  });
}

// Produce an ordinary selectable-text PDF with byte-accurate xref offsets.
function makePdf(lines) {
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    `<< /Type /Pages /Count ${lines.length} /Kids [${lines.map((_, i) => `${4 + i * 2} 0 R`).join(" ")}] >>`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
  ];
  lines.forEach((line, index) => {
    const page = 4 + index * 2;
    const stream = line ? `BT /F1 12 Tf 55 750 Td (${line}) Tj ET\n` : "";
    objects.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents ${page + 1} 0 R >>`);
    objects.push(`<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}endstream`);
  });
  let pdf = "%PDF-1.4\n";
  const offsets = objects.map((object, index) => {
    const offset = Buffer.byteLength(pdf);
    pdf += `${index + 1} 0 obj\n${object}\nendobj\n`;
    return offset;
  });
  const address = Buffer.byteLength(pdf);
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  pdf += offsets.map(offset => `${String(offset).padStart(10, "0")} 00000 n \n`).join("");
  return pdf + `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${address}\n%%EOF\n`;
}

function upload(content, filename = "notice.pdf", autoParse = false) {
  const form = new FormData();
  if (content !== undefined) form.set("file", new Blob([content], { type: "application/pdf" }), filename);
  form.set("auto_parse", String(autoParse));
  return fetch(origin + "/api/extract-pdf", { method: "POST", body: form });
}
for (const [name, lines, autoParse] of [
  ["single-page notice", ["Northstar Labs Placement Notice"], false],
  ["uppercase PDF suffix", ["Uppercase suffix is accepted"], false],
  ["multi-page notice", ["Software engineer", "Interview steps"], false],
  ["optional AI unavailable", ["Fallback still returns PDF text"], true]
]) {
  test(`PDF: ${name}`, async () => {
    const result = await json(upload(makePdf(lines), name.includes("uppercase") ? "notice.PDF" : "notice.pdf", autoParse));
    assert.equal(result.num_pages, lines.length);
    for (const line of lines) assert.ok(result.extracted_text.includes(line));
  });
}
test("PDF: rejects a non-PDF suffix", async () => assert.match(
  (await json(upload(makePdf(["Sample"]), "notice.txt"), 400)).detail, /only pdf/i));
test("PDF: rejects a missing file", async () => assert.match(
  (await json(upload(undefined), 400)).detail, /file is required/i));
test("PDF: identifies a blank document", async () => assert.match(
  (await json(upload(makePdf([""])), 400)).detail, /no readable text/i));
test("PDF: reports a parse error for invalid bytes", async () => assert.match(
  (await json(upload("This is not a PDF."), 500)).detail, /failed to parse/i));

const analyze = body => json(post("/api/analyze", body));
test("report: returns a company and role", async () => {
  const result = await analyze({ company_name: "Northstar Example A", role: "Data Engineer" });
  assert.equal(result.company_name, "Northstar Example A");
  assert.equal(result.role, "Data Engineer");
});
test("report: defaults an omitted role", async () => {
  assert.equal((await analyze({ company_name: "Northstar Example B" })).role, "Software Engineer");
});
test("report: preserves CTC without a model compensation breakdown", async () => {
  const result = await analyze({ company_name: "Northstar Example C", ctc_text: "12 LPA" });
  assert.equal(result.compensation.claimed_ctc, "12 LPA");
  assert.equal(result.compensation.estimated_in_hand_pm, "N/A");
});
test("report: attaches source-backed risks from a controlled fixture", async () => {
  const result = await analyze({ company_name: "Northstar Example D" });
  assert.ok(result.red_flags.some(flag => flag.finding === "Confirm terms." && flag.source_url === source.url));
});
test("report: preserves model review metadata", async () => {
  const result = await analyze({ company_name: "Northstar Example E" });
  assert.equal(result.active_provider, "fixture");
  assert.equal(result.evaluation.overall_score, 79);
  assert.equal(result.evaluation.grade, "B");
});
test("report: carries student-provided notes into campus context", async () => {
  const result = await analyze({ company_name: "Northstar Example F", additional_context: "Review SQL joins." });
  assert.equal(result.campus_intel.additional_details, "Review SQL joins.");
});
test("report: returns an alumni search option", async () => {
  const result = await analyze({ company_name: "Northstar Example G" });
  assert.equal(result.alumni_links[0].url, "https://example.invalid/alumni");
});
test("report: serves a repeat request from the cache", async () => {
  const body = { company_name: "Northstar Example H", role: "Research intern" };
  assert.equal((await analyze(body)).is_cached, false);
  assert.equal((await analyze(body)).is_cached, true);
});

async function chat(input, context = {}, history = []) {
  const response = await status(await post("/api/chat", {
    company_name: "Northstar Example", context,
    messages: [...history, { role: "user", content: input }]
  }), 200);
  const frames = (await response.text()).trim().split(/\r?\n\r?\n/);
  assert.equal(frames.pop(), "data: [DONE]");
  return { headers: response.headers, deltas: frames.map(frame => JSON.parse(frame.slice(6)).delta) };
}
test("chat: produces an SSE content type", async () => {
  assert.match((await chat("What was posted?")).headers.get("content-type"), /text\/event-stream/);
});
test("chat: disables reverse-proxy buffering", async () => {
  assert.equal((await chat("When are interviews?")).headers.get("x-accel-buffering"), "no");
});
test("chat: preserves multiple ordered chunks", async () => {
  assert.deepEqual((await chat("Ask about CTC.")).deltas, ["Northstar Example: ", "Ask about CTC."]);
});
test("chat: preserves Unicode", async () => {
  assert.equal((await chat("What about ₹12 LPA?")).deltas[1], "What about ₹12 LPA?");
});
test("chat: supplies the selected role to the provider", async () => {
  assert.deepEqual((await chat("show role context", { role: "QA engineer" })).deltas, ["QA engineer"]);
});
test("chat: passes the latest turn in a conversation", async () => {
  const history = [{ role: "user", content: "Older question" }, { role: "assistant", content: "Older answer" }];
  assert.equal((await chat("Latest question", {}, history)).deltas[1], "Latest question");
});
test("chat: terminates a stream even when the provider throws", async () => {
  assert.match((await chat("simulate provider failure")).deltas[0], /Fixture provider unavailable/);
});
test("chat: terminates an empty stream", async () => {
  assert.deepEqual((await chat("empty stream fixture")).deltas, []);
});

for (const [description, input, wanted] of [
  ["inserts a missing graph declaration", "A --> B", "graph TD"],
  ["quotes a label with parentheses", "graph TD\nA[Round (DSA)] --> B", 'A["Round (DSA)"]'],
  ["preserves left-to-right layout", "graph LR\nA --> B", "graph LR"],
  ["preserves the flowchart declaration", "flowchart TB\nA --> B", "flowchart TB"],
  ["strips Markdown fences", "```mermaid\ngraph TD\nA --> B\n```", "A --> B"],
  ["keeps already quoted labels", 'graph TD\nA["Prepare"] --> B', 'A["Prepare"]'],
  ["quotes a hyphenated node label", "graph TD\nrole-1[First round] --> B", 'role-1["First round"]'],
  ["quotes labels on both ends", "A[Read] --> B[Review]", 'A["Read"] --> B["Review"]']
]) {
  test(`diagram: ${description}`, async () => {
    const result = await json(post("/api/evaluate-mermaid", { mermaid_code: input }));
    assert.equal(result.original_code, input);
    assert.equal(result.fixed_by, "deterministic_compiler");
    assert.ok(result.corrected_code.includes(wanted));
    assert.ok(!result.corrected_code.includes("```"));
  });
}

test("health: service identifies itself", async () => assert.match((await json(get("/"))).app, /Placement Copilot/));
test("health: campus dataset is loaded", async () => {
  const result = await json(get("/api/health"));
  assert.equal(result.status, "healthy");
  assert.ok(result.campus_placements_count > 0);
});
test("health: unset model credentials are reported as unavailable", async () => {
  const result = await json(get("/api/llm/status"));
  assert.equal(result.active_available.gemini, false);
  assert.equal(result.active_available.ollama, false);
});
test("input: rejects missing notice text", async () => assert.match(
  (await json(post("/api/extract-drive-context", {}), 400)).detail, /raw_page_text/));
test("input: rejects whitespace-only notice text", async () => assert.match(
  (await json(post("/api/extract-drive-context", { raw_page_text: "   " }), 400)).detail, /raw_page_text/));
test("input: rejects missing dossier company", async () => assert.match(
  (await json(post("/api/analyze", {}), 400)).detail, /company_name/));
test("input: enforces the per-minute analysis limit", async () => assert.match(
  (await json(post("/api/analyze", { company_name: "Rate Limit Example" }), 429)).detail, /rate limit/i));
test("input: rejects missing chat company", async () => assert.match(
  (await json(post("/api/chat", {}), 400)).detail, /company_name/));
test("input: rejects missing PDF URL", async () => assert.match(
  (await json(post("/api/extract-pdf-from-url", {}), 400)).detail, /url is required/));
test("input: rejects missing diagram text", async () => assert.match(
  (await json(post("/api/evaluate-mermaid", {}), 400)).detail, /mermaid_code/));

try {
  const failures = [];
  const start = performance.now();
  for (const { name, check } of tests) {
    try {
      await check();
    } catch (error) {
      failures.push({ name, error: error.message });
      console.error(`FAIL ${name}: ${error.message}`);
    }
  }
  const report = {
    suite: "local API contract checks", suite_version: 1, revision: values.revision,
    assigned: tests.length, passed: tests.length - failures.length, failures,
    duration_ms: Math.round(performance.now() - start), timestamp: new Date().toISOString()
  };
  console.log(`${report.passed}/${report.assigned} local API checks passed on ${report.revision}.`);
  if (values.save) {
    await mkdir(dirname(resolve(values.save)), { recursive: true });
    await writeFile(values.save, JSON.stringify(report, null, 2) + "\n", { flag: "wx" });
  }
  process.exitCode = failures.length ? 1 : 0;
} finally {
  await new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
}
