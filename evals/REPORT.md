# Evaluation report

**What can a student safely copy from a brief?** The current runner tests whether the system extracts requested fields, identifies disagreements, and keeps the right source references. It covers 15 notices and 10 conflict cases out of [85 synthetic evaluation cases](manifest.json). The [50 development examples](development.jsonl) are separate.

## Results by version

| Dataset 1.0.0, scorer 1.0 | [A9](results/a9/report.json) | [T4](results/t4/report.json) | [Reproduction at 24c3a3b](results/replay-24c3a3b/report.json) |
| --- | ---: | ---: | ---: |
| Scored cases | 25/85 | 25/85 | 25/85 |
| Notice field precision | 0.6875 | 0.6875 | 0.6875 |
| Notice field recall | 0.3793 | 0.3793 | 0.3793 |
| Notice field F1 | 0.4889 | 0.4889 | 0.4889 |
| Complete notices correct | 2/15 | 2/15 | 2/15 |
| Conflict F1 | 0.8333 | 0.8333 | 0.8333 |
| Complete conflict cases correct | 6/10 | 6/10 | 6/10 |
| Median compute time in ms | 0.0897 | 0.1059 | 0.2878 |
| p95 compute time in ms | 1.7202 | 1.8892 | 4.2137 |
| External calls / provider charges | 0 / $0 | 0 / $0 | 0 / $0 |

Every run used local rules. The timings cover extraction, validation and brief construction. They exclude process startup, the browser, network and review. A single run on a development machine cannot establish a latency trend or a change in student effort.

A9 and T4 have different source fingerprints and share Git base `456b955` because their changes were uncommitted at capture time. The third column reruns the T4 protocol against the committed [24c3a3b source](https://github.com/shivamkr1353/Placement_Copilot/tree/24c3a3b). All three prediction files matched byte for byte on the review machine. The reproduction uses the [same predictions](results/t4/predictions.json). Each report records the full source fingerprint.

## Where the system fails

- **Omitted fields dominate.** The notice group has 22 true positives, 10 false positives and 36 false negatives. A wrong value counts once on each error side. Case E001 missed the expected deadline breakdown and location. The extractor can preserve a date as one phrase while the label asks for separate year and zone fields.
- **A correct value can still have weak evidence.** E050 and E054 failed the citation check alone. The scorer requires matching sources and unread flags for an exact case. Field F1 alone hides these errors.
- **A disputed fact can slip through.** The conflict group has five true positives, one false positive and one false negative. Inspect the original notice before approving an external save. The [two-track regression](../docs/case-study.md) covers a different, development-only failure.

Pay, campus retrieval, source relevance, unsupported claims, revisions and resume fit each have 10 cases awaiting predictions. The labels were AI-authored and await independent review. The reserved resume inputs were seen in development. A blind resume evaluation requires fresh cases. There is no measured student time saving or live model score in this table.

## Reproduce

Use the [setup commands](../README.md#run-the-rehearsal). From `backend` in a Git checkout, run the following commands.

```powershell
uv run --locked python -m evaluation.score ../evals/results/a9/predictions.json
uv run --locked python -m evaluation.score ../evals/results/t4/predictions.json
uv run --locked python -m evaluation.baseline --checkpoint T4
uv run --locked pytest -q tests/test_evaluation_data.py tests/test_score.py
```

The first two commands rescore saved predictions. The third runs the current [extractor and verifier](../backend/evaluation/baseline.py) on the same input groups. Compare counts, per-case failures and versions. Timing varies. To test the scorer itself, `uv run --locked python -m evaluation.score --reference wrong` should flag the deadline and exit with code 1.

[Dataset and leakage checks](README.md) · [Scorer implementation](../backend/evaluation/score.py) · [Separate research cache benchmark](../docs/handover.md#research-and-recovery)
