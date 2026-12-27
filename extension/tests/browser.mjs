import { chromium } from "playwright-core"
import { build } from "esbuild"

export const url = "https://recruit.thapar.edu/jobs/example"
export const job =
  '<main><a>Back to jobs</a><div>Mint Clock</div><h1>Lab Intern</h1><span>Offer</span><div>Applied Tue</div><h2>About the role</h2><p>Build <b>offline</b> tools</p><aside hidden>Account ID: secret</aside><section data-other-jobs>Private listing</section><div style="height:1600px"></div><div>Apply by</div><div>3 Jan</div></main>'

export async function browserPage(t, html = job) {
  const browser = await chromium.launch({ channel: "chrome", headless: true })
  t.after(() => browser.close())
  const context = await browser.newContext()
  const page = await context.newPage()
  await page.route("**/*", (route) => route.fulfill({ contentType: "text/html", body: html }))
  await page.goto(url)
  const bundle = await build({
    entryPoints: ["src/reader.ts"],
    bundle: true,
    format: "iife",
    globalName: "reader",
    write: false,
  })
  await page.addScriptTag({ content: bundle.outputFiles[0].text })
  return page
}
