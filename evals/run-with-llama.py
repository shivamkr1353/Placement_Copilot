"""Run the notice benchmark with a local llama.cpp model and compiled backend."""

import argparse
import json
import os
import socket
import subprocess
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener


ROOT = Path(__file__).resolve().parents[1]
HTTP = build_opener(ProxyHandler({}))


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def request(url, data=None, timeout=3):
    body = json.dumps(data).encode() if data is not None else None
    headers = {"Content-Type": "application/json"}
    with HTTP.open(Request(url, body, headers), timeout=timeout) as response:
        return json.load(response)


def wait_for(url, process, timeout):
    stop = time.monotonic() + timeout
    while time.monotonic() < stop and process.poll() is None:
        try:
            request(url)
            return
        except (OSError, URLError):
            time.sleep(0.3)
    raise RuntimeError(f"Local service failed to start at {url}")


def adapter(model_port):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def respond(self, payload, status=200):
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path != "/api/tags":
                return self.respond({}, 404)
            return self.respond({"models": [{"name": "qwen-gguf-local"}]})

        def do_POST(self):
            if self.path != "/api/generate":
                return self.respond({}, 404)
            try:
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                completion = request(
                    f"http://127.0.0.1:{model_port}/v1/chat/completions",
                    {
                        "messages": [{"role": "user", "content": payload["prompt"]}],
                        "response_format": {"type": "json_object"},
                        "max_tokens": 420,
                        "temperature": 0,
                        "chat_template_kwargs": {"enable_thinking": False},
                    },
                    timeout=28,
                )
                content = completion["choices"][0]["message"]["content"]
                return self.respond({"response": content, "done": True})
            except (KeyError, IndexError, ValueError, OSError):
                return self.respond({"error": "Local model generation failed"}, 502)

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--llama-server", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--backend", type=Path, default=ROOT / "backend/dist/main.js")
    parser.add_argument("--revision", required=True)
    parser.add_argument("--save", type=Path, required=True)
    args = parser.parse_args()
    for path in (args.llama_server, args.model, args.backend):
        if not path.is_file():
            parser.error(f"File not found: {path}")
    if args.save.exists():
        parser.error("Choose a new output report path.")

    model_port, api_port = free_port(), free_port()
    bridge = adapter(model_port)
    Thread(target=bridge.serve_forever, daemon=True).start()
    env = dict(
        os.environ, PORT=str(api_port), OLLAMA_BASE_URL=f"http://127.0.0.1:{bridge.server_port}",
        OLLAMA_MODEL="qwen-gguf-local", GEMINI_API_KEY="", POSTHOG_API_KEY="", LANGFUSE_SECRET_KEY="",
        LANGFUSE_PUBLIC_KEY="", CACHE_ENABLED="false", RAG_ENABLED="false", REDIS_URL="",
        UPSTASH_REDIS_URL="", UPSTASH_REDIS_REST_URL="", UPSTASH_VECTOR_REST_URL=""
    )
    with tempfile.TemporaryFile() as log:
        processes = []
        try:
            processes.append(subprocess.Popen([
                str(args.llama_server.resolve()), "--model", str(args.model.resolve()),
                "--port", str(model_port), "--host", "127.0.0.1", "--ctx-size", "2048",
                "--threads", "3", "--parallel", "1", "--n-gpu-layers", "0",
            ], cwd=args.llama_server.resolve().parent, stdout=log, stderr=subprocess.STDOUT))
            wait_for(f"http://127.0.0.1:{model_port}/health", processes[0], 30)
            processes.append(subprocess.Popen([
                "node", "-e", 'require(process.argv[1]).default.listen(process.env.PORT, "127.0.0.1")',
                str(args.backend.resolve())
            ], env=env, stdout=log, stderr=subprocess.STDOUT))
            origin = f"http://127.0.0.1:{api_port}"
            wait_for(f"{origin}/api/llm/status", processes[1], 15)
            subprocess.run([
                "node", str(ROOT / "evals/notice.mjs"), "--provider", "ollama",
                "--revision", args.revision, "--url", origin, "--save", str(args.save.resolve())
            ], check=True)
        finally:
            bridge.shutdown()
            bridge.server_close()
            for child in reversed(processes):
                if child.poll() is None:
                    child.terminate()
                    child.wait(timeout=10)


if __name__ == "__main__":
    main()
