import { test } from "node:test"
import assert from "node:assert/strict"
import { readFile } from "node:fs/promises"
import { browserPage } from "./browser.mjs"

async function panel(t, invalidOnce = false, skills = false) {
  const page = await browserPage(t)
  page.setDefaultTimeout(10000)
  await page.setViewportSize({ width: 364, height: 780 })
  const bodies = []
  await page.route("https://panel.invalid/*", async (route) => {
    const name = new URL(route.request().url()).pathname.slice(1)
    await route.fulfill({
      contentType: name.endsWith("html")
        ? "text/html"
        : name.endsWith("css")
          ? "text/css"
          : "text/javascript",
      body: await readFile("dist/" + name),
    })
  })
  await page.route("http://127.0.0.1:8000/**", async (route) => {
    bodies.push(route.request().postDataJSON())
    if (bodies.length === 1) return route.abort()
    const citations = invalidOnce && bodies.length === 2 ? ["file:999"] : ["page:2"]
    const required = { status: "reported", value: "Rust, Lua", citations: ["page:6"] }
    await route.fulfill({
      json: {
        claims: [
          { field: "role", value: "Lab Tester", status: "corrected", citations },
          ...(skills ? [{ field: "required_skills", ...required }] : []),
        ],
        verification: {
          role: { status: "unknown", value: null, citations },
          ...(skills ? { required_skills: required } : {}),
        },
        missing: ["deadline"],
        unread: true,
      },
    })
  })
  await page.addInitScript((skills) => {
    const url = "https://recruit.thapar.edu/jobs/one"
    const listeners = new Set()
    window.activateTab = () => listeners.forEach((fn) => fn({ tabId: 2 }))
    window.chrome.tabs = {
      query: async () => [{ url, id: 1 }],
      onActivated: {
        addListener: (fn) => listeners.add(fn),
        removeListener: (fn) => listeners.delete(fn),
      },
    }
    window.chrome.scripting = {
      executeScript: async ({ target }) => [
        {
          documentId: "test",
          result: target.documentIds
            ? url
            : {
                hasFile: true,
                unsettled: false,
                page: "Company: Mint Clock\nRole: Lab Intern\nOffer\nJob description\nApply by 12 Jan" +
                  (skills ? "\nRequired skills: Rust, Lua" : ""),
              },
        },
      ],
    }
  }, skills)
  await page.goto("https://panel.invalid/panel.html")
  await page.getByText("Scan job").click()
  await page.getByText("Edit role", { exact: true }).click()
  await page.getByLabel("Role", { exact: true }).fill("Lab Tester")
  return { page, bodies }
}

test("approval gates sending, survives failed request and offline state, preserves original", async (t) => {
  const { page, bodies } = await panel(t)
  assert.equal(bodies.length, 0)
  await page.getByText("Confirm & create brief").click()
  await page.getByRole("alert").waitFor()
  assert.equal(bodies.length, 1)
  await page.context().setOffline(true)
  const retry = page.getByText("Retry brief")
  await page.getByText(/Offline ·/).waitFor()
  assert.ok(await retry.isDisabled())
  await page.context().setOffline(false)
  await retry.click()
  await page.getByText("Placement brief").waitFor()
  await page.getByText(/Unknown · Check the source/).waitFor()
  await page.getByText("Your edit · Lab Tester").waitFor()
  await page.getByText(/No verified skills list/).waitFor()
  assert.equal(bodies.length, 2)
  assert.deepEqual(bodies[0], bodies[1])
  assert.equal(bodies[1].corrections.role, "Lab Tester")
  assert.ok(bodies[1].excerpts.some((e) => e.text === "Lab Intern"))
  assert.ok(bodies[1].approved && bodies[1].unread)
  assert.doesNotMatch(JSON.stringify(bodies), /Offer|https:/)
  assert.equal(await page.evaluate(() => document.body.scrollWidth <= innerWidth), true)
})

