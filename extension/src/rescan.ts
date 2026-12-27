import { names, type Field } from "./evidence"
import type { Snapshot } from "./reports"

// Never persist a portal URL, query string or fragment. A path is only a guard,
// not proof of identity: the student must also confirm the posting and cycle.
export async function postingFingerprint(url: string) {
  const path = new URL(url).pathname.replace(/\/+$/, "")
  if (!path) return undefined
  const bytes = new TextEncoder().encode(path)
  const digest = await crypto.subtle.digest("SHA-256", bytes)
  return Array.from(new Uint8Array(digest), (n) => n.toString(16).padStart(2, "0")).join("")
}

function normalized(text: string) {
  return text.normalize("NFC").toLowerCase().replace(/\s+/g, " ").trim()
    .replace(/\s*([,;:])\s*/g, "$1").replace(/\.$/, "")
}

export function compareRevision(saved: Snapshot, next: Snapshot) {
  const changed: Field[] = []
  const missing: Field[] = []
  const mismatch = !!(saved.posting && saved.posting !== next.posting) ||
    (["company", "role"] as const).some((field) =>
      normalized(saved.facts[field]!.value) !== normalized(next.facts[field]!.value))
  if (mismatch) return { mismatch, changed, missing, incomplete: true }

  const sources = (refs: string[]) => refs.map((ref) => ref.split(":")[0])
  for (const field of Object.keys(names) as Field[]) {
    const before = saved.facts[field]
    const after = next.facts[field]
    if (!after) {
      if (before || next.withheld.includes(field) || saved.withheld.includes(field))
        missing.push(field)
    } else if (before && sources(before.refs).some((s) => !sources(after.refs).includes(s))) {
      // A file may still supply other fields while no longer supporting this one.
      missing.push(field)
    } else if (!before || normalized(before.value) !== normalized(after.value)) {
      changed.push(field)
    }
  }
  const incomplete = next.unread || !!next.unsettled || missing.length > 0
  return { mismatch, changed, missing, incomplete }
}
