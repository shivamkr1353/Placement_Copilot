import { useEffect, useRef, useState } from "react"
import type { Edits } from "./api"
import type { Preview } from "./evidence"
import type { Scan } from "./reader"
import { stillHere } from "./document"

type Kind = "application" | "company"
type Source = { id: string; name: string; database: string }
type Schema = Record<Kind, { properties: { id: string; name: string; type: string }[] }> & {
  types: Record<Kind, Record<string, string>>
}
type Change = { before: string; after: string }
type Plan = {
  preview: string
  workspace: string
  changes: {
    applications: string
    research: string
    applicationDatabase: string
    companyDatabase: string
    application: Record<string, Change>
    company: Record<string, Change>
    applicationMapping: Record<string, string>
    companyMapping: Record<string, string>
    blocks: (Change & { kind: string })[]
    withheld: string[]
    revision: string
  }
}
const kinds: Kind[] = ["application", "company"]
const labels = { application: "Applications", company: "Company research" }
class SafeError extends Error {}

async function post<T>(step: string, session: string, body: unknown = {}): Promise<T> {
  const response = await fetch("http://127.0.0.1:8000/api/v1/notion/" + step, {
    method: "POST",
    redirect: "error",
    cache: "no-store",
    credentials: "omit",
    headers: { "Content-Type": "application/json", "X-Copilot-Session": session },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(35000),
  })
  if (response.status === 404)
    throw new SafeError("Notion is disabled. Configure the local backend using docs/notion.md.")
  const data = await response.json()
  if (!response.ok) throw new SafeError(data.message || "Check the local connection and try again.")
  return data
}

function Changes({ plan }: { plan: Plan }) {
  const c = plan.changes
  return (
    <div className="comparison">
      <p className="warn">
        Anyone with access to these destinations may see this content. Check sharing, role and cycle
        before saving.
      </p>
      <strong>{plan.workspace}</strong>
      {kinds.map((k) => (
        <article key={k}>
          <h3>
            {labels[k]} · {k === "application" ? c.applications : c.research}
          </h3>
          <small>
            Database · {k === "application" ? c.applicationDatabase : c.companyDatabase}
          </small>
          {Object.entries(c[k]).map(([name, change]) => (
            <div key={name}>
              <strong>
                {(k === "application" ? c.applicationMapping : c.companyMapping)[name]}
              </strong>
              <small>Previous · {change.before || "Empty"}</small>
              <p>Proposed · {change.after}</p>
            </div>
          ))}
        </article>
      ))}
      {c.blocks.map((block, i) => (
        <article key={i}>
          {block.before && <small>Previous · {block.before}</small>}
          {block.kind === "heading_2" ? <h3>{block.after}</h3> : <p>• {block.after}</p>}
        </article>
      ))}
      {!!c.withheld.length && <p className="warn">Withheld · {c.withheld.join(", ")}</p>}
      <small>Revision · {c.revision}</small>
    </div>
  )
}

