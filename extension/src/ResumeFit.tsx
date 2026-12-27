import { useEffect, useRef, useState } from "react"
import type { Brief } from "./api"
import { compare, maxExcerpt, requirements, type Match } from "./fit"

export function ResumeFit({ brief, tabId }: { brief: Brief; tabId: number }) {
  const source = brief.verification.required_skills
  const verified = brief.claims.some((claim) => claim.field === "required_skills" &&
    claim.value === source?.value && claim.citations.length > 0)
  const terms = verified && source?.status === "reported" && source.value
    ? requirements(source.value) : []
  const input = useRef<HTMLTextAreaElement>(null)
  const [open, setOpen] = useState(false)
  const [matches, setMatches] = useState<Match[]>([])
  const [error, setError] = useState("")

  function clear() {
    if (input.current) input.current.value = ""
    setMatches([])
    setError("")
    setOpen(false)
  }

  useEffect(() => {
    if (!open) return
    const hide = () => { if (document.hidden) clear() }
    const navigate = (id: number, info: { url?: string; status?: string }) => {
      if (id === tabId && (info.url || info.status === "loading")) clear()
    }
    window.addEventListener("pagehide", clear)
    document.addEventListener("visibilitychange", hide)
    chrome.tabs.onActivated?.addListener(clear)
    chrome.tabs.onUpdated?.addListener(navigate)
    return () => {
      window.removeEventListener("pagehide", clear)
      document.removeEventListener("visibilitychange", hide)
      chrome.tabs.onActivated?.removeListener(clear)
      chrome.tabs.onUpdated?.removeListener(navigate)
    }
  }, [open, tabId])

  function check() {
    if (!input.current) return
    try {
      setMatches(compare(terms, input.current.value))
      input.current.value = ""
      setError("")
    } catch {
      setError(`Paste 1–${maxExcerpt.toLocaleString("en-US")} characters of project or experience text and try again.`)
    }
  }

  return (
    <section>
      <h2>Private resume fit</h2>
      {!terms.length ? (
        <p>No verified skills list. Check the job source and create a new brief.</p>
      ) : !open ? (
        <button onClick={() => setOpen(true)}>Compare resume lines</button>
      ) : (
        <>
          <small>
            Only in this panel. Paste selected work examples without personal details.
            Text clears after comparison or when you switch tabs.
          </small>
          <label>
            Resume lines
            <textarea ref={input} rows={4} autoComplete="off" spellCheck={false}
              onChange={() => { setMatches([]); setError("") }} />
          </label>
          <div className="buttons">
            <button onClick={check}>Check evidence</button>
            <button onClick={clear}>Clear private fit</button>
          </div>
          {error && <p role="alert" className="warn">{error}</p>}
          {matches.length > 0 && (
            <div aria-live="polite">
              <small>Required skills · {source?.citations.join(", ")}</small>
              {matches.map(({ requirement, line }) => (
                <article key={requirement}>
                  <strong>{requirement}</strong>
                  <p>{line ? `Possible evidence · Resume line ${line}` : "No clear evidence in these lines"}</p>
                </article>
              ))}
              <small>Check the suggested lines yourself. This comparison cannot assess your ability.</small>
            </div>
          )}
        </>
      )}
    </section>
  )
}
