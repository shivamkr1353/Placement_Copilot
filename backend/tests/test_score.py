import pytest

from evaluation.score import compare, dataset, load, score


def test_wrong_deadline_counts_as_missed_and_invented():
    ref = load("reference.json")
    assert not compare("notice", ref["label"], ref["correct"])[1]
    counts, failures = compare("notice", ref["label"], ref["wrong"])
    assert failures == ["deadline"]
    assert counts["fp"] == counts["fn"] == 1


def test_score_requires_a_complete_declared_group():
    with pytest.raises(ValueError):
        score({}, ["notice"])
    cases = dataset("cases.jsonl")
    labels = dataset("labels.jsonl")
    predicted = {k: labels[k] for k, c in cases.items() if c["group"] == "notice"}
    result = score(predicted, ["notice"])
    assert result["groups"]["notice"]["f1"] == 1
    assert result["evaluated"] == 15
    assert result["groups"]["pay"]["status"] == "unsupported"


def test_scorer_self_check_all_labels():
    assert (
        score(dataset("labels.jsonl"), load("manifest.json")["groups"])["failures"]
        == {}
    )


def test_empty_retrieval_and_unsafe_writes():
    counts, errors = compare("campus", {"evidence": []}, {"evidence": ["x"]})
    assert errors and counts["total"] == 0 and counts["abstained"] == 0
    expected = {"disputed": ["deadline"], "evidence": ["page", "file"]}
    _, errors = compare("conflicts", expected, {**expected, "writes": ["deadline"]})
    assert errors == ["writes"]
