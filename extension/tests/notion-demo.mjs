import { test } from "node:test"
import assert from "node:assert/strict"
import { createInterface } from "node:readline"
import { spawn } from "node:child_process"
import { readFile } from "node:fs/promises"
import { once } from "node:events"
import { browserPage } from "./browser.mjs"

test(
  "synthetic panel → FastAPI → Notion simulator · conflict, clarification, approved update",
  { timeout: 45000 },
  async (t) => {
    const python =
      process.platform === "win32"
        ? "../backend/.venv/Scripts/python.exe"
        : "../backend/.venv/bin/python"
    const server = spawn(python, ["-X", "utf8", "../backend/tests/notion_demo.py"], {
      windowsHide: true,
      stdio: ["pipe", "pipe", "inherit"],
    })
    t.after(() => server.stdin.end())
    await once(server, "spawn")
    const lines = createInterface({ input: server.stdout })[Symbol.asyncIterator]()
    // Cold imports should finish before the panel starts its request deadline.
    const startupTimer = setTimeout(() => server.kill(), 15000)
    const startup = await lines.next().finally(() => clearTimeout(startupTimer))
    assert.equal(startup.done, false, "The local simulator exited before startup")
    assert.deepEqual(JSON.parse(startup.value), { ready: true })
    function send(data) {
      server.stdin.write(JSON.stringify(data) + "\n")
      return lines.next().then(({ value }) => JSON.parse(value))
    }
    const page = await browserPage(t)
    page.setDefaultTimeout(6000)
    await page.route("https://panel.invalid/*", async (route) => {
      const file = new URL(route.request().url()).pathname.slice(1)
      await route.fulfill({
        contentType: file.endsWith("html")
          ? "text/html"
          : file.endsWith("css")
            ? "text/css"
            : "text/javascript",
        body: await readFile("dist/" + file),
      })
    })
    await page.route("http://127.0.0.1:8000/**", async (route) => {
      const req = route.request()
      const response = await send({
        path: new URL(req.url()).pathname,
        body: req.postDataJSON(),
        session: req.headers()["x-copilot-session"] || "",
      })
      await route.fulfill(response)
    })
    await page.addInitScript(() => {
      const url = "https://recruit.thapar.edu/jobs/synthetic"
      const redirect = "https://synthetic.chromiumapp.org/notion"
      window.chrome.tabs = { query: async () => [{ id: 1, url }] }
      window.chrome.scripting = {
        executeScript: async ({ target }) => [
          {
            documentId: "demo",
            result: target.documentIds
              ? url
              : {
                  page: "Company: Orchid\nRole: Platform Engineering and Field Engineering\nCompany Website: https://example.invalid\nRequired skills: Rust\nApply by 29 Dec, 9 am\nApply by Tue, 29 Dec · 9:00 am\nStipend: INR 20000/month\nCompensation: 8 LPA on conversion",
                  hasFile: true,
                  unsettled: false,
                },
          },
        ],
      }
      window.chrome.identity = {
        getRedirectURL: () => redirect,
        launchWebAuthFlow: async ({ url }) =>
          redirect + "?code=fake-code&state=" + new URL(url).searchParams.get("state"),
      }
    })
    await page.goto("https://panel.invalid/panel.html")
    const click = (name) => page.getByRole("button", { name, exact: true }).click()
    await click("Scan job")
    await page.locator('input[type="file"]').setInputFiles({
      name: "unmatched-tracks.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("Role 1: Platform Engineering intern\nRole 2: Design intern"),
    })
    await page.getByText("File included · Check all numbers.").waitFor()
    await click("Confirm & create brief")
    await page.getByText(/Notion preview needs a verified company and role/).waitFor()
    assert.equal(await page.getByRole("button", { name: "Connect Notion" }).count(), 0)
    for (const final of [false, true]) {
      const file = [
        "Role 1: Platform Engineering intern",
        "Role 2: Field Engineering intern",
        final ? "Deadline: 29 Dec, 9 am" : "Deadline: 27 Dec, 9 am",
      ].join("\n")
      await page.locator('input[type="file"]').setInputFiles({
        name: "synthetic-notice.txt",
        mimeType: "text/plain",
        buffer: Buffer.from(file),
      })
      await page.getByText("File included · Check all numbers.").waitFor()
      await click("Confirm & create brief")
      await click("Connect Notion")
      await page.getByLabel("Applications data source").selectOption({ index: 1 })
      await page.getByLabel("Company research data source").selectOption({ index: 2 })
      await click("Load properties")
      await page.getByLabel("Hiring cycle").fill("2026")
      await click("Preview Notion changes")
      await page
        .getByText(final ? "Proposed · 29 Dec, 9 am" : "Withheld · deadline", { exact: true })
        .waitFor()
      const expected = { applications: Number(final), companies: Number(final), writes: final ? 3 : 0 }
      assert.deepEqual(await send({ path: "counts" }), expected)
      if (!final) {
        await click("Decline")
        await page.getByText("Declined. Nothing was written.").waitFor()
        assert.deepEqual(await send({ path: "counts" }), expected)
        await click("Preview Notion changes")
        await page.getByText("Withheld · deadline", { exact: true }).waitFor()
      }
      await click("Save to Notion")
      await page.getByText("Saved and verified in Notion.").waitFor()
      await click("Disconnect")
      await page.getByText("Connect Notion", { exact: true }).waitFor()
      const result = await send({ path: "inspect", final })
      assert.equal(result.writes, final ? 4 : 3)
    }
  },
)
