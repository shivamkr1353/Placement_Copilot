import { useEffect, useRef, useState } from "react"
import { names, type Field } from "./evidence"
import { commonTopics, hasCollection, persist, unlock, type Collection, type Snapshot } from "./reports"
import { compareRevision } from "./rescan"

const label = (r: Snapshot) => r.facts.company!.value + " · " + r.facts.role!.value
const fields: Field[] = ["stipend", "compensation", "deadline", "required_skills",
  "location", "duration", "job_type", "eligibility", "hiring_process", "description",
  "posted_date", "company", "role"]

function Comparison({ left, right }: { left: Snapshot; right?: Snapshot }) {
  const topics = right ? commonTopics(left, right) : []
  const selected = right ? [left, right] : [left]
  return <div className="comparison">
    {selected.map((r, i) => <p key={i}><strong>{i ? "B" : "A"} · {label(r)}</strong>
      {r.unread && <small>Partial report · Linked document unread</small>}</p>)}
    {right && <article>
      <h3>Shared required skills</h3>
      {!topics.length && <p>No shared skills verified in both reports.</p>}
      {topics.map((t) => <p key={t.value}>{t.value}
        <small>A · {t.left.join(", ")} / B · {t.right.join(", ")}</small>
      </p>)}
    </article>}
    {fields.map((field) => <article key={field}>
      <h3>{field === "compensation" ? "Compensation and conditions" : names[field]}</h3>
      {selected.map((r, i) => {
        const fact = r.facts[field]
        return <p key={i}><strong>{i ? "B" : "A"} · </strong>
          {fact ? <>{fact.value}<small>{fact.refs.join(", ")}</small></>
            : r.withheld.includes(field) ? "Withheld · Check source" : "Not stated"}
        </p>
      })}
    </article>)}
  </div>
}

function Revision({ saved, next, approve }: {
  saved: Snapshot
  next: Snapshot
  approve: () => void
}) {
  const { mismatch, changed, missing, incomplete } = compareRevision(saved, next)
  if (mismatch) return <p className="warn">Freshness unknown · Different posting, employer or role. Reopen the original job.</p>
  return <div className="comparison">
    {incomplete && <p className="warn">Freshness unknown · The saved report is unchanged. Check missing or disputed details, expand the job and include all previous sources.</p>}
    {missing.map((field) => <p key={field}>{names[field]} · Unavailable or disputed. No removal assumed.</p>)}
    {!incomplete && !changed.length && <p className="note">No changes to reviewed facts.</p>}
    {changed.map((field) => {
      const before = saved.facts[field]
      const after = next.facts[field]!
      return <article key={field}>
        <h3>{names[field]}</h3>
        <p>Saved · {before?.value ?? "Not previously verified"}</p>
        {before && <small>{before.refs.join(", ")}</small>}
        <p>Rescan · {after.value}</p>
        <small>{after.refs.join(", ")}</small>
      </article>
    })}
    {!incomplete && (changed.length > 0 || saved.unread || saved.unsettled) && <>
      <small>Check the posting and placement cycle before replacing this local report.</small>
      <button onClick={approve}>Review replacement</button>
    </>}
  </div>
}

