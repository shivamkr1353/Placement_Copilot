import type { Scan } from "./reader"

export async function stillHere(job: Scan) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
  if (tab?.id !== job.tabId || tab.url !== job.url) return false
  const [result] = await chrome.scripting.executeScript({
    target: { tabId: job.tabId, documentIds: [job.documentId] },
    func: () => location.href,
  })
  return result?.result === job.url
}

// Execute only on an explicit View request. Keep the address inside the tab.
export async function readLink() {
  if (location.origin !== "https://recruit.thapar.edu") return null
  const root = document.querySelector("[data-job-detail],main,[role=main]") ?? document.body
  const links = [...root.querySelectorAll<HTMLAnchorElement>("a[href]")].filter(
    (link) =>
      link.checkVisibility({ visibilityProperty: true }) &&
      /^view$/i.test(link.innerText.trim()) &&
      /job description/i.test(link.parentElement?.innerText ?? ""),
  )
  if (links.length !== 1) return null
  const url = new URL(links[0].href)
  if (url.origin !== location.origin || url.username || url.password || url.search || url.hash)
    return null
  const response = await fetch(url, {
    credentials: "omit",
    redirect: "error",
    referrerPolicy: "no-referrer",
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  })
  const type = response.headers.get("content-type")?.split(";")[0]
  if (!response.ok || !response.body || !type || !["application/pdf", "text/plain"].includes(type))
    return null
  const reader = response.body.getReader()
  let data = ""
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    if (data.length + value.length > 2_000_000) {
      await reader.cancel()
      return null
    }
    for (let i = 0; i < value.length; i += 8192)
      data += String.fromCharCode(...value.subarray(i, i + 8192))
  }
  return { type, content: btoa(data) }
}

export async function linkedText(job: Scan) {
  if (!job.hasFile || !(await stillHere(job))) throw Error()
  const [entry] = await chrome.scripting.executeScript({
    target: { tabId: job.tabId, documentIds: [job.documentId] },
    func: readLink,
  })
  if (!entry.result || !(await stillHere(job))) throw Error()
  const { content, type } = entry.result
  const data = Uint8Array.from(atob(content), (c) => c.charCodeAt(0))
  return extractFile(new File([data], type === "application/pdf" ? "job.pdf" : "job.txt", { type }))
}

export function checkedText(text: string) {
  if (
    !text.trim() ||
    text.length > 50000 ||
    text.includes("\0") ||
    /<(!doctype|html|script|body)\b/i.test(text)
  )
    throw Error()
  return text.trim()
}

export async function extractFile(file: File) {
  if (file.size > 2_000_000 || !file.size) throw Error()
  const bytes = new Uint8Array(await file.arrayBuffer())
  if (/\.txt$/i.test(file.name) && (!file.type || file.type === "text/plain")) {
    return checkedText(new TextDecoder("utf-8", { fatal: true }).decode(bytes))
  }
  if (
    !/\.pdf$/i.test(file.name) ||
    (file.type && file.type !== "application/pdf") ||
    new TextDecoder().decode(bytes.slice(0, 5)) !== "%PDF-"
  )
    throw Error()
  const pdf = await import("pdfjs-dist")
  pdf.GlobalWorkerOptions.workerSrc = new URL("pdf.worker.min.mjs", import.meta.url).href
  const task = pdf.getDocument({
    data: bytes,
    useSystemFonts: false,
    disableFontFace: true,
    stopAtErrors: true,
    verbosity: 0,
  })
  const timeout = setTimeout(() => void task.destroy().catch(() => {}), 8000)
  try {
    const doc = await task.promise
    if (doc.numPages > 20) throw Error()
    let text = ""
    for (let i = 1; i <= doc.numPages; i++) {
      const page = await doc.getPage(i)
      const { items } = await page.getTextContent()
      let section = ""
      for (const item of items) {
        if ("str" in item) section += item.str + (item.hasEOL ? "\n" : " ")
      }
      // A blank or image-only page could hide a critical condition.
      if (!section.trim()) throw Error()
      text += section + "\n"
      if (text.length > 50000) throw Error()
    }
    return checkedText(text)
  } finally {
    clearTimeout(timeout)
    await task.destroy()
  }
}
