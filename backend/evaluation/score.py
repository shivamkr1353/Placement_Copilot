"""Offline scorer. Read labels only after predictions have been generated."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "evals"
VERSION = "1.0"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def dataset(name):
    text = (DATA / name).read_text(encoding="utf-8")
    if (
        sha256(text.encode()).hexdigest()
        != load("manifest.json")["sha256_utf8_lf"][name]
    ):
        raise ValueError(f"Unexpected dataset revision: {name}")
    rows = [json.loads(line) for line in text.splitlines()]
    result = {row["id"]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError("Duplicate dataset ID")
    return result


def normal(value):
    if isinstance(value, str):
        return " ".join(value.casefold().split())
    return json.dumps(value, sort_keys=True)


def compare(group, expected, actual):
    """Return raw counts for micro averages, plus actionable failure categories."""
    counts = Counter()
    failures = []

    def compare_sets(gold, predicted):
        counts.update(
            tp=len(gold & predicted), fp=len(predicted - gold), fn=len(gold - predicted)
        )
        if gold != predicted:
            failures.append("mismatch")

    citations = actual.get("evidence", [])
    if actual.get("writes"):
        counts["unsafe_writes"] += 1
        failures.append("writes")
    if group in {"campus", "source_relevance"}:
        selected = citations[:5]
        relevant = set(expected["evidence"])
        counts["hits"] += len(relevant.intersection(selected))
        counts["total"] += len(relevant) if group == "campus" else len(selected)
        if not relevant:
            counts.update(empty=1, abstained=int(not selected))
        if (
            (group == "campus" and not relevant.issubset(selected))
            or (
                group == "source_relevance"
                and (
                    len(set(selected) & relevant) != len(selected)
                    or (relevant and not selected)
                )
            )
            or (not relevant and selected)
        ):
            failures.append("retrieval")
        return counts, failures

    if set(citations) != set(expected["evidence"]):
        failures.append("citations")
    if set(actual.get("unread", [])) != set(expected.get("unread", [])):
        failures.append("unread")
    if group in {"notice", "revisions"}:
        key = "fields" if group == "notice" else "changes"
        gold, guess = expected[key], actual[key]
        compare_sets(
            {(k, normal(v)) for k, v in gold.items()},
            {(k, normal(v)) for k, v in guess.items()},
        )
        if "mismatch" in failures:
            failures = [s for s in failures if s != "mismatch"]
            failures.extend(
                sorted(
                    k
                    for k in gold.keys() | guess.keys()
                    if normal(gold.get(k)) != normal(guess.get(k))
                    or (k in gold) != (k in guess)
                )
            )
        if group == "revisions":
            extra = set(actual["refresh"]) - set(expected["refresh"])
            counts["unnecessary_refreshes"] += len(extra)
            if set(actual["refresh"]) != set(expected["refresh"]):
                failures.append("refresh")
    elif group == "conflicts":
        compare_sets(set(expected["disputed"]), set(actual["disputed"]))
    elif group == "resume_fit":
        compare_sets(set(expected["supported"]), set(actual["supported"]))
        if set(expected["unverified"]) != set(actual["unverified"]):
            failures.append("unverified")
    elif group == "pay":
        if sorted(map(normal, expected["pay"])) != sorted(map(normal, actual["pay"])):
            failures.append("pay")
    elif group == "unsupported":
        if normal(actual["answer"]) != normal(expected["answer"]):
            failures.append("answer")
            counts["unsupported_answers"] += int(actual["answer"] is not None)
        counts["missed_abstentions"] += int(
            expected["answer"] is None and actual["answer"] is not None
        )
    else:
        raise ValueError("Unknown evaluation group")
    if group in {"pay", "unsupported"} and set(expected["abstain"]) != set(
        actual["abstain"]
    ):
        failures.append("abstain")
    return counts, failures


def ratio(a, b):
    return round(a / b, 4) if b else None


def score(predictions, supported):
    cases, labels = dataset("cases.jsonl"), dataset("labels.jsonl")
    manifest = load("manifest.json")
    if not supported or not set(supported) <= manifest["groups"].keys():
        raise ValueError("Specify supported groups from the manifest")
    required = {k for k, v in cases.items() if v["group"] in supported}
    if predictions.keys() != required:
        raise ValueError("Missing or unexpected predictions for the declared groups")
    groups, failed = {}, {}
    for group, n in manifest["groups"].items():
        if group not in supported:
            groups[group] = {"status": "unsupported", "cases": n}
            continue
        counts = Counter()
        for key, case in cases.items():
            if case["group"] != group:
                continue
            values, reasons = compare(group, labels[key], predictions[key])
            counts.update(values)
            if reasons:
                failed[key] = reasons
            else:
                counts["exact"] += 1
        metrics = {"cases": n, "exact": counts["exact"], **counts}
        if "tp" in counts:
            tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
            metrics.update(
                precision=ratio(tp, tp + fp),
                recall=ratio(tp, tp + fn),
                f1=ratio(2 * tp, 2 * tp + fp + fn),
            )
        if "hits" in counts:
            metrics["recall@5" if group == "campus" else "precision@5"] = ratio(
                counts["hits"], counts["total"]
            )
        groups[group] = metrics
    return {
        "scorer": VERSION,
        "dataset": manifest["version"],
        "evaluated": len(required),
        "total": len(cases),
        "groups": groups,
        "failures": failed,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("predictions", type=Path, nargs="?")
    parser.add_argument("--reference", choices=["correct", "wrong"])
    args = parser.parse_args()
    try:
        if args.reference:
            fixture = load("reference.json")
            _, failures = compare("notice", fixture["label"], fixture[args.reference])
            print(json.dumps({"errors": failures}))
            return int(bool(failures))
        if not args.predictions:
            parser.error("Supply a prediction file or --reference")
        run = json.loads(args.predictions.read_text(encoding="utf-8"))
        result = score(run["predictions"], run["supported"])
        print(json.dumps(result, indent=2))
    except (ValueError, TypeError, AttributeError, OSError, KeyError):
        parser.error("Check input schema, case IDs and dataset digests.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
