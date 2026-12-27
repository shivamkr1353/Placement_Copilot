import { test } from "node:test"
import assert from "node:assert/strict"
import { readFile } from "node:fs/promises"
import { build } from "esbuild"
import { browserPage } from "./browser.mjs"

const secret = "fictional test phrase only"

test("snapshot omits private and unsupported content and requires a verified identity", async () => {
  const bundle = await build({
    entryPoints: ["src/reports.ts"], bundle: true, format: "esm", write: false,
  })
  const { snapshot, commonTopics } = await import(
    "data:text/javascript;base64," + Buffer.from(bundle.outputFiles[0].text).toString("base64")
  )
  const claims = ["company", "role", "deadline", "stipend"].map((field, i) => ({
    field, value: ["Maple", "Assistant", "27 Dec", "invented amount"][i],
    citations: ["page:" + (i + 1)],
  }))
  const verification = Object.fromEntries(claims.map((c) => [c.field, { ...c, status: "reported" }]))
  verification.stipend.status = "unknown"
  const brief = { claims, verification, unread: true, resume: "private fixture" }
  const preview = { groups: claims.map((c) => ({
    field: c.field, disputed: c.field === "deadline", clauses: [{ text: c.value }],
  })) }
  const result = snapshot(brief, preview)
  assert.equal(result.unread, true)
  assert.deepEqual(result.withheld, ["deadline", "stipend"])
  assert.doesNotMatch(JSON.stringify(result), /private fixture|27 Dec|invented amount/)
  assert.deepEqual(commonTopics(result, result), [])
  verification.role.status = "unknown"
  assert.equal(snapshot(brief, preview), null)
})

async function setup(t) {
  const page = await browserPage(t)
  page.setDefaultTimeout(6000)
  await page.setViewportSize({ width: 364, height: 780 })
  await page.route("https://panel.invalid/*", async (route) => {
    const file = new URL(route.request().url()).pathname.slice(1)
    await route.fulfill({
      contentType: file.endsWith("html") ? "text/html" : file.endsWith("css") ? "text/css" : "text/javascript",
      body: await readFile("dist/" + file),
    })
  })
  const requests = []
  await page.route("http://127.0.0.1:8000/**", async (route) => {
    const body = route.request().postDataJSON()
    requests.push(body)
    const claims = body.excerpts.map(({field, text, line}) => ({
      field, value: text, status: "reported", citations: ["page:" + line],
    }))
    await route.fulfill({ json: { claims, unread: false, missing: [],
      verification: Object.fromEntries(claims.map((c) => [c.field,c])) } })
  })
  await page.addInitScript(() => {
    const url = "https://recruit.thapar.edu/jobs/test"
    window.chrome.tabs = { query: async () => [{ url, id: 1 }] }
    window.chrome.scripting = { executeScript: async ({target}) => [{
      documentId: "synthetic",
      result: target.documentIds ? url : { page: window.notice, unsettled: false, hasFile: false },
    }] }
  })
  await page.goto("https://panel.invalid/panel.html")
  return {page, requests}
}

test("private reports survive reload, preserve pay conditions and cite both skill sources", async (t) => {
  const {page, requests} = await setup(t)
  const click = (name) => page.getByRole("button", {name, exact:true}).click()
  const pass = () => page.getByLabel("Passphrase", {exact:true})
  const scan = async (notice) => {
    await page.evaluate((text) => { window.notice = text }, notice)
    await click("Scan job")
    await click("Confirm & create brief")
    await page.getByText("Placement brief").waitFor()
  }
  await scan("Company: Orchid\nRole: Analyst\nRequired skills: Rust, Lua\nStipend: INR 20000/month\nCompensation: 8 LPA only on conversion")
  await click("Open saved reports")
  await pass().fill(secret)
  await page.getByLabel("Repeat passphrase").fill(secret)
  await click("Set passphrase")
  await click("Save this report")
  await page.getByText("Report saved", {exact:true}).waitFor()
  const stored = () => page.evaluate(() => JSON.stringify(localStorage))
  const original = await stored()
  assert.doesNotMatch(original, /Orchid|Rust|fictional|Analyst/)
  page.once("dialog", d => d.accept())
  await click("Discard & start over")
  await scan("Company: Cedar\nRole: Engineer\nLocation: North\nSkills: RUST, Kotlin\nStipend: INR 24000/month")
  await page.evaluate(() => {
    const save = Storage.prototype.setItem
    Storage.prototype.setItem = function () {
      Storage.prototype.setItem = save
      throw new DOMException("Full", "QuotaExceededError")
    }
  })
  await click("Save this report")
  await page.getByText(/Save failed/).waitFor()
  assert.equal(await stored(), original)
  await click("Save this report")
  await page.getByText("Shared required skills").waitFor()
  await page.reload()
  await page.context().setOffline(true)
  assert.doesNotMatch(await page.locator("body").innerText(), /Orchid|Cedar/)
  await click("Open saved reports")
  await pass().fill("another test phrase")
  await click("Unlock reports")
  await page.getByText(/Could not open/).waitFor()
  assert.doesNotMatch(await page.locator("body").innerText(), /Orchid|Cedar/)
  await pass().fill(secret)
  await click("Unlock reports")
  const articles = page.locator(".comparison article")
  const shared = await articles.first().innerText()
  assert.match(shared, /Rust/)
  assert.match(shared, /A · page:3 \/ B · page:4/)
  assert.doesNotMatch(shared, /Lua|Kotlin/)
  const stipend = await articles.nth(1).innerText()
  assert.match(stipend, /20000\/month/)
  assert.match(stipend, /24000\/month/)
  assert.doesNotMatch(stipend, /LPA/)
  assert.match(await articles.nth(2).innerText(), /8 LPA only on conversion/)
  await page.getByLabel("Report B").selectOption("0")
  await page.getByText("Choose two different reports.").waitFor()
  assert.equal(await page.getByText("Shared required skills").count(), 0)
  await click("Lock reports")
  assert.doesNotMatch(await page.locator("body").innerText(), /Orchid|Cedar/)
  assert.equal(requests.length, 2)
  assert.doesNotMatch(JSON.stringify(requests), /fictional/)
})

