import { test } from "node:test"
import assert from "node:assert/strict"
import { build } from "esbuild"
import { browserPage, job, url } from "./browser.mjs"

const bundle = await build({
  entryPoints: ["src/document.ts"],
  bundle: true,
  format: "iife",
  globalName: "docs",
  write: false,
  external: ["pdfjs-dist"],
  logLevel: "silent",
})

test("file-only notice stays available when View cannot be read", async (t) => {
  const page = await browserPage(
    t,
    job.replace("</main>", '<div>Job description <a href="/jd">View</a></div></main>'),
  )
  await page.addScriptTag({ content: bundle.outputFiles[0].text })
  const scan = await page.evaluate(() => reader.readJob())
  assert.ok(scan.hasFile && scan.page.includes("Mint Clock"))
  await page.route(url.split("/jobs")[0] + "/jd", (route) => route.fulfill({ status: 403 }))
  assert.equal(await page.evaluate(() => docs.readLink()), null)
  await page.route("**/jd", (route) =>
    route.fulfill({ contentType: "text/plain", body: "Apply by 4 June" }),
  )
  assert.equal(
    await page.evaluate(async () => atob((await docs.readLink()).content)),
    "Apply by 4 June",
  )
  await page.evaluate(
    () => (document.querySelector("a[href]").href = "https://example.invalid/file"),
  )
  assert.equal(await page.evaluate(() => docs.readLink()), null)
})

test("rejects empty, oversized or disguised files and accepts manual recovery", async (t) => {
  const page = await browserPage(t)
  await page.addScriptTag({ content: bundle.outputFiles[0].text })
  for (const body of ["", "<html>Sign in", "Z".repeat(2000001), "\0"]) {
    await assert.rejects(page.evaluate((x) => docs.extractFile(new File([x], "job.txt")), body))
  }
  assert.equal(
    await page.evaluate(() => docs.extractFile(new File(["Test tools"], "job.txt"))),
    "Test tools",
  )
  assert.equal(await page.evaluate(() => docs.checkedText("  Build tools ")), "Build tools")
})
