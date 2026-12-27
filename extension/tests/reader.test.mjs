import { test } from "node:test"
import assert from "node:assert/strict"
import { browserPage } from "./browser.mjs"

test("reads a nested job header, excludes personal badges and recognises a View button", async (t) => {
  const page = await browserPage(
    t,
    `<main><button>← Back to jobs</button>
    <header><a href="https://example.invalid">Sample Labs</a><div><h1>Data Intern</h1></div>
    <div><span>Full-time</span><span>Pune, Delhi</span></div>
    <aside>Applied <time>Mon, 1 Jan</time> <button>View journey</button></aside></header>
    <h2>About the role</h2><p>Maintain pipelines</p>
    <h2>Dates &amp; details</h2><div>Apply by</div><time>5 Jan</time>
    <div>Job description <button>View</button></div><div>SPR ON DUTY</div><span>private</span>
  </main>`,
  )
  const capture = await page.evaluate(() => reader.readJob())
  assert.ok(capture)
  assert.match(capture.page, /Company: Sample Labs/)
  assert.match(capture.page, /Location: Pune, Delhi/)
  assert.match(capture.page, /5 Jan/)
  assert.doesNotMatch(capture.page, /Applied|1 Jan|private|journey/)
  assert.ok(capture.hasFile)
})

test("captures one rendered job, waits for late sections and skips private text", async (t) => {
  const page = await browserPage(t)
  const result = await page.evaluate(() => {
    setTimeout(
      () =>
        document
          .querySelector("main")
          .insertAdjacentHTML("beforeend", "<h3>Key Skills Required</h3><p>Lua</p>"),
      300,
    )
    return reader.readJob()
  })
  assert.match(result.page, /Build offline tools/)
  assert.match(result.page, /3 Jan/)
  assert.match(result.page, /Lua/)
  assert.doesNotMatch(result.page, /Offer|Applied|secret|Private listing/)
  assert.equal(result.hasFile, false)
})

test("a job container marked busy keeps the capture unsettled", async (t) => {
  const page = await browserPage(t)
  const captures = await page.evaluate(async () => {
    const area = document.querySelector("[data-job-detail]") ?? document.querySelector("main")
    area.setAttribute("aria-busy", "true")
    const pending = await reader.readJob()
    area.removeAttribute("aria-busy")
    const ready = await reader.readJob()
    return [pending.unsettled, ready.unsettled]
  })
  assert.deepEqual(captures, [true, false])
})
test("rejects grids, ambiguous jobs and navigation", async (t) => {
  const page = await browserPage(t)
  for (const content of [
    '<h1>Jobs</h1><div role="grid"></div>',
    "<div>Back to jobs</div><h1>One</h1><h1>Two</h1>",
  ]) {
    await page.evaluate((html) => (document.querySelector("main").innerHTML = html), content)
    assert.equal(await page.evaluate(() => reader.readJob()), null)
  }
  assert.equal(
    await page.evaluate(() => {
      const result = reader.readJob()
      history.pushState({}, "", "/jobs/other")
      return result
    }),
    null,
  )
})

test("a similar-looking page on another host stays out of scope", async (t) => {
  const page = await browserPage(t)
  const code = await page.evaluate(() => reader.readJob.toString())
  await page.goto("https://recruit.thapar.edu.example.invalid/jobs/example")
  assert.equal(await page.evaluate("(" + code + ")()"), null)
})
