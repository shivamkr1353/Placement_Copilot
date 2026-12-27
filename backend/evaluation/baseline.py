"""Run the A9 offline baseline without portal access, API keys or writes."""

import argparse
import json
import subprocess
from hashlib import sha256
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter

from app.brief import BriefRequest, build_brief
from evaluation.score import DATA, dataset, score

ROOT = DATA.parent
SUPPORTED = ["notice", "conflicts"]


def source_revision():
    # A working-tree fingerprint identifies code even before a commit is authorised.
    files = [
        *ROOT.glob("backend/app/*.py"),
        *ROOT.glob("backend/evaluation/*.py"),
        *ROOT.glob("extension/src/*"),
        *ROOT.glob("extension/public/*"),
        ROOT / "extension/build.mjs",
        ROOT / "extension/package-lock.json",
        ROOT / "backend/uv.lock",
        DATA / "extract.mjs",
        DATA / "manifest.json",
    ]
    digest = sha256()
    for path in sorted(files, key=lambda p: p.relative_to(ROOT).as_posix()):
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        digest.update(sha256(path.read_text(encoding="utf-8").encode()).digest())
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    return {"base_commit": head, "source_sha256": digest.hexdigest()}


def predict(cases):
    inputs = [c["input"]["passages"] for c in cases.values()]
    process = subprocess.run(
        ["node", "--experimental-strip-types", str(DATA / "extract.mjs")],
        input=json.dumps(inputs),
        capture_output=True,
        encoding="utf-8",
        timeout=30,
        check=True,
    )
    predictions = {}
    timings = []
    for (key, case), capture in zip(
        cases.items(), json.loads(process.stdout), strict=True
    ):
        elapsed = capture.pop("ms")
        start = perf_counter()
        brief = build_brief(BriefRequest(approved=True, **capture))
        timings.append(elapsed + 1000 * (perf_counter() - start))
        if case["group"] == "notice":
            claims = [c for c in brief.claims if c.field in case["input"]["fields"]]
            prediction = {
                "fields": {c.field: c.value for c in claims if c.value is not None}
            }
        else:
            claims = [c for c in brief.claims if c.field == case["input"]["field"]]
            prediction = {
                "disputed": [c.field for c in claims if c.status == "conflicting"]
            }
        prediction["evidence"] = sorted(
            {ref.split(":")[0] for c in claims for ref in c.citations}
        )
        prediction["unread"] = ["file"] if brief.unread else []
        predictions[key] = prediction
    return predictions, timings


def run(checkpoint="A9"):
    cases = {k: c for k, c in dataset("cases.jsonl").items() if c["group"] in SUPPORTED}
    predictions, times = predict(cases)
    report = score(predictions, SUPPORTED)
    report.update(source_revision())
    report.update(
        checkpoint=checkpoint,
        origin="synthetic",
        labels="pending independent review",
        method="Local rules, no model or prompt",
        external_calls=0,
        provider_cost_usd=0,
        compute_ms={
            "n": len(times),
            "median": round(median(times), 4),
            "p95": round(sorted(times)[ceil(0.95 * len(times)) - 1], 4),
        },
    )
    return report, {"supported": SUPPORTED, "predictions": predictions}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", type=Path, help="Create a new result directory")
    parser.add_argument("--checkpoint", choices=["A9", "T4"], default="A9")
    args = parser.parse_args()
    try:
        report, predictions = run(args.checkpoint)
        if args.save:
            args.save.mkdir(parents=True, exist_ok=False)
            for name, obj in (("report", report), ("predictions", predictions)):
                (args.save / f"{name}.json").write_text(
                    json.dumps(obj, indent=2) + "\n", encoding="utf-8"
                )
        print(json.dumps(report, indent=2))
    except (OSError, ValueError, subprocess.SubprocessError):
        parser.error("Check Git, Node 22.17+, fixture digests and a new output path.")


if __name__ == "__main__":
    main()
