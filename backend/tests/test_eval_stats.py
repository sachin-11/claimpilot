"""Eval statistics, the real-wording gate and the co-pay citation rule (pure)."""

import pytest

from eval.e2e.common import RULE_MAP_PATH, load_yaml
from eval.e2e.metrics import score_claim
from eval.e2e.report import paired_lines
from eval.e2e.run_eval import check_gate
from eval.stats import mcnemar_exact, paired_comparison, wilson


def test_wilson_interval_matches_known_values() -> None:
    lo, hi = wilson(35, 40)
    assert (lo, hi) == (pytest.approx(0.739, abs=1e-3), pytest.approx(0.945, abs=1e-3))
    assert wilson(5, 5)[0] == pytest.approx(0.566, abs=1e-3)  # 5/5 is not "certain"
    assert wilson(5, 5)[1] == pytest.approx(1.0) and wilson(0, 5)[0] == 0.0
    assert wilson(0, 0) is None


def test_mcnemar_only_counts_the_cases_that_changed() -> None:
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(3, 3) == 1.0
    assert mcnemar_exact(0, 5) == pytest.approx(0.0625)  # 5 fixed, 0 broken: still not < 0.05
    assert mcnemar_exact(6, 0) == pytest.approx(0.03125)
    c = paired_comparison({"a": True, "b": False, "x": True}, {"a": False, "b": True, "y": True})
    assert (c["n"], c["fixed"], c["broken"]) == (2, ["b"], ["a"])


def test_paired_table_shows_a_policy_that_collapsed() -> None:
    def result(name: str, as_ok: bool) -> dict:
        scores = [
            {"claim_id": f"S{i}", "policy_id": "POL-STD", "decision_correct": True}
            for i in range(9)
        ] + [{"claim_id": "A1", "policy_id": "POL-AS", "decision_correct": as_ok}]
        return {"config": {"name": name}, "scores": scores}

    text = "\n".join(paired_lines(result("old", True), result("new", False)))
    assert "| POL-AS | 1 | 1 | 0 | - | A1 |" in text and "| all | 10 | 10 | 9 |" in text


def test_gate_fails_on_the_real_wording_slice_even_when_the_average_passes() -> None:
    spec = {
        "thresholds": {"decision_accuracy": 0.85},
        "real_wording_thresholds": {"decision_accuracy": 0.70},
        "max_thresholds": {"error_rate": 0.05},
    }
    metrics = {
        "all": {"decision_accuracy": 0.875, "error_rate": 0.0},
        "wording": {"decision_accuracy": 2 / 7},
    }
    failures = check_gate(metrics, spec)
    assert len(failures) == 1 and failures[0].startswith("real wording: decision_accuracy")
    metrics["wording"]["decision_accuracy"] = 6 / 7
    assert check_gate(metrics, spec) == []


@pytest.mark.parametrize(
    ("section", "text", "status"),
    [
        (
            "3. DEFINITIONS",
            "3.11. Co-payment means the insured will bear a specified percentage of the claim.",
            "bad",
        ),
        ("9 CLAIM PROCEDURE", "9.2 Documents to be submitted: claim form.", "bad"),
        ("9 CLAIM PROCEDURE", "Every claim shall be subject to a Co-payment of 5%.", "ok"),
        ("4. COVERAGE", "The insured bears 10% of every admissible claim as co-payment.", "ok"),
    ],
)
def test_co_pay_citation_must_state_the_percentage(section: str, text: str, status: str) -> None:
    case = {
        "claim_id": "C", "policy_id": "POL-AS", "scenario_type": "partial", "subtype": "copay",
        "expected_decision": "partial_approve", "expected_policy_rule": "co_pay_percent",
    }  # fmt: skip
    check = {
        "check": "co_pay", "applies": True, "result": "pass",
        "cited_clauses": [{"chunk_id": "c1", "section_path": section}],
    }  # fmt: skip
    run = {"status": "awaiting_approval", "coverage": [check], "clause_texts": {"c1": text}}
    assert score_claim(case, run, load_yaml(RULE_MAP_PATH))["citation"]["status"] == status
