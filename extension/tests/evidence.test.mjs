import { test } from "node:test"
import assert from "node:assert/strict"
import { build } from "esbuild"

const code = await build({
  entryPoints: ["src/evidence.ts"],
  bundle: true,
  format: "esm",
  write: false,
})
const { merge } = await import(
  "data:text/javascript;base64," + Buffer.from(code.outputFiles[0].text).toString("base64")
)

test("listing metadata and two matching internship tracks preserve the job heading", () => {
  const { groups } = merge({
    page: "Company: Example Labs\nRole: Platform Engineering and Field Engineering\nCompany Website: https://example.test\nCompany Headquarters: Example City\nApply by 28 Dec, 9 am\nApply by Mon, 28 Dec · 9:00 am\nInternship with PPO",
    file: "Role 1: Platform Engineering intern\nRole 2: Field Engineering intern\nInternship details",
  })
  for (const field of ["company", "role", "deadline", "job_type"]) {
    const group = groups.find((group) => group.field === field)
    assert.equal(group.disputed, false, field)
    assert.equal(group.clauses.length, 1, field)
  }
})

test("duplicate track numbers keep the role disputed", () => {
  const { groups } = merge({
    page: "Company: Example Labs\nRole: Platform Engineering and Field Engineering",
    file: "Role 1: Platform Engineering intern\nRole 1: Field Engineering intern",
  })
  assert.equal(groups.find((group) => group.field === "role").disputed, true)
})

test("one clause keeps two citations, deadlines and eligibility stay disputed", () => {
  const { groups, excerpts } = merge({
    page: "Company: Wax Ocean\nRole: Designer\nOffer\nAccount ID: secret\nApply by 10 June\nSkills: Figma\nMinimum CGPA\n7",
    file: "Deadline: 9 June\nRequired skills: FIGMA.\nCGPA above 7\nApplied Tue\nContact: secret",
  })
  const group = (k) => groups.find((g) => g.field === k)
  assert.equal(group("required_skills").clauses.length, 1)
  assert.deepEqual(
    group("required_skills").clauses[0].references.map((x) => x.source),
    ["page", "file"],
  )
  assert.deepEqual(
    group("deadline").clauses.map((c) => c.text),
    ["10 June", "9 June"],
  )
  assert.ok(group("deadline").disputed && group("eligibility").disputed)
  assert.doesNotMatch(JSON.stringify(excerpts), /secret|Offer|Applied/)
})
test("unread file, separate stipend and conditional conversion, unknowns", () => {
  const value = merge({
    page: "Stipend: ₹20k/month\nPPO only on review: 8 LPA\nDeadline: TBD",
    file: null,
  })
  assert.equal(value.unread, true)
  assert.deepEqual(
    value.groups.map((g) => g.field),
    ["stipend", "compensation"],
  )
  assert.match(value.groups[1].clauses[0].text, /only on review/)
  assert.throws(() => merge({ paste: "test\n".repeat(2001) }))
})

test("redaction does not remove a legitimate pay range", () => {
  const { excerpts } = merge({
    page: "Stipend: INR 70000-80000/month\nStudent ID: omitted\nRead https://example.invalid/private\nMail a@example.invalid",
  })
  assert.equal(excerpts[0].text, "INR 70000-80000/month")
  assert.doesNotMatch(JSON.stringify(excerpts), /example|omitted/)
})

test("program phases are distinct from a job duration and repeated pay cards keep their scope", () => {
  const page = [
    "Program Structure",
    "2-week orientation",
    "6-month training program",
    "Compensation",
    "Degree A",
    "₹9 LPA",
    "CTC",
    "₹12,000/mo stipend",
    "Degree B",
    "₹9 LPA",
    "CTC",
    "₹12,000/mo stipend",
    "Hiring process",
    "Panel",
  ].join("\n")
  const { groups } = merge({ page })
  assert.ok(!groups.some((g) => g.disputed || g.field === "duration"))
  const clauses = (field) => groups.find((g) => g.field === field).clauses
  assert.deepEqual(
    clauses("compensation").map((c) => c.text),
    ["Degree A / Degree B — ₹9 LPA CTC"],
  )
  assert.deepEqual(
    clauses("stipend").map((c) => c.text),
    ["Degree A / Degree B — ₹12,000/mo stipend"],
  )
  assert.ok(clauses("description").some((c) => c.text === "2-week orientation"))
  assert.ok(
    merge({ page, file: "Compensation: ₹14 LPA" }).groups.find((g) => g.field === "compensation")
      .disputed,
  )
})