test("rescan keeps the reviewed deadline through failure, formatting and cancelled replacement", async (t) => {
  const {page, requests} = await setup(t)
  const click = (name) => page.getByRole("button", {name, exact:true}).click()
  const stored = () => page.evaluate(() => JSON.stringify(localStorage))
  const notice = (deadline) => page.evaluate((date) => {
    window.notice = date ? "Company: Orchid\nRole: Analyst\nApply by " + date : ""
  }, deadline)
  await notice("29 Dec")
  await click("Scan job")
  await click("Confirm & create brief")
  await page.getByText("Placement brief").waitFor()
  await click("Open saved reports")
  await page.getByLabel("Passphrase", {exact:true}).fill(secret)
  await page.getByLabel("Repeat passphrase").fill(secret)
  await click("Set passphrase")
  await click("Save this report")
  await page.getByText("Report saved", {exact:true}).waitFor()
  const original = await stored()
  await notice("")
  await click("Rescan report A")
  await page.getByRole("alert").waitFor()
  await page.getByText(/Freshness unknown · Saved report retained/).waitFor()
  assert.match(await page.locator(".comparison").innerText(), /29 Dec/)
  assert.equal(await stored(), original)
  assert.equal(requests.length, 1)
  await notice("29   DEC.")
  await click("Retry rescan")
  await click("Confirm & create brief")
  await page.getByText("No changes to reviewed facts.").waitFor()
  assert.equal(await stored(), original)
  await notice("27 Dec")
  await click("Retry rescan")
  await click("Confirm & create brief")
  await page.getByText("Saved · 29 Dec").waitFor()
  await page.getByText("Rescan · 27 Dec").waitFor()
  assert.equal(requests.length, 3)
  page.once("dialog",d => d.dismiss())
  await click("Review replacement")
  assert.equal(await stored(), original)
  await page.evaluate(() => {
    const save = Storage.prototype.setItem
    Storage.prototype.setItem = function () {
      Storage.prototype.setItem = save
      throw new DOMException("Full", "QuotaExceededError")
    }
  })
  page.once("dialog",d => d.accept())
  await click("Review replacement")
  await page.getByText(/Replacement failed/).waitFor()
  assert.equal(await stored(), original)
  await page.getByText("Rescan · 27 Dec").waitFor()
  page.once("dialog",d => d.accept())
  await click("Review replacement")
  await page.getByText("Report saved", {exact:true}).waitFor()
  assert.notEqual(await stored(), original)
  await page.reload()
  await click("Open saved reports")
  await page.getByLabel("Passphrase", {exact:true}).fill(secret)
  await click("Unlock reports")
  await page.locator(".comparison").waitFor()
  const reviewed = await page.locator(".comparison").innerText()
  assert.match(reviewed, /27 Dec/)
  assert.doesNotMatch(reviewed, /29 Dec/)
})

