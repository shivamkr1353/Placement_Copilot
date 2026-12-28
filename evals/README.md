# Placement Copilot evaluations

The notice-extraction benchmark uses [one set of 56 labeled cases](notice-cases.jsonl) and [one scoring script](notice.mjs). Each row includes a fictional notice and the expected fields. Only notice text reaches the model. The scorer reads the expected fields after receiving the API response.

The original [85 labeled synthetic cases](cases.jsonl), [labels](labels.jsonl), and [50 development examples](development.jsonl) are preserved with their original [manifest](manifest.json). The current 56-case set uses 15 of the original held-out notices plus 41 newly labeled notices. The development set stays separate. The benchmark includes missing fields, stale or revised details, messy formatting, and compensation mixed with other amounts. Independent label review is pending.

## Local API checks

The runner exercises 50 cases against a compiled TypeScript backend over HTTP on loopback. It covers campus aliases, PDF intake, report assembly and caching, streaming chat, diagram repair, health and input validation. Report synthesis, web research, and chat output come from fixed stubs in this suite. The checks execute the actual API and orchestration code, and measure API behavior rather than AI answer quality.

```sh
npm ci --prefix backend
npm run build --prefix backend
node evals/local.mjs --revision "$(git rev-parse --short HEAD)"
```

Pass `--save path/to/local-run.json` to keep results, or `--backend path/to/backend/dist/main.js` to score a different compiled checkout. The runner exits nonzero when a contract fails. Use a new file path for each run.

## Model-backed notice extraction

The notice runner sends all 56 cases to `/api/extract-drive-context`. A case passes only when every labeled field matches. The scorer normalizes whitespace, capitalization, and dash variants, ignores the order of skills in a list, and checks that fields labeled unknown stay unknown. It also reports a separate count of correctly matched fields. The result records the commit, dataset SHA-256, provider, per-case outcomes, and any request errors. This benchmark covers notice extraction.

```sh
node evals/notice.mjs --provider ollama --revision "$(git rev-parse --short HEAD)" --save dist/notice-run.json
```

Start the backend first with a local model configured, or use `--provider gemini` with a server-side Gemini key or the `GEMINI_API_KEY` environment variable. Use the same model and settings for both revisions. The local Qwen runs used a llama.cpp server with an Ollama-compatible loopback adapter, JSON response mode, temperature 0, a 2,048-token context, and a 420-token generation cap. The model file SHA-256 was `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031`. The model weights are kept outside the repository. The scorer waits and retries after a rate-limit response.

To reproduce the llama.cpp setup after compiling either backend revision, the [local launcher](run-with-llama.py) starts the model and backend on loopback, runs the scorer, and stops its processes afterward.

```sh
python evals/run-with-llama.py --llama-server "<llama-server executable>" --model "<matching GGUF file>" --backend "<compiled backend/dist/main.js>" --revision "<backend commit>" --save dist/notice-run.json
```

## Saved evidence

| Version | Cases passed | Fields matched | Saved result |
| --- | --- | --- | --- |
| v1 `ae8acd1` | 26/56 | 159/202 | [JSON report](runs/notice56-v1.json) |
| v2 `1bdcf05` | 26/56 | 159/202 | [JSON report](runs/notice56-v2.json) |
| Revised prompt `ollama-unknown-prompt-955100f3f77f` | 38/56 | 180/202 | [JSON report](runs/notice56-unknown-prompt.json) |

- [Local checks, failure details, and remaining gaps](../docs/eval-report.md)
- [Historical Python reports](history/README.md)