type Props = { job: Scan; capture: Preview; corrections: Edits; posting: string }
export function NotionPanel({ job, capture, corrections, posting }: Props) {
  const session = useRef("")
  const active = useRef<AbortController | null>(null)
  const form = useRef<HTMLFieldSetElement>(null)
  const [workspace, setWorkspace] = useState("")
  const [sources, setSources] = useState<Source[]>([])
  const [selected, setSelected] = useState({ application: "", company: "" })
  const [schema, setSchema] = useState<Schema>()
  const [plan, setPlan] = useState<Plan>()
  const [message, setMessage] = useState("")
  const [busy, setBusy] = useState("")
  const [error, setError] = useState("")
  const [checkStatus, setCheckStatus] = useState(false)

  function close() {
    active.current?.abort()
    active.current = null
    const id = session.current
    session.current = ""
    if (id) void post("disconnect", id).catch(() => {})
  }
  function reset() {
    close()
    setWorkspace("")
    setSources([])
    setSelected({ application: "", company: "" })
    setSchema(undefined)
    setPlan(undefined)
    setError("")
    setBusy("")
    setMessage("")
    setCheckStatus(false)
  }
  useEffect(() => {
    const navigate = (id: number, change: { status?: string; url?: string }) => {
      if (id === job.tabId && (change.status === "loading" || change.url)) reset()
    }
    chrome.tabs.onUpdated?.addListener(navigate)
    const switchTab = (info: { tabId: number }) => {
      if (info.tabId !== job.tabId) reset()
    }
    chrome.tabs.onActivated?.addListener(switchTab)
    window.addEventListener("pagehide", reset)
    return () => {
      close()
      chrome.tabs.onUpdated?.removeListener(navigate)
      chrome.tabs.onActivated?.removeListener(switchTab)
      window.removeEventListener("pagehide", reset)
    }
  }, [job])

  async function run(label: string, work: (signal: AbortSignal) => Promise<void>) {
    if (active.current) return
    const controller = new AbortController()
    active.current = controller
    setBusy(label)
    setError("")
    setMessage("")
    const timer = setTimeout(() => controller.abort(), label === "Connecting" ? 180000 : 40000)
    try {
      await Promise.race([
        work(controller.signal),
        new Promise<never>((_, reject) =>
          controller.signal.addEventListener("abort", () => reject(Error())),
        ),
      ])
    } catch (e) {
      if (active.current === controller)
        setError(
          e instanceof SafeError
            ? e.message
            : "Action interrupted. Your brief is still here. Check any pending save before retrying.",
        )
    } finally {
      clearTimeout(timer)
      if (active.current === controller) {
        active.current = null
        setBusy("")
      }
    }
  }

  async function connect(signal: AbortSignal) {
    if (session.current) void post("disconnect", session.current).catch(() => {})
    const start = await post<{ session: string; url: string }>("start", "")
    signal.throwIfAborted()
    const auth = new URL(start.url)
    if (auth.origin !== "https://api.notion.com" || auth.pathname !== "/v1/oauth/authorize")
      throw Error()
    session.current = start.session
    const redirect = await chrome.identity.launchWebAuthFlow({ url: start.url, interactive: true })
    signal.throwIfAborted()
    if (!redirect || redirect.split("?")[0] !== chrome.identity.getRedirectURL("notion"))
      throw Error()
    const params = new URL(redirect).searchParams
    if (!params.get("code") || params.get("state") !== auth.searchParams.get("state"))
      throw new SafeError("Access declined or expired. Connect again when ready.")
    const data = await post<{ workspace: string; sources: Source[] }>("exchange", session.current, {
      code: params.get("code"),
      state: params.get("state"),
    })
    signal.throwIfAborted()
    if (!Array.isArray(data.sources) || typeof data.workspace !== "string") throw Error()
    setSources(data.sources)
    setWorkspace(data.workspace)
  }

  async function preview(signal: AbortSignal) {
    const value = (name: string) =>
      form.current
        ?.querySelector<HTMLInputElement | HTMLSelectElement>('[name="' + name + '"]')
        ?.value.trim() || ""
    function destination(k: Kind) {
      const mapping = Object.fromEntries(
        Object.keys(schema!.types[k]).map((f) => [f, value(k + "-" + f)]),
      )
      if (
        Object.values(mapping).includes("") ||
        new Set(Object.values(mapping)).size !== Object.keys(mapping).length
      )
        throw new SafeError("Map every field to a different compatible property.")
      return { source: selected[k], mapping }
    }
    const alumni = value("links").split(/\s+/).filter(Boolean)
    const experience = value("experience")
      ? {
          url: value("experience"),
          campus: value("campus"),
          topic: value("topic"),
          date_reported: value("date"),
        }
      : null
    const body = {
      application: destination("application"),
      company: destination("company"),
      cycle: value("cycle"),
      posting,
      alumni,
      experience,
      brief: { approved: true, excerpts: capture.excerpts, corrections, unread: capture.unread },
    }
    if (!(await stillHere(job))) throw Error()
    signal.throwIfAborted()
    const next = await post<Plan>("preview", session.current, body)
    signal.throwIfAborted()
    const changes = next.changes
    if (
      !next.preview ||
      !Array.isArray(changes?.blocks) ||
      !changes.application ||
      !changes.company ||
      !Array.isArray(changes.withheld) ||
      !changes.applicationMapping ||
      !changes.companyMapping ||
      ![
        ...changes.blocks,
        ...Object.values(changes.company),
        ...Object.values(changes.application),
      ].every((change) => typeof change?.after === "string" && typeof change.before === "string")
    )
      throw Error()
    setPlan(next)
    setCheckStatus(false)
  }

  async function decide(approved: boolean, signal: AbortSignal) {
    if (approved && !(await stillHere(job)))
      throw new SafeError("Return to the reviewed job before saving.")
    signal.throwIfAborted()
    setPlan(undefined)
    setCheckStatus(approved)
    const result = await post<{ status: string }>("commit", session.current, {
      preview: plan!.preview,
      approved,
    })
    signal.throwIfAborted()
    if (result.status !== (approved ? "verified" : "declined")) throw Error()
    setCheckStatus(false)
    setMessage(approved ? "Saved and verified in Notion." : "Declined. Nothing was written.")
  }

  return (
    <section className="notion">
      <h2>Notion</h2>
      <small>Optional · Your private report stays available without connecting.</small>
      <fieldset disabled={!!busy || !navigator.onLine}>
        {!workspace ? (
          <button onClick={() => void run("Connecting", connect)}>Connect Notion</button>
        ) : (
          <>
            <p>Workspace · {workspace}</p>
            {sources.length < 2 && (
              <p>Share two data sources with the connection, then reconnect.</p>
            )}
            <fieldset ref={form} disabled={!!plan}>
              {kinds.map((k) => (
                <label key={k}>
                  {labels[k]} data source
                  <select
                    value={selected[k]}
                    onChange={(e) => {
                      setSelected({ ...selected, [k]: e.target.value })
                      setSchema(undefined)
                      setMessage("")
                    }}
                  >
                    <option value="">Choose a destination</option>
                    {sources.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} · {s.id}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
              <button
                disabled={
                  !selected.application ||
                  !selected.company ||
                  selected.application === selected.company
                }
                onClick={() =>
                  void run("Reading properties", async (signal) => {
                    const data = await post<Schema>("schema", session.current, selected)
                    signal.throwIfAborted()
                    if (!kinds.every((k) => Array.isArray(data[k]?.properties) && data.types?.[k]))
                      throw Error()
                    setSchema(data)
                  })
                }
              >
                Load properties
              </button>
              {schema && (
                <>
                  {kinds.map((k) => (
                    <details key={k} open>
                      <summary>{labels[k]} mapping</summary>
                      {Object.entries(schema.types[k]).map(([field, type]) => {
                        const options = schema[k].properties.filter(
                          (p) =>
                            p.type === type &&
                            !/^(notes|status|personal notes|student notes|application status)$/i.test(
                              p.name,
                            ),
                        )
                        const match = options.find(
                          (p) => p.name.toLowerCase() === field || type === "title",
                        )
                        return (
                          <label key={field}>
                            {field} · {type}
                            <select name={k + "-" + field} defaultValue={match?.id || ""}>
                              <option value="">
                                {options.length ? "Choose property" : "Missing compatible property"}
                              </option>
                              {options.map((p) => (
                                <option key={p.id} value={p.id}>
                                  {p.name}
                                </option>
                              ))}
                            </select>
                          </label>
                        )
                      })}
                    </details>
                  ))}
                  <label>
                    Hiring cycle
                    <input name="cycle" placeholder="2026-27" />
                  </label>
                  <details>
                    <summary>Optional public sources</summary>
                    <small>
                      Only include permitted public links. Never paste a resume, message or private
                      interview notes.
                    </small>
                    <label>
                      Approved LinkedIn profile URLs (up to three)
                      <input name="links" />
                    </label>
                    <label>
                      Public interview experience URL
                      <input name="experience" />
                    </label>
                    <label>
                      Campus
                      <input name="campus" />
                    </label>
                    <label>
                      Reported date
                      <input type="date" name="date" />
                    </label>
                    <label>
                      Exact required skill
                      <input name="topic" />
                    </label>
                  </details>
                  <small>
                    Review the destination and only map dedicated, Copilot-managed columns. No save
                    until you approve.
                  </small>
                  <button onClick={() => void run("Checking sources", preview)}>
                    Preview Notion changes
                  </button>
                </>
              )}
            </fieldset>
            {plan && (
              <>
                <Changes plan={plan} />
                <div className="buttons">
                  {Object.keys(plan.changes.application).length ||
                  Object.keys(plan.changes.company).length ||
                  plan.changes.blocks.length ? (
                    <button
                      className="primary"
                      onClick={() => void run("Saving", (s) => decide(true, s))}
                    >
                      Save to Notion
                    </button>
                  ) : (
                    <p>No managed changes.</p>
                  )}
                  <button onClick={() => void run("Closing preview", (s) => decide(false, s))}>
                    Decline
                  </button>
                </div>
              </>
            )}
            {checkStatus && (
              <button
                onClick={() =>
                  void run("Checking save", async (signal) => {
                    const result = await post<{ status: string; steps: string[] }>(
                      "status",
                      session.current,
                    )
                    signal.throwIfAborted()
                    setMessage(
                      "Save " +
                        result.status +
                        ". Verified steps · " +
                        (result.steps.join(", ") || "none") +
                        ". Review a fresh preview before another save.",
                    )
                  })
                }
              >
                Check save status
              </button>
            )}
          </>
        )}
      </fieldset>
      {workspace && (
        <button disabled={!!busy} onClick={reset}>
          Disconnect
        </button>
      )}
      {busy && <p role="status">{busy}…</p>}
      {error && (
        <p role="alert" className="warn">
          {error}
        </p>
      )}
      {message && (
        <p role="status" className="note">
          {message}
        </p>
      )}
    </section>
  )
}
