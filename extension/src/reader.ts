export const ORIGIN = "https://recruit.thapar.edu"

export type Capture = { page: string; hasFile: boolean; unsettled: boolean }
export class ScanError extends Error {}

// Chrome serialises this function into the active tab's isolated world.
export async function readJob(): Promise<Capture | null> {
  if (location.origin !== "https://recruit.thapar.edu") return null
  const start = location.href
  const root = () =>
    document.querySelector<HTMLElement>("[data-job-detail]") ??
    document.querySelector<HTMLElement>("main, [role=main]") ??
    document.body
  const isLoading = (area: HTMLElement) =>
    area.matches('[aria-busy="true"]') || !!area.querySelector('[aria-busy="true"]')
  let last = "",
    steady = 0
  for (let i = 0; i < 15; i++) {
    await new Promise((resolve) => setTimeout(resolve, 160))
    if (location.href !== start) return null
    const area = root()
    const current = area.innerText
    steady = current === last ? steady + 1 : 0
    last = current
    if (steady >= 4 && !isLoading(area)) break
  }

  const area = root()
  if (
    area.querySelector('[role=grid], [data-job-list], input[placeholder*="Search role" i]') ||
    document.querySelectorAll("[data-job-detail]").length > 1
  )
    return null
  const ignore =
    "nav,footer,[hidden],[aria-hidden=true],[data-private],[data-other-jobs],[data-job-card],[data-application-status],[data-account],form,script,style"
  const visible = (e: HTMLElement) =>
    !e.closest(ignore) && e.checkVisibility({ visibilityProperty: true })
  const headings = [...area.querySelectorAll<HTMLElement>("h1, [data-job-role]")].filter(visible)
  if (!headings.length) {
    const first = [...area.querySelectorAll<HTMLElement>("h2")].find(visible)
    if (first && !/^(about the role|eligibility|dates & details)$/i.test(first.innerText.trim()))
      headings.push(first)
  }
  if (headings.length !== 1 || (!/back to jobs/i.test(last) && !area.matches("[data-job-detail]")))
    return null
  const heading = headings[0]
  const header = heading.closest("header")
  const employerLinks = [...(header?.querySelectorAll<HTMLAnchorElement>("a[href]") ?? [])].filter(
    (link) =>
      visible(link) &&
      link.innerText.trim() &&
      link.compareDocumentPosition(heading) & Node.DOCUMENT_POSITION_FOLLOWING,
  )
  const company =
    area.querySelector<HTMLElement>("[data-company]") ??
    (employerLinks.length === 1 ? employerLinks[0] : heading.previousElementSibling)
  if (!(company instanceof HTMLElement) || !visible(company)) return null
  const name = company.innerText.trim(),
    role = heading.innerText.trim()
  if (
    !name ||
    !role ||
    /\n/.test(name + role) ||
    /^jobs$/i.test(role) ||
    name.length > 300 ||
    role.length > 300
  )
    return null

  // Read rendered text, including content outside the viewport. Drop unrelated subtrees.
  const lines = ["Company: " + name, "Role: " + role]
  const walker = document.createTreeWalker(area, NodeFilter.SHOW_TEXT)
  let previousBlock: Element | null = null
  let withinJob = false,
    section = false,
    hasFile = false
  while (walker.nextNode()) {
    const node = walker.currentNode
    const el = node.parentElement!
    const text = node.textContent?.trim()
    if (!text || !visible(el)) continue
    if (heading.contains(node)) {
      withinJob = true
      continue
    }
    if (!withinJob) continue
    if (
      /^(related jobs|other jobs|similar roles|spr on duty|recommended jobs|your application|feedback)$/i.test(
        text,
      )
    ) {
      section = false
      if (/jobs|roles/i.test(text)) break
      continue
    }
    if (
      /^(about the role|role overview|eligibility|key skills required|responsibilities|job description|posted|dates & details|apply by|stipend|compensation|hiring process|location|duration|deadline|salary|selection process|job type|skills)\b/i.test(
        text,
      )
    )
      section = true
    if (!section) {
      if (/^(internship|full.time|part.time|\d+[- ]month)/i.test(text)) lines.push(text)
      const afterType = /^(internship|full.time|part.time)\b/i.test(lines.at(-1)!)
      if (
        /^(pan india|remote|hybrid)$/i.test(text) ||
        (header?.contains(node) &&
          afterType &&
          /^[\p{L} .'-]+(?:,\s*[\p{L} .'-]+)+$/u.test(text) &&
          !/applied|selected|rejected|offer|journey/i.test(text))
      )
        lines.push("Location: " + text)
      continue
    }
    if (/^view$/i.test(text) && /job description/i.test(lines.at(-1)!)) {
      hasFile = true
      continue
    }
    if (
      el.closest("button, a") ||
      /^(applied\b|view journey|offer$|selected$|shortlisted$|not shortlisted$|not selected|rejected$|application status|application date|my status)/i.test(
        text,
      )
    )
      continue
    const block = el.closest("p,li")
    if (block && previousBlock === block) {
      lines[lines.length - 1] += " " + text
    } else lines.push(text)
    previousBlock = block
  }
  const page = lines.join("\n")
  if (location.href !== start || page.length > 50000 || lines.length <= 2) return null
  return { page, hasFile, unsettled: steady < 4 || isLoading(area) }
}

export async function scan() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
  if (!tab?.id || !tab.url)
    throw new ScanError(
      "Click the extension toolbar icon on the job tab to grant temporary access.",
    )
  if (new URL(tab.url).origin !== ORIGIN)
    throw new ScanError("Open a job on recruit.thapar.edu before scanning.")
  const [result] = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    func: readJob,
  })
  if (!result?.result || !result.documentId)
    throw new ScanError(
      "Could not identify a single job. Check the job heading and expand the details.",
    )
  return { ...result.result, tabId: tab.id, documentId: result.documentId, url: tab.url }
}

export type Scan = NonNullable<Awaited<ReturnType<typeof scan>>>
