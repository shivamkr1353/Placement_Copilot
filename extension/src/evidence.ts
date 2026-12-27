export const names = {
  company: "Company",
  role: "Role",
  deadline: "Apply by",
  posted_date: "Posted",
  location: "Location",
  duration: "Duration",
  job_type: "Job type",
  eligibility: "Eligibility",
  compensation: "Compensation",
  stipend: "Stipend",
  description: "Role details",
  required_skills: "Required skills",
  hiring_process: "Hiring process",
}
export type Field = keyof typeof names
export type Source = "page" | "file" | "paste"
export type Passages = Partial<Record<Source, string | null>>
export type Excerpt = { field: Field; source: Source; line: number; text: string }
export type Clause = { text: string; references: Excerpt[] }
export type Group = { field: Field; clauses: Clause[]; disputed: boolean }

const labels: [Field, RegExp][] = [
  ["company", /^(?:company|employer)\b(?!\s+(?:website|headquarters)\b)/i],
  ["role", /^(?:role|position|job title)\b(?! overview)/i],
  [
    "deadline",
    /^(?:apply by|apply before|deadline|last date(?: to apply)?|applications? close|register by|registration ends|closes)\b/i,
  ],
  ["posted_date", /^posted(?: on)?\b/i],
  ["duration", /^(?:duration|term|internship (?:term|for))\b/i],
  ["location", /^(?:location|work site|work location|posting city|based in|base)\b/i],
  ["job_type", /^(?:job type|employment type)\b/i],
  [
    "description",
    /^(?:about the role|role overview|responsibilities|job description|description)\b/i,
  ],
  ["required_skills", /^(?:key skills required|required skills|skills|must know)\b/i],
  ["hiring_process", /^(?:selection process|hiring process|interview stages)\b/i],
  ["eligibility", /^eligibility\b/i],
  ["compensation", /^(?:compensation|salary)\b/i],
  ["stipend", /^(?:monthly )?stipend\b/i],
]

export function safeText(raw: string, field?: Field) {
  const line = raw
    .normalize("NFC")
    .replace(/[\p{Cf}\p{Cc}]/gu, " ")
    .replace(/\s+/g, " ")
    .trim()
  if (
    /\b(?:candidate|account|student|applicant|user)[ _-]*(?:name|id|number)\b|(?:roll|registration)[ _-]*(?:no|number)|application (?:status|date|id)|my status|(?:phone|mobile|contact|email|name|token|cookie|session|authorization|api[_-]?key|password|signature)\s*[:=]|\bbearer\s/i.test(
      line,
    )
  )
    return ""
  if (
    /^(?:applied\b|view journey|selected$|offer$|rejected$|shortlisted$|not shortlisted$|not selected$|view$)/i.test(
      line,
    )
  )
    return ""
  const pay =
    field === "stipend" ||
    field === "compensation" ||
    /^(?:stipend|salary|compensation)\s*:/i.test(line)
  if (
    pay &&
    /^(?:(?:stipend|salary|compensation)\s*:\s*)?(?:₹|INR|Rs\.?)?\s*\d{5}\s*-\s*\d{5}\s*(?:(?:per |\/)(?:month|mo|year))?$/i.test(
      line,
    )
  )
    return line
  return line
    .replace(/\s*[|•]\s*(?:applied\b.*|offer|selected|rejected|shortlisted|view journey)$/i, "")
    .replace(
      /(?:https?:\/\/|www\.)\S+|[\w.+-]+@[\w.-]+|(?:\+?91[ -]?)?[6-9](?:[ -]?\d){9}\b/gi,
      "[redacted]",
    )
    .trim()
}

// RecruitSage can render one card per degree, with CTC and stipend on separate lines.
// Keep the original line numbers, even when two cards share the same amount.
function readPayCards(lines: string[], start: number) {
  const amounts = new Map<string, { field: Field; degrees: string[]; lines: number[] }>()
  let i = start
  while (i + 3 < lines.length) {
    const [degree, annual, unit, monthly] = lines.slice(i, i + 4).map((s) => safeText(s))
    if (
      !degree ||
      !/\bLPA\b/i.test(annual) ||
      !/^CTC$/i.test(unit) ||
      !/\bstipend\b/i.test(monthly)
    )
      break
    function record(field: Field, text: string, line: number) {
      const entry = amounts.get(text) ?? { field, degrees: [], lines: [] }
      entry.degrees.push(degree)
      entry.lines.push(line)
      amounts.set(text, entry)
    }
    record("compensation", annual + " " + unit, i + 2)
    record("stipend", monthly, i + 4)
    i += 4
  }
  return { amounts, end: i }
}

