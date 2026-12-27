// Pure local comparison. Return only job terms and line numbers, never resume text.
export type Match = { requirement: string; line: number | null }
export const maxExcerpt = 12000

export function requirements(text: string): string[] {
  const terms = new Map<string, string>()
  for (const part of text.split(/[,;\n•|]+/)) {
    const term = part.trim().replace(/^[-*]\s+|\.$/g, "").trim()
    if (!term) continue
    if (term.length > 80 || !/[\p{L}\p{N}]/u.test(term)) return []
    terms.set(term.toLowerCase(), term)
    if (terms.size > 40) return []
  }
  return [...terms.values()]
}

// Prefer abstaining over attributing a plan, a denial or someone else's work.
const uncertain = /\b(no|not|never|without|lack\w*|haven't|didn't|don't|yet|want\w*|hope\w*|plan\w*|learn\w*|would|will|team|colleague\w*|they|we|our|seeking|aspiring)\b/i
const action = /\b(built|created|designed|developed|deployed|implemented|managed|maintained|used|tested|wrote|authored|ran|delivered|analyzed|analysed|optimized|automated|integrated|resolved|configured|debugged|prototyped|migrated|my work)\b/i

export function compare(terms: string[], excerpt: string): Match[] {
  if (!excerpt.trim() || excerpt.length > maxExcerpt) throw new RangeError()
  const evidence = excerpt.split(/\r?\n/).flatMap((line, index) =>
    line.split(/[.!?]+(?:\s+|$)/).filter((sentence) =>
      action.test(sentence) && !uncertain.test(sentence.replaceAll("’", "'")),
    ).map((sentence) => ({ sentence, line: index + 1 })),
  )
  return terms.map((requirement) => {
    const literal = requirement.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
    const pattern = new RegExp(`(?<![\\p{L}\\p{N}_+#.])${literal}(?![\\p{L}\\p{N}_+#])`, "iu")
    const hit = evidence.find(({ sentence }) => pattern.test(sentence))
    return { requirement, line: hit?.line ?? null }
  })
}
