import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { parseArgs } from "node:util";

const { values } = parseArgs({
  options: {
    url: { type: "string", default: "http://localhost:8000" },
    provider: { type: "string", default: "gemini" },
    revision: { type: "string" },
    save: { type: "string" }
  }
});
assert.ok(["gemini", "ollama"].includes(values.provider), "Choose gemini or ollama.");
assert.ok(values.revision, "Supply --revision with the backend build or commit identifier.");

const endpoint = new URL(values.url);
assert.ok(["127.0.0.1", "localhost", "[::1]"].includes(endpoint.hostname), "Use a local backend for this eval.");
const headers = { "Content-Type": "application/json" };
if (values.provider === "gemini" && process.env.GEMINI_API_KEY) {
  headers["X-Gemini-API-Key"] = process.env.GEMINI_API_KEY;
}

const dataset = await readFile(new URL("notice-cases.jsonl", import.meta.url), "utf8");
const cases = dataset.trim().split(/\r?\n/).map(line => JSON.parse(line));
assert.ok(cases.length >= 50 && new Set(cases.map(item => item.id)).size === cases.length,
  "The evaluation requires at least 50 unique labels.");
const statusResponse = await fetch(new URL("/api/llm/status", endpoint), { signal: AbortSignal.timeout(10000) });
assert.ok(statusResponse.ok, "Backend health check for the model failed.");
const status = await statusResponse.json();
const configured = status.active_available?.[values.provider] === true;
assert.ok(configured || headers["X-Gemini-API-Key"],
  "Configure the requested model provider before running this evaluation.");

const supportedFields = new Set([
  "company_name", "role", "deadline", "location", "job_type",
  "ctc_text", "eligibility_summary", "skills_required"
]);

function normalize(value) {
  return String(value ?? "").normalize("NFKC").toLowerCase()
    .replace(/[\u2010-\u2015]/g, "-").replace(/\s+/g, " ").trim();
}

function matches(actual, expected) {
  if (Array.isArray(expected)) {
    if (!Array.isArray(actual)) return false;
    return JSON.stringify(actual.map(normalize).sort()) === JSON.stringify(expected.map(normalize).sort());
  }
  return normalize(actual) === normalize(expected);
}

function unknown(value, key) {
  const empty = ["", "unknown", "not disclosed", "not specified", "not provided", "n/a"];
  if (key === "company_name") empty.push("unknown company");
  if (key === "role") empty.push("technical role");
  return (Array.isArray(value) && value.length === 0) || empty.includes(normalize(value));
}

const results = [];
async function extract(input) {
  const request = () => fetch(new URL("/api/extract-drive-context", endpoint), {
    method: "POST", headers, signal: AbortSignal.timeout(120000),
    body: JSON.stringify({ raw_page_text: input, force_refresh: true, provider: values.provider })
  });
  let started = performance.now();
  let response = await request();
  if (response.status === 429) {
    const limit = await response.json();
    const retryAfter = Number(response.headers.get("retry-after") || limit.retry_after);
    assert.ok(Number.isFinite(retryAfter) && retryAfter >= 0 && retryAfter <= 60,
      "Unexpected backend retry interval.");
    await delay((retryAfter + 1) * 1000);
    started = performance.now();
    response = await request();
  }
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const prediction = await response.json();
  return { prediction, latency_ms: Math.round(performance.now() - started) };
}

for (const item of cases) {
  const checks = Object.entries(item.expected);
  assert.ok(checks.length && checks.every(([key]) => supportedFields.has(key)), `Invalid labels for ${item.id}`);
  const input = Object.entries(item.input)
    .filter(([, value]) => typeof value === "string")
    .map(([name, value]) => `[${name}]\n${value}`).join("\n\n");
  assert.ok(input, `Missing notice text for ${item.id}`);
  try {
    const { prediction, latency_ms } = await extract(input);
    const missed = checks.filter(([key, expected]) => expected === null
      ? !unknown(prediction[key], key)
      : !matches(prediction[key], expected)).map(([key]) => key);
    results.push({ id: item.id, passed: missed.length === 0, fields: checks.length, missed, latency_ms });
  } catch (error) {
    results.push({ id: item.id, passed: false, fields: checks.length, missed: checks.map(([key]) => key),
      request_error: /^HTTP \d+$/.test(error.message) ? error.message : error.name });
  }
  const result = results.at(-1);
  console.log(`${result.id} ${result.passed ? "PASS" : "FAIL"} (${result.request_error ?? `${result.latency_ms} ms`})`);
}

const report = {
  suite: "live notice extraction", dataset: "notice-cases.jsonl", dataset_version: "2.0.0",
  dataset_sha256: createHash("sha256").update(dataset).digest("hex"), revision: values.revision,
  provider: values.provider, provider_status: status[values.provider]?.active_model ?? "model selected by backend",
  timestamp: new Date().toISOString(), assigned: cases.length,
  passed: results.filter(item => item.passed).length,
  request_errors: results.filter(item => item.request_error).length,
  fields_checked: results.reduce((sum, item) => sum + item.fields, 0),
  fields_passed: results.reduce((sum, item) => sum + item.fields - item.missed.length, 0),
  results
};
console.log(`${report.passed}/${report.assigned} notices passed; ${report.fields_passed}/${report.fields_checked} fields matched.`);
if (values.save) {
  await mkdir(dirname(resolve(values.save)), { recursive: true });
  await writeFile(values.save, JSON.stringify(report, null, 2) + "\n", { flag: "wx" });
}
if (report.request_errors) process.exitCode = 1;
