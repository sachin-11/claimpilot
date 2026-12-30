"""Golden answers follow policy_rules.yaml, the documents never change."""

import json
from pathlib import Path

import pytest

from data_gen.config import DOCUMENT_RULES, SubLimit, load_policy_rules, load_typical_costs
from data_gen.planner import plan_claims
from data_gen.regrade import check_documents, regrade

DATA = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def planned():
    return plan_claims(40, 42, load_policy_rules(DOCUMENT_RULES), load_typical_costs())


def test_the_documents_on_disk_are_the_planned_claims(planned) -> None:
    check_documents(planned, DATA / "claims")


def test_grading_with_the_planning_rules_changes_nothing(planned) -> None:
    rules, costs = load_policy_rules(DOCUMENT_RULES), load_typical_costs()
    for p in planned:
        assert regrade(p, rules, costs).golden == p.golden


def test_committed_golden_answers_match_the_current_rules(planned) -> None:
    rules, costs = load_policy_rules(), load_typical_costs()
    disk = json.loads((DATA / "golden" / "expected.json").read_text(encoding="utf-8"))
    for p, row in zip(planned, disk, strict=True):
        golden = regrade(p, rules, costs).golden.model_dump(mode="json")
        golden["has_scanned_copy"] = row["has_scanned_copy"]
        assert golden == row


def test_pre_existing_claim_after_36_months_is_payable(planned) -> None:
    claim = next(p for p in planned if p.spec.claim_id == "CLM-018")  # admitted after 39 months
    g = regrade(claim, load_policy_rules(), load_typical_costs())
    assert g.golden.expected_decision.value == "partial_approve"
    assert g.golden.expected_payable_amount == 133036  # 5% co-pay on 140,038
    assert g.spec.subtype == "was_rejected:pre_existing"


def test_sub_limit_is_the_lower_of_amount_and_percent() -> None:
    cataract = SubLimit(amount=40000, unit="per_eye", percent_of_si=25)
    assert cataract.limit(100000) == 25000 and cataract.limit(500000) == 40000
    assert SubLimit(amount=30000).limit(50000) == 30000