test("revision guards protect scope, missing documents, disputes and pay conditions", async () => {
  const bundle = await build({
    entryPoints: ["src/rescan.ts"], bundle: true, format: "esm", write: false,
  })
  const { compareRevision, postingFingerprint } = await import(
    "data:text/javascript;base64," + Buffer.from(bundle.outputFiles[0].text).toString("base64")
  )
  const posting = await postingFingerprint("https://example.invalid/jobs/a?preview=one#top")
  assert.equal(posting, await postingFingerprint("https://example.invalid/jobs/a/"))
  const fact = (value, ref = "page:1") => ({ value, refs: [ref] })
  const facts = { company: fact("Mint"), role: fact("Tester"), deadline: fact("8 Jan","file:2"),
    compensation: fact("6 LPA on conversion") }
  const saved = { posting, facts, withheld: [], unread:false }
  const diff = (override) => compareRevision(saved, { ...saved, ...override })
  assert.ok(diff({posting:"different"}).mismatch)
  assert.ok(diff({facts:{...facts,role:fact("Other")}}).mismatch)
  assert.ok(diff({unread:true}).incomplete)
  assert.ok(diff({unsettled:true}).incomplete)
  assert.ok(diff({facts:{...facts,deadline:fact("8 Jan")}}).incomplete)
  const partial = diff({facts:{...facts,deadline:fact("9 Jan"), location:fact("Remote", "file:5")}})
  assert.deepEqual(partial.missing, ["deadline"])
  assert.ok(partial.incomplete)
  const { deadline, ...remaining } = facts
  assert.deepEqual(diff({facts:remaining}).missing, ["deadline"])
  assert.ok(diff({facts:remaining,withheld:["deadline"]}).incomplete)
  assert.deepEqual(diff({facts:{...facts,deadline:fact("8  JAN.", "file:22")}}).changed, [])
  assert.deepEqual(diff({facts:{...facts,compensation:fact("6 LPA")}}).changed, ["compensation"])
})

test("Notion stays optional, previews before approval and checks interrupted saves without replay", async (t) => {
  const { page } = await setup(t)
  await page.evaluate(() => {
    window.notice = "Company: Orchid\nRole: Analyst\nRequired skills: Rust\nApply by 12 Jan"
    window.chrome.identity = {
      launchWebAuthFlow: async () => "https://synthetic.chromiumapp.org/notion?state=demo&code=synthetic",
      getRedirectURL: () => "https://synthetic.chromiumapp.org/notion",
    }
  })
  const requests = []
  const fields = {company:"title",key:"rich_text"}
  const source = {properties:Object.entries(fields).map(([id,type])=>({id,name:id,type}))}
  const changes = {applications:"Jobs",research:"Companies",applicationDatabase:"one",companyDatabase:"two",
    applicationMapping:{company:"Employer"},companyMapping:{},application:{company:{before:"",after:"Orchid"}},
    company:{},blocks:[{kind:"heading_2",before:"",after:"Analyst · 2026"}],withheld:["deadline"],revision:"check"}
  let disabled = true
  await page.route("http://127.0.0.1:8000/api/v1/notion/*", async route=>{
    const step = route.request().url().split("/").pop()
    if (disabled) return route.fulfill({status:404,json:{}})
    const body = route.request().postDataJSON()
    requests.push({step,body})
    const replies = {
      start:{session:"demo-only",url:"https://api.notion.com/v1/oauth/authorize?state=demo"},
      exchange:{workspace:"Practice",sources:[{id:"jobs",name:"Jobs"},{id:"research",name:"Companies"}]},
      schema:{application:source,company:source,types:{application:fields,company:fields}},
      preview:{preview:"demo-preview",workspace:"Practice",changes},
      commit:{status:"declined"},
      status:{status:"interrupted",steps:["company"]},
    }
    if(step==="commit" && body.approved) return route.abort()
    return route.fulfill({json:replies[step]})
  })
  const click = name => page.getByRole("button",{name,exact:true}).click()
  await click("Scan job")
  await click("Confirm & create brief")
  await click("Connect Notion")
  await page.getByText(/Notion is disabled/).waitFor()
  await page.getByText("Placement brief").waitFor()
  disabled=false
  await click("Connect Notion")
  await page.getByLabel("Applications data source").selectOption("jobs")
  await page.getByLabel("Company research data source").selectOption("research")
  await click("Load properties")
  await page.getByLabel("Hiring cycle").fill("2026")
  await click("Compare resume lines")
  await page.getByLabel("Resume lines").fill("Synthetic-private example")
  await click("Preview Notion changes")
  await page.getByText("Withheld · deadline").waitFor()
  assert.equal(await page.getByLabel("Hiring cycle").isDisabled(),true)
  assert.equal(requests.some(r=>r.step==="commit"),false)
  await click("Decline")
  await page.getByText("Declined. Nothing was written.").waitFor()
  await click("Preview Notion changes")
  await click("Save to Notion")
  await page.getByText(/Action interrupted/).waitFor()
  await click("Check save status")
  await page.getByText(/Verified steps · company/).waitFor()
  assert.deepEqual(requests.filter(r=>r.step==="commit").map(r=>r.body.approved),[false,true])
  assert.doesNotMatch(JSON.stringify(requests), /Synthetic-private/)
  await click("Disconnect")
  await page.getByText("Connect Notion",{exact:true}).waitFor()
})
