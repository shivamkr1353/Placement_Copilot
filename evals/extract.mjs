// Receive only the frozen inputs. Never load the answer file in this process.
import { merge } from "../extension/src/evidence.ts"
import { readFileSync } from "node:fs"

const inputs = JSON.parse(readFileSync(0, "utf8"))
const results = inputs.map((passages) => {
  const start = performance.now()
  const { excerpts, unread } = merge(passages)
  return { excerpts, unread, ms: performance.now() - start }
})
process.stdout.write(JSON.stringify(results))
