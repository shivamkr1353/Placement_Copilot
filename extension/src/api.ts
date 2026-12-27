import { names, type Field, type Preview } from "./evidence"

export type Edits = Partial<Record<Field, string>>
export type Brief = {
  claims: {
    field: Field
    value: string | null
    status: "reported" | "corrected" | "conflicting"
    citations: string[]
  }[]
  verification: Partial<Record<Field, {
    status: "reported" | "unknown" | "conflicting"
    value: string | null
    citations: string[]
  }>>
  missing: Field[]
  unread: boolean
}

export async function submit(preview: Preview, corrections: Edits): Promise<Brief> {
  const response = await fetch("http://127.0.0.1:8000/api/v1/briefs", {
    method: "POST",
    credentials: "omit",
    redirect: "error",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      approved: true,
      excerpts: preview.excerpts,
      unread: preview.unread,
      corrections,
    }),
    signal: AbortSignal.timeout(8000),
  })
  if (!response.ok) {
    if (response.status === 422) throw new RangeError()
    throw Error()
  }
  const data: Brief = await response.json()
  if (
    !Array.isArray(data.claims) ||
    !data.claims.length ||
    !Array.isArray(data.missing) ||
    !data.missing.every((k) => Object.hasOwn(names, k)) ||
    data.unread !== preview.unread ||
    !data.claims.every(
      (c) =>
        Object.hasOwn(names, c.field) &&
        ["reported", "corrected", "conflicting"].includes(c.status) &&
        (typeof c.value === "string" || c.value === null) &&
        Array.isArray(c.citations) &&
        c.citations.every((id) => typeof id === "string"),
    ) ||
    !data.claims.every((c) => {
      const check = data.verification?.[c.field]
      const refs = preview.excerpts
        .filter((row) => row.field === c.field)
        .map((row) => `${row.source}:${row.line}`)
      if (
        !check || !Array.isArray(check.citations) || !refs.length ||
        check.citations.length !== refs.length || c.citations.length !== refs.length ||
        !refs.every((id, i) => id === c.citations[i] && id === check.citations[i])
      ) return false
      if (check.status === "reported")
        return c.status !== "conflicting" && !!c.value && check.value === c.value
      return check.value === null && (
        check.status === "unknown" ||
        (check.status === "conflicting" && c.status === "conflicting" && c.value === null)
      )
    })
  )
    throw Error()
  return data
}
