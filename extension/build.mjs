import { build } from "esbuild"
import { cp } from "node:fs/promises"

await cp("public", "dist", { recursive: true })
await cp("node_modules/pdfjs-dist/build/pdf.worker.min.mjs", "dist/pdf.worker.min.mjs")
await build({
  entryPoints: ["src/panel.tsx", "src/worker.ts"],
  outdir: "dist",
  bundle: true,
  target: "chrome120",
  format: "esm",
  splitting: true,
  define: { "process.env.NODE_ENV": '"production"' },
})
