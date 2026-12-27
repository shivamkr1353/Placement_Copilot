import { Component, useEffect, useState, type ReactNode } from "react"
import { createRoot } from "react-dom/client"
import { scan, ScanError, type Scan } from "./reader"
import { checkedText, extractFile, linkedText, stillHere } from "./document"
import { merge, names, safeText, type Preview, type Passages, type Field } from "./evidence"
import { submit, type Brief, type Edits } from "./api"
import { ResumeFit } from "./ResumeFit"
import { SavedReports } from "./SavedReports"
import { snapshot } from "./reports"
import { postingFingerprint } from "./rescan"
import { NotionPanel } from "./NotionPanel"

type Draft = { job: Scan; preview: Preview; posting?: string; rescan?: symbol }
const clean = (s: string, field: Field) =>
  s
    .split("\n")
    .map((line) => safeText(line, field))
    .filter(Boolean)
    .join("\n")
const originalText = (preview: Preview, field: Field) =>
  preview.groups
    .find((g) => g.field === field)
    ?.clauses.map((c) => c.text)
    .join("\n")

function Report({ value }: { value: Brief }) {
  return (
    <section id="brief" aria-live="polite">
      <p className="eyebrow">Reviewed notice</p>
      <h2>Placement brief</h2>
      {value.unread && <p className="warn">Partial brief · Linked document unread. Updates withheld until reviewed.</p>}
      {value.claims.map((c) => (
        <article key={c.field}>
          <h3>{names[c.field]}</h3>
          {value.verification[c.field]?.status === "unknown" ? (
            <>
              <p className="warn">Unknown · Check the source before updating.</p>
              {c.status === "corrected" && <p>Your edit · {c.value}</p>}
            </>
          ) : <p>{c.value ?? "Withheld until the sources agree."}</p>}
          <small>
            {c.status} · {c.citations.join(", ")}
          </small>
        </article>
      ))}
      {value.missing.length > 0 && (
        <p className="note">Not stated · {value.missing.map((f) => names[f]).join(", ")}</p>
      )}
    </section>
  )
}