function extract(source: Source, input: string) {
  const rows: Excerpt[] = []
  let section: Field = "description",
    pending = ""
  const lines = input.split(/\r?\n/)
  if (input.length > 50000 || lines.length > 2000) throw Error()
  function add(field: Field, text: string, line: number) {
    const value = text.replace(/^[:•\s]+/, "").trim()
    if (
      value &&
      !/^(?:unknown|tbd|n\/a|to be notified|not specified|[-—]|view|\[redacted\])$/i.test(value)
    ) {
      rows.push({ source, field, text: value, line })
    }
  }
  for (let i = 0; i < lines.length; i++) {
    const text = safeText(lines[i], section)
    if (!text || /^(dates & details|view|spr on duty|feedback)$/i.test(text)) continue
    const line = i + 1
    if (source === "page" && /^compensation$/i.test(text)) {
      const cards = readPayCards(lines, i + 1)
      if (cards.amounts.size) {
        for (const [amount, entry] of cards.amounts) {
          const value = [...new Set(entry.degrees)].join(" / ") + " — " + amount
          for (const ref of entry.lines) add(entry.field, value, ref)
        }
        i = cards.end - 1
        section = "description"
        continue
      }
    }
    if (i === 0 && !/^(?:company|employer|role|position)\b/i.test(text)) {
      const parts = text.split(/\s+(?:[|—•])\s+/)
      if (
        parts.length === 2 &&
        /\b(intern|analyst|developer|designer|engineer|trainee|associate|consultant|manager|fellow)\b/i.test(
          parts[1],
        )
      ) {
        add("company", parts[0], line)
        add("role", parts[1], line)
        continue
      }
    }
    const match = labels.find(([, pattern]) => pattern.test(text))
    if (match) {
      const [field, pattern] = match
      section = field
      pending = ""
      const value = text.replace(pattern, "").replace(/^\s*[:–-]?\s*/, "")
      if (value) {
        add(field, /^(monthly stipend|apply before)\b/i.test(text) ? text : value, line)
        if (!multi.has(field)) section = "description"
      }
    } else if (/^(minimum cgpa|active backlogs|branches|batches)$/i.test(text)) {
      section = "eligibility"
      pending = text + ": "
    } else if (
      /^(?:minimum cgpa|cgpa|at least \d|active backlogs|branches|batches|no (?:active )?backlogs)\b/i.test(
        text,
      )
    ) {
      add("eligibility", text, line)
    } else if (/\b(?:stipend|per month|p\.m\.)\b/i.test(text)) {
      add("stipend", text, line)
    } else if (/\b(?:ctc|lpa|per annum)\b/i.test(text)) {
      add("compensation", text, line)
    } else if (
      /^\d+[- ](?:months?|weeks?|days?)\b/i.test(text) &&
      !/\b(?:bootcamp|orientation|training|program|programme|rotation|onboarding)\b/i.test(text)
    ) {
      add("duration", text, line)
    } else if (/^internship details\s*:?$/i.test(text)) {
      section = "description"
    } else if (/^(internship|full.time|part.time)\b/i.test(text)) {
      add("job_type", text, line)
    } else {
      add(section, pending + text, line)
      pending = ""
      if (!multi.has(section)) section = "description"
    }
  }
  return rows
}

const multi = new Set<Field>(["description", "eligibility", "required_skills", "hiring_process"])
function comparisonKey(field: Field, text: string) {
  const value = text.trim().toLowerCase().replace(/\.+$/, "")
  if (field !== "deadline") return value
  const date = /^(?:(?:mon|tue|wed|thu|fri|sat|sun),\s*)?(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\s*[,·]\s*(\d{1,2})(?::([0-5]\d))?\s*(am|pm)$/.exec(value)
  if (!date) return value
  const [, day, month, hour, minute = "00", period] = date
  return `${Number(day)} ${month} ${Number(hour)}:${minute} ${period}`
}

export function merge(passages: Passages) {
  const excerpts: Excerpt[] = []
  const groups: Group[] = []
  for (const source of ["page", "file", "paste"] as const) {
    const text = passages[source]
    if (!text) continue
    for (const row of extract(source, text)) {
      if (excerpts.length >= 300) throw Error()
      excerpts.push(row)
      let group = groups.find((g) => g.field === row.field)
      if (!group) {
        group = { field: row.field, clauses: [], disputed: false }
        groups.push(group)
      }
      const key = (v: string) => comparisonKey(row.field, v)
      const same = group.clauses.find((c) => key(c.text) === key(row.text))
      if (same) same.references.push(row)
      else group.clauses.push({ text: row.text, references: [row] })
      if (group.clauses.length > 1) {
        if (!multi.has(row.field)) group.disputed = true
        if (
          row.field === "eligibility" &&
          group.clauses.filter((c) => /\bcgpa\b/i.test(c.text)).length > 1
        )
          group.disputed = true
      }
    }
  }
  const role = groups.find((group) => group.field === "role")
  if (role?.disputed) {
    const [heading, ...tracks] = role.clauses
    const names = heading.text.toLowerCase().split(/\s+and\s+/)
    const entries = tracks.map((track) => /^([12]):\s*(.+) intern$/i.exec(track.text))
    const numbers = new Set(entries.map((entry) => entry?.[1]))
    const matches = entries.map((entry) => entry?.[2].toLowerCase())
    if (names.length === 2 && matches.length === 2 && new Set(names).size === 2 &&
        numbers.has("1") && numbers.has("2") &&
        names.every((name) => matches.includes(name)) &&
        heading.references.every((ref) => ref.source === "page") &&
        tracks.every((track) => track.references.every((ref) => ref.source === "file"))) {
      role.clauses = [{ text: heading.text, references: role.clauses.flatMap((clause) => clause.references) }]
      role.disputed = false
    }
  }
  return { excerpts, groups, unread: passages.file === null }
}
export type Preview = ReturnType<typeof merge>