export function SavedReports({ current, scanId, scanning, onRescan }: {
  current?: Snapshot | null
  scanId?: symbol
  scanning: boolean
  onRescan: (id: symbol) => boolean
}) {
  const [collection, setCollection] = useState<Collection>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [a, setA] = useState(0)
  const [b, setB] = useState(1)
  const password = useRef<HTMLInputElement>(null)
  const confirm = useRef<HTMLInputElement>(null)
  const active = useRef<AbortController | null>(null)
  const [mode, setMode] = useState<"new" | "existing">()
  const [target, setTarget] = useState<{ index: number; id: symbol }>()

  function lock() {
    active.current?.abort()
    active.current = null
    setMode(undefined)
    setCollection(undefined)
    setTarget(undefined)
    setError("")
    setBusy(false)
    setA(0)
    setB(1)
  }

  useEffect(() => {
    const hide = () => { if (document.hidden) lock() }
    window.addEventListener("pagehide", lock)
    document.addEventListener("visibilitychange", hide)
    chrome.tabs.onActivated?.addListener(lock)
    const navigate = (_id: number, change: { status?: string }, tab: chrome.tabs.Tab) => {
      if (tab.active && change.status === "loading") lock()
    }
    chrome.tabs.onUpdated?.addListener(navigate)
    window.addEventListener("storage", lock)
    return () => {
      active.current?.abort()
      window.removeEventListener("pagehide", lock)
      document.removeEventListener("visibilitychange", hide)
      chrome.tabs.onActivated?.removeListener(lock)
      chrome.tabs.onUpdated?.removeListener(navigate)
      window.removeEventListener("storage", lock)
    }
  }, [])

  async function run(action: (signal: AbortSignal) => Promise<Collection>, failure: string, applied?: () => void) {
    if (active.current) return
    const controller = new AbortController()
    active.current = controller
    setBusy(true)
    setError("")
    const timer = window.setTimeout(() => controller.abort(), 8000)
    try {
      const result = await Promise.race([
        action(controller.signal),
        new Promise<never>((_, reject) => controller.signal.addEventListener("abort", () => reject(Error()))),
      ])
      if (active.current === controller) {
        setCollection(result)
        applied?.()
      }
    } catch {
      if (active.current === controller) setError(failure)
    } finally {
      clearTimeout(timer)
      if (active.current === controller) {
        active.current = null
        setBusy(false)
      }
    }
  }

  function open() {
    const secret = password.current?.value ?? ""
    if (secret.length < 12 || (mode === "new" && secret !== confirm.current?.value)) {
      setError("Use at least 12 characters and check the passphrase.")
      return
    }
    if (password.current) password.current.value = ""
    if (confirm.current) confirm.current.value = ""
    void run(() => unlock(secret, mode === "new"), "Could not open reports. Check the passphrase and retry. Existing data is unchanged.")
  }

  const reports = collection?.reports ?? []
  const duplicate = current && reports.some((r) => JSON.stringify(r) === JSON.stringify(current))
  const selected = (index: number, change: (index: number) => void, which: string) =>
    <label>Report {which}
      <select disabled={!!target} value={index} onChange={(e) => change(Number(e.target.value))}>
        {reports.map((r, i) => <option key={i} value={i}>{i + 1} · {label(r)}</option>)}
      </select>
    </label>
  return <section>
    <h2>Private reports</h2>
    {!mode ? <button onClick={() => {
      try { setMode(hasCollection() ? "existing" : "new"); setError("") }
      catch { setError("Local storage unavailable. Check browser settings and retry.") }
    }}>Open saved reports</button> : <>
      <button onClick={lock}>{busy ? "Cancel and lock" : "Lock reports"}</button>
      <fieldset disabled={busy}>
        {!collection ? <>
          <small>{mode === "new" ? "Choose a unique passphrase of at least 12 characters for this Chrome profile. It cannot be recovered. The collection is created on your first save." : "Unlock reports saved in this Chrome profile."}</small>
          <label>Passphrase<input type="password" ref={password} autoComplete="off" /></label>
          {mode === "new" && <label>Repeat passphrase<input type="password" ref={confirm} autoComplete="off" /></label>}
          <button onClick={open}>{mode === "new" ? "Set passphrase" : "Unlock reports"}</button>
        </> : <>
          {current === null && <p>Verify the company and role before saving.</p>}
          {current && !target && (!scanId || duplicate) && <>
            <p>{label(current)}</p>
            <small>Save cited job facts in this profile. Excludes resume lines, unsupported edits and disputed values.</small>
            <button disabled={!!duplicate} onClick={() => void run(
              (signal) => persist(collection, [...reports, current], signal),
              "Save failed. Check storage space or reopen reports before retrying. Your brief is still here.",
            )}>{duplicate ? "Report saved" : "Save this report"}</button>
          </>}
          {!reports.length && <p>No saved reports yet. Create a brief to save one.</p>}
          {!!reports.length && <>
            {selected(a, setA, "A")}
            {reports.length > 1 ? selected(b, setB, "B") : <small>Save another role to compare.</small>}
            {a === b && <p>Choose two different reports.</p>}
            {!target ? <>
            <small>{scanId && current && JSON.stringify(reports[a]) === JSON.stringify(current)
              ? "Saved report matches this reviewed rescan."
              : "Saved snapshot · Freshness unknown until checked against the open job."}</small>
            <button disabled={scanning} onClick={() => {
              const id = Symbol()
              if (onRescan(id)) setTarget({ index: a, id })
            }}>Rescan report A</button></> : <section>
              <h3>Rescan · {label(reports[target.index])}</h3>
              {scanId === target.id && current ?
                <Revision saved={reports[target.index]} next={current} approve={() => {
                  if (!window.confirm("Confirm this is the same posting and placement cycle. Replace the saved report with the reviewed version?")) return
                  void run(
                    (signal) => persist(collection, reports.map((r, i) => i === target.index ? current : r), signal),
                    "Replacement failed. Your saved version is unchanged. Check storage and retry.",
                    () => setTarget(undefined),
                  )
                }} /> :
                <p className="warn">Freshness unknown · Saved report retained. Review the new capture and confirm the brief, or retry the scan.</p>}
              <div className="buttons">
                <button disabled={scanning} onClick={() => {
                  const id = Symbol()
                  if (onRescan(id)) setTarget({ ...target, id })
                }}>Retry rescan</button>
                <button disabled={scanning} onClick={() => setTarget(undefined)}>Keep saved version</button>
              </div>
            </section>}
            <Comparison left={reports[a]} right={a === b ? undefined : reports[b]} />
          </>}
        </>}
      </fieldset>
    </>}
    {busy && <p role="status">Working locally…</p>}
    {error && <p role="alert" className="warn">{error}</p>}
  </section>
}