function Panel() {
  const [draft, setDraft] = useState<Draft>()
  const [edits, setEdits] = useState<Edits>({})
  const [paste, setPaste] = useState("")
  const [busy, setBusy] = useState("")
  const [error, setError] = useState("")
  const [online, setOnline] = useState(navigator.onLine)
  const [report, setReport] = useState<Brief>()
  const [reviewedEdits, setReviewedEdits] = useState<Edits>({})
  const [changed, setChanged] = useState(false)
  const [retry, setRetry] = useState(false)
  useEffect(() => {
    const update = () => setOnline(navigator.onLine)
    window.addEventListener("online", update)
    window.addEventListener("offline", update)
    return () => {
      window.removeEventListener("online", update)
      window.removeEventListener("offline", update)
    }
  }, [])

  // Work returns a value only. A timed-out task must never replace newer edits.
  async function run<T>(
    label: string,
    work: () => Promise<T>,
    apply: (value: T) => void,
    failure: string,
  ) {
    if (busy) return
    setBusy(label)
    setError("")
    let timer = 0
    try {
      const timeout = new Promise<never>((_, reject) => {
        timer = window.setTimeout(() => reject(Error()), 16000)
      })
      apply(await Promise.race([work(), timeout]))
    } catch (e) {
      setError(
        e instanceof ScanError
          ? e.message
          : e instanceof RangeError
            ? "Check the company, role and edited values before retrying."
            : failure,
      )
    } finally {
      clearTimeout(timer)
      setBusy("")
    }
  }

  function start(rescan?: symbol) {
    if (busy) return false
    if (rescan && (changed || paste) &&
        !window.confirm("Replace the current unsaved preview and edits if the rescan succeeds?"))
      return false
    void run(
      "Reading job…",
      async () => {
        const job = await scan()
        if (!job || !(await stillHere(job))) throw Error()
        const preview = merge({ page: job.page, file: job.hasFile ? null : undefined })
        if (!["company", "role"].every((key) => preview.groups.some((g) => g.field === key)))
          throw Error()
        return { job, preview, posting: await postingFingerprint(job.url), rescan }
      },
      (value) => {
        clear()
        setDraft(value)
        if (rescan) window.scrollTo(0, 0)
      },
      "Open one RecruitSage job, expand the details, then click the extension icon and retry.",
    )
    return true
  }

  function replaceDocument(value: Draft) {
    if (!draft) return
    const kept = { ...edits }
    for (const field of Object.keys(kept) as Field[]) {
      if (originalText(draft.preview, field) !== originalText(value.preview, field))
        delete kept[field]
    }
    if (
      Object.keys(kept).length !== Object.keys(edits).length &&
      !window.confirm(
        "Replacing the source will clear corrections on fields that changed. Continue?",
      )
    )
      return
    setEdits(kept)
    setDraft(value)
    setChanged(true)
  }

  function include(kind: "file" | "paste", read: () => Promise<string>) {
    if (!draft) return
    void run(
      "Reading document…",
      async () => {
        const text = await read()
        const passages: Passages = { page: draft.job.page, [kind]: text }
        if (kind === "paste" && draft.job.hasFile) passages.file = null
        const preview = merge(passages)
        if (!preview.excerpts.some((e) => e.source === kind)) throw Error()
        return { ...draft, preview }
      },
      replaceDocument,
      "Document unread. Your preview is unchanged. Choose a text PDF or UTF-8 TXT up to 2 MB, or paste the relevant text.",
    )
  }

  function edit(field: Field, value: string) {
    setEdits({ ...edits, [field]: value })
    setChanged(true)
  }

  function confirm() {
    if (!draft || !online) return
    const corrections: Edits = {}
    for (const group of draft.preview.groups) {
      if (group.disputed) continue
      const value = edits[group.field]
      if (value === undefined || value === group.clauses.map((c) => c.text).join("\n")) continue
      if (!value.trim() || clean(value, group.field) !== value.trim()) {
        setError(
          "Remove private details and empty lines from your correction or restore the original.",
        )
        return
      }
      corrections[group.field] = value.trim()
    }
    setRetry(true)
    const deadline = Date.now() + 6000
    void run(
      "Preparing brief…",
      async () => {
        if (!(await stillHere(draft.job)) || Date.now() > deadline) throw Error()
        return submit(draft.preview, corrections)
      },
      (value) => {
        setReport(value)
        setReviewedEdits(corrections)
        setChanged(false)
        setRetry(false)
        requestAnimationFrame(() => document.getElementById("brief")?.scrollIntoView())
      },
      "Brief unavailable. Keep the original job open, check the local backend and retry. Your edits are here.",
    )
  }

  function clear() {
    setDraft(undefined)
    setReport(undefined)
    setReviewedEdits({})
    setChanged(false)
    setEdits({})
    setError("")
    setRetry(false)
    setPaste("")
  }

  const reviewed = report && draft && !changed && !busy ? snapshot(report, draft.preview) : undefined
  const reviewedForNotion = report && draft && !changed && !busy && !report.unread &&
    !draft.preview.unread && !draft.job.unsettled && draft.posting
  return (
    <>
      <header>
        <span className="mark" aria-hidden="true">
          ↗
        </span>
        Placement Copilot
      </header>
      <p className="eyebrow">{draft ? "Step 2 · Review" : "Step 1 · Capture"}</p>
      <h1>{draft ? "Check the notice" : "Research one job"}</h1>
      <p>
        {draft
          ? "Check the wording, sources and missing details before sending."
          : "Open a job on recruit.thapar.edu and expand its details. The scan stays in this panel."}
      </p>
      {!online && (
        <p role="status" className="warn">
          Offline · Keep this panel open. Reconnect to submit.
        </p>
      )}
      <fieldset disabled={!!busy}>
        {!draft ? (
          <button className="primary" onClick={() => start()}>
            Scan job
          </button>
        ) : (
          <>
            {draft.job.unsettled && (
              <p className="warn">
                The page was still loading. Expand it and scan again for missing details.
              </p>
            )}
            {draft.preview.unread && (
              <p className="warn">Linked document unread · You can continue with available text.</p>
            )}
            <section>
              <h2>Job description</h2>
              <small>
                {draft.preview.excerpts.some((x) => x.source === "file")
                  ? "File included · Check all numbers."
                  : draft.preview.excerpts.some((x) => x.source === "paste")
                    ? "Pasted text included."
                    : "Use the page alone or add a permitted document."}
              </small>
              <div className="buttons">
                {draft.job.hasFile && (
                  <button onClick={() => include("file", () => linkedText(draft.job))}>
                    Read View link
                  </button>
                )}
                <label className="upload">
                  Choose file
                  <input
                    type="file"
                    accept=".pdf,.txt"
                    onChange={(e) => {
                      const file = e.target.files?.[0]
                      e.target.value = ""
                      if (file) include("file", () => extractFile(file))
                    }}
                  />
                </label>
                {draft.preview.excerpts.some((e) => e.source !== "page") && (
                  <button
                    onClick={() =>
                      replaceDocument({
                        ...draft,
                        preview: merge({
                          page: draft.job.page,
                          file: draft.job.hasFile ? null : undefined,
                        }),
                      })
                    }
                  >
                    Use page only
                  </button>
                )}
              </div>
              <small>
                Text PDF up to 20 pages or TXT · 2 MB max. For scans, check digits and paste the
                text.
              </small>
              <details>
                <summary>Paste job text</summary>
                <textarea
                  aria-label="Job text"
                  rows={4}
                  value={paste}
                  onChange={(e) => setPaste(e.target.value)}
                />
                <button
                  disabled={!paste.trim()}
                  onClick={() => include("paste", async () => checkedText(paste))}
                >
                  Use pasted text
                </button>
              </details>
              <small>Adding a document replaces the previous attachment. The page stays.</small>
            </section>
            <section>
              <h2>Captured details</h2>
              {draft.preview.groups.map((group) => {
                const key = group.field
                const original = group.clauses.map((c) => c.text).join("\n")
                const edited = edits[key] !== undefined && edits[key] !== original
                return (
                  <article key={key}>
                    <h3>{names[key]}</h3>
                    {group.disputed && (
                      <p className="warn">
                        Conflicting values · Withheld from the brief until clarified.
                      </p>
                    )}
                    {group.clauses.map((c, i) => (
                      <div key={i}>
                        <p>{c.text}</p>
                        <small>
                          {c.references.map((r) => r.source + " · line " + r.line).join(" / ")}
                        </small>
                      </div>
                    ))}
                    {!group.disputed && (
                      <details open={edited || undefined}>
                        <summary>
                          {edited ? "Your correction" : "Edit " + names[key].toLowerCase()}
                        </summary>
                        <textarea
                          aria-label={names[key]}
                          rows={3}
                          maxLength={50000}
                          value={edits[key] ?? original}
                          onChange={(e) => edit(key, e.target.value)}
                        />
                        {edited && (
                          <button onClick={() => edit(key, original)}>Restore original</button>
                        )}
                      </details>
                    )}
                  </article>
                )
              })}
            </section>
            <footer>
              <small>
                Only the reviewed excerpts and corrections go to your local backend. No external
                searches or saves.
              </small>
              <button className="primary" disabled={!online} onClick={confirm}>
                {retry ? "Retry brief" : "Confirm & create brief"}
              </button>
              <div className="buttons">
                <button
                  onClick={() => {
                    if (window.confirm("Discard this preview, edits and brief?")) clear()
                  }}
                >
                  Discard & start over
                </button>
              </div>
            </footer>
          </>
        )}
      </fieldset>
      {busy && (
        <p className="note" role="status">
          {busy}
        </p>
      )}
      {error && (
        <p className="warn" role="alert">
          {error}
        </p>
      )}
      {report && changed && (
        <p className="warn">Previous brief · Confirm again to include changes.</p>
      )}
      {report && <Report value={report} />}
      {report && draft && !changed && !busy && (
        <ResumeFit brief={report} tabId={draft.job.tabId} />
      )}
      <SavedReports
        current={reviewed ? { ...reviewed, posting: draft?.posting, unsettled: draft?.job.unsettled } : reviewed}
        scanId={draft?.rescan}
        scanning={!!busy}
        onRescan={start}
      />
      {reviewedForNotion && reviewed && draft && (
        <NotionPanel job={draft.job} capture={draft.preview} corrections={reviewedEdits} posting={reviewedForNotion} />
      )}
      {reviewedForNotion && !reviewed && (
        <p className="warn">Notion preview needs a verified company and role. Check both in the brief and use the official notice to resolve differences before scanning again.</p>
      )}
      {reviewed && !reviewed.unread && draft && !draft.job.unsettled && !draft.posting && (
        <p className="warn">Notion needs a job with its own page address. Open the individual listing and scan again.</p>
      )}
    </>
  )
}

class Boundary extends Component<{ children: ReactNode }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    return this.state.failed ? (
      <p role="alert">
        Panel unavailable. <button onClick={() => location.reload()}>Reload panel</button>
      </p>
    ) : (
      this.props.children
    )
  }
}
createRoot(document.getElementById("root")!).render(
  <Boundary>
    <Panel />
  </Boundary>,
)
