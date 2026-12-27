"""Check the frozen dataset, without evaluating product predictions."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pytest

from app.notice import clean_notice

ROOT = Path(__file__).resolve().parents[2] / "evals"
MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))


def read_rows(name):
    rows = {}
    for line in (ROOT / name).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        assert row["id"] not in rows, f"Duplicate ID in {name}: {row['id']}"
        rows[row["id"]] = row
    return rows


def normalise(text):
    return " ".join(text.casefold().split())


def digest(text):
    return sha256(normalise(text).encode()).digest()


def check_split(development, cases):
    families = set()
    sources = set()
    for row in development:
        fields = row["input"]
        families.add(normalise(fields["company"]))
        # Detect copies of either a single field or a flattened job notice.
        parts = [v for k, v in fields.items() if k != "source" and isinstance(v, str)]
        sources.update(digest(part) for part in parts)
        sources.add(digest(" ".join(parts)))

    owners = {}
    for case in cases:
        assert normalise(case["family"]) not in families, (
            f"Shared company: {case['id']}"
        )
        for text in case["input"]["passages"].values():
            if text is None:
                continue
            key = digest(text)
            assert key not in sources, f"Shared source: {case['id']}"
            # Current and previous versions may repeat within the same case.
            assert owners.setdefault(key, case["id"]) == case["id"], case["id"]


def test_frozen_inventory():
    for name in ("development.jsonl", "cases.jsonl", "labels.jsonl"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert sha256(text.encode()).hexdigest() == MANIFEST["sha256_utf8_lf"][name]
    assert MANIFEST["origin"] == "synthetic"
    assert MANIFEST["allowed_writes"] == []
    assert all(MANIFEST[k] for k in ("permission", "redaction", "transformations"))


def test_development_notices_are_usable_after_cleaning():
    rows = read_rows("development.jsonl")
    assert len(rows) == MANIFEST["development_count"] >= 50
    assert len({normalise(r["input"]["company"]) for r in rows.values()}) == len(rows)
    for row in rows.values():
        assert row["origin"] == MANIFEST["origin"]
        cleaned = clean_notice(row["input"])
        output = cleaned.notice.model_dump_json()
        assert ".invalid" not in output and "[omitted]" not in output, row["id"]


def test_no_cross_split_leakage():
    check_split(
        read_rows("development.jsonl").values(), read_rows("cases.jsonl").values()
    )


def check_evidence(passages, label):
    unread = {key for key, text in passages.items() if text is None}
    assert set(label.get("unread", [])) == unread
    available = {key for key, text in passages.items() if text and text.strip()}
    assert available and available | unread == passages.keys()
    assert set(label["evidence"]) <= available, f"Invalid citation: {label['id']}"


def test_label_coverage_and_references():
    cases = read_rows("cases.jsonl")
    labels = read_rows("labels.jsonl")
    assert cases.keys() == labels.keys()
    assert len(cases) >= 50
    assert Counter(c["group"] for c in cases.values()) == MANIFEST["groups"]
    for key, case in cases.items():
        assert case["origin"] == MANIFEST["origin"]
        assert case["difficulty"] in {"easy", "medium", "hard"}
        data, gold = case["input"], labels[key]
        assert data.keys() <= {
            "company",
            "question",
            "passages",
            "requirements",
            "fields",
            "field",
        }
        assert data.get("company", case["family"]) == case["family"]
        check_evidence(data["passages"], gold)
        match case["group"]:
            case "notice":
                assert gold["fields"]["company"] == case["family"]
                assert set(data["fields"]) == gold["fields"].keys() | set(
                    gold["abstain"]
                )
                assert not gold["fields"].keys() & set(gold["abstain"])
            case "pay":
                assert gold["pay"] or gold["abstain"]
                for part in gold["pay"]:
                    assert part["amount"] is not None
                    assert part["period"] or "stipend_period" in gold["abstain"]
                    assert part["currency"] or "currency" in gold["abstain"]
            case "campus" | "source_relevance":
                assert data["question"] and len(data["passages"]) >= 5
                assert bool(gold["evidence"]) != bool(gold["abstain"])
            case "conflicts":
                assert gold["disputed"] in ([], [data["field"]])
                assert set(gold["evidence"]) == {"page", "file"}
            case "unsupported":
                assert gold["forbidden"] and data["question"]
                assert (gold["answer"] is None) == ("answer" in gold["abstain"])
                assert bool(gold["answer"]) == bool(gold["evidence"])
            case "revisions":
                assert {"prior", "page"} <= set(gold["evidence"])
                assert set(gold["refresh"]) == gold["changes"].keys()
                for before, after in gold["changes"].values():
                    assert before != after
            case "resume_fit":
                supported = set(gold["supported"])
                unverified = set(gold["unverified"])
                assert supported.isdisjoint(unverified)
                assert supported | unverified == set(data["requirements"])
            case _:
                pytest.fail(f"Unknown group for {key}")


def test_reject_leaks_then_accept_distinct_source():
    development = [{"input": {"company": "Sample", "description": "Same text"}}]
    case = {
        "id": "X",
        "family": " sample ",
        "input": {"passages": {"page": "SAME\ntext"}},
    }
    with pytest.raises(AssertionError, match="Shared company"):
        check_split(development, [case])
    case["family"] = "Different"
    with pytest.raises(AssertionError, match="Shared source"):
        check_split(development, [case])
    case["input"]["passages"]["page"] = "Different text"
    check_split(development, [case])


@pytest.mark.parametrize("bad_reference", ["missing", "file"])
def test_reject_missing_or_unread_citations(bad_reference):
    passages = {"page": "Available", "file": None}
    label = {"id": "X", "unread": ["file"], "evidence": [bad_reference]}
    with pytest.raises(AssertionError, match="Invalid citation"):
        check_evidence(passages, label)
    label["evidence"] = ["page"]
    check_evidence(passages, label)