test("private comparison recovers offline, clears on tab change and stays out of resubmission", async (t) => {
  const { page, bodies } = await panel(t, false, true)
  await page.getByText("Confirm & create brief").click()
  await page.getByText("Retry brief").click()
  const open = page.getByText("Compare resume lines")
  await open.click()
  const requests = []
  page.on("request", (req) => requests.push(req.url()))
  await page.context().setOffline(true)
  const check = page.getByText("Check evidence")
  const input = page.getByLabel("Resume lines")
  await check.click()
  await page.getByText(/Paste 1–12,000/).waitFor()
  await input.fill("Synthetic-only marker\nDesigned a Rust simulator.")
  await check.click()
  await page.getByText(/Possible evidence · Resume line 2/).waitFor()
  await page.getByText("No clear evidence in these lines").waitFor()
  assert.equal(await input.inputValue(), "")
  await page.evaluate(() => window.activateTab())
  await open.click()
  assert.equal(await page.getByText(/Possible evidence/).count(), 0)
  await input.fill("Synthetic-only marker")
  await page.evaluate(() => window.activateTab())
  await open.click()
  assert.equal(await input.inputValue(), "")
  assert.deepEqual(requests, [])
  assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length), 0)
  await page.context().setOffline(false)
  await input.fill("Synthetic-only marker")
  await page.getByText("Confirm & create brief").click()
  await open.waitFor()
  assert.equal(bodies.length, 3)
  assert.doesNotMatch(JSON.stringify(bodies), /Synthetic-only/)
})

test("two separate sessions for the same job cannot see each other's resume fit", async (t) => {
  const first = await panel(t, false, true)
  const second = await panel(t, false, true)
  for (const { page } of [first, second]) {
    await page.getByText("Confirm & create brief").click()
    await page.getByText("Retry brief").click()
    await page.getByText("Compare resume lines").click()
    assert.equal(await page.getByLabel("Resume lines").inputValue(), "")
    assert.equal(await page.getByText(/Possible evidence/).count(), 0)
    await page.getByLabel("Resume lines").fill(
      page === first.page ? "Designed a Rust simulator." : "Tested a Lua library.",
    )
    await page.getByText("Check evidence").click()
  }
  for (const { page } of [first, second]) {
    const match = page.locator("article").filter({ hasText: "Possible evidence" })
    assert.equal(await match.locator("strong").innerText(), page === first.page ? "Rust" : "Lua")
    await page.getByText("Clear private fit").click()
    assert.equal(await match.count(), 0)
  }
})

test("unresolved citations keep edits available for a safe retry", async (t) => {
  const { page, bodies } = await panel(t, true)
  await page.getByText("Confirm & create brief").click()
  await page.getByText("Retry brief").click()
  await page.getByText("Retry brief").waitFor()
  assert.equal(await page.getByLabel("Role", { exact: true }).inputValue(), "Lab Tester")
  await page.getByText("Retry brief").click()
  await page.getByText("Your edit · Lab Tester").waitFor()
  assert.equal(bodies.length, 3)
})

test("real text PDF extracted locally, failure retains preview, paste restores missing content", async (t) => {
  const { page, bodies } = await panel(t)
  const sheet = await page.context().newPage()
  await sheet.setContent("<p>Skills: Robot testing</p>")
  const pdf = await sheet.pdf()
  const input = page.locator("input[type=file]")
  await input.setInputFiles({ name: "notice.pdf", mimeType: "application/pdf", buffer: pdf })
  await page.getByText("Robot testing", { exact: true }).first().waitFor()
  await input.setInputFiles({
    name: "bad.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("bad"),
  })
  await page.getByRole("alert").waitFor()
  assert.ok(await page.getByText("Robot testing", { exact: true }).first().isVisible())
  await page.getByText("Paste job text").click()
  await page.getByLabel("Job text").fill("Deadline: 10 Jan")
  await page.getByText("Use pasted text").click()
  await page.getByText(/Conflicting values/).waitFor()
  assert.equal(await page.getByLabel("Role", { exact: true }).inputValue(), "Lab Tester")
  assert.equal(bodies.length, 0)
})
