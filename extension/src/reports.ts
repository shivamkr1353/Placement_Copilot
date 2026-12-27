import type { Brief } from "./api"
import type { Field, Preview } from "./evidence"
import { requirements } from "./fit"

type Fact = { value: string; refs: string[] }
export type Snapshot = {
  posting?: string
  unsettled?: boolean
  facts: Partial<Record<Field, Fact>>
  skills: Fact[]
  withheld: Field[]
  unread: boolean
}

// Store only cited facts from this reviewed capture. Never copy panel state.
export function snapshot(brief: Brief, preview: Preview): Snapshot | null {
  const result: Snapshot = { facts: {}, skills: [], withheld: [], unread: brief.unread }
  for (const claim of brief.claims) {
    const { field, value, citations } = claim
    const group = preview.groups.find((g) => g.field === field)
    const check = brief.verification[field]
    if (!value || !group || group.disputed || check?.status !== "reported" ||
        check.value !== value || !citations.length ||
        group.clauses.map((c) => c.text).join("\n") !== value) {
      result.withheld.push(field)
      continue
    }
    result.facts[field] = { value, refs: citations }
    if (field === "required_skills") {
      for (const clause of group.clauses) {
        const refs = clause.references.map((r) => `${r.source}:${r.line}`)
        for (const term of requirements(clause.text)) {
          const known = result.skills.find((s) => s.value.toLowerCase() === term.toLowerCase())
          if (known) known.refs.push(...refs)
          else result.skills.push({ value: term, refs: [...refs] })
        }
      }
    }
  }
  return result.facts.company && result.facts.role ? result : null
}

export function commonTopics(a: Snapshot, b: Snapshot) {
  const right = new Map(b.skills.map((item) => [item.value.toLowerCase(), item.refs]))
  return a.skills.flatMap(({ value, refs }) => {
    const other = right.get(value.toLowerCase())
    return other ? [{ value, left: refs, right: other }] : []
  })
}

const slot = "placement.reports.v1"
const encoder = new TextEncoder()
const decode = (s: string) => Uint8Array.from(atob(s), (char) => char.charCodeAt(0))
function encode(bytes: Uint8Array) {
  let result = ""
  for (let i = 0; i < bytes.length; i += 8192)
    result += String.fromCharCode(...bytes.subarray(i, i + 8192))
  return btoa(result)
}

export type Collection = {
  key: CryptoKey
  salt: string
  stored: string | null
  reports: Snapshot[]
}

export function hasCollection() {
  return localStorage.getItem(slot) !== null
}

export async function unlock(password: string, create: boolean): Promise<Collection> {
  const stored = localStorage.getItem(slot)
  if ((stored === null) !== create || password.length < 12) throw Error()
  const salt = stored === null ? encode(crypto.getRandomValues(new Uint8Array(16))) : stored.split(".")[0]
  const material = await crypto.subtle.importKey("raw", encoder.encode(password), "PBKDF2", false, ["deriveKey"])
  const key = await crypto.subtle.deriveKey(
    { name: "PBKDF2", hash: "SHA-256", salt: decode(salt), iterations: 600000 },
    material, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"],
  )
  if (stored === null) return { key, salt, stored, reports: [] }
  const [, nonce, data] = stored.split(".")
  const plain = await crypto.subtle.decrypt({ name: "AES-GCM", iv: decode(nonce) }, key, decode(data))
  const reports = JSON.parse(new TextDecoder().decode(plain))
  if (!Array.isArray(reports)) throw Error()
  return { key, salt, stored, reports }
}

export async function persist(collection: Collection, reports: Snapshot[], signal: AbortSignal) {
  const iv = crypto.getRandomValues(new Uint8Array(12))
  const bytes = encoder.encode(JSON.stringify(reports))
  const encrypted = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, collection.key, bytes)
  const stored = [collection.salt, encode(iv), encode(new Uint8Array(encrypted))].join(".")
  // Recheck under a cross-window lock. An older panel cannot overwrite a newer save.
  await navigator.locks.request(slot, { signal }, () => {
    signal.throwIfAborted()
    if (localStorage.getItem(slot) !== collection.stored) throw Error()
    localStorage.setItem(slot, stored)
  })
  return { ...collection, stored, reports }
}
