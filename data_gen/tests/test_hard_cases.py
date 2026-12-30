"""The hard suites: the answers follow the rules, the files on disk are what the builder writes."""

import json
from datetime import timedelta
from pathlib import Path

import pytest

from data_gen.hard_cases import CASES, OUT, PREFIX, RENAMED, build_suite
from data_gen.planner import shift_months

ROOT = Path(__file__).resolve().parents[2] / OUT


@pytest.fixture(scope="module", params=list(PREFIX))
def suite(request):
    planned, pairs = build_suite(request.param)  # raises if calculator and author disagree
    return request.param, {p.spec.claim_id: p for p in planned}, pairs


def test_committed_answers_match_the_builder(suite) -> None:
    name, planned, pairs = suite
    committed = json.loads((ROOT / name / "expected.json").read_text(encoding="utf-8"))
    assert [{k: v for k, v in r.items() if k != "clause"} for r in committed] == [
        p.golden.model_dump(mode="json") for p in planned.values()
    ]
    assert json.loads((ROOT / name / "pairs.json").read_text(encoding="utf-8")) == pairs
    for p in planned.values():
        form = json.loads(
            (ROOT / name / "claims" / p.spec.claim_id / "claim_form.json").read_text("utf-8")
        )
        assert form["claimed_amount"] == p.spec.claimed_amount
        assert form["admission_date"] == str(p.spec.admission_date)


def test_waiting_period_cases_sit_exactly_on_the_boundary(suite) -> None:
    _, planned, _ = suite
    by_case = {p.spec.subtype: p.spec for p in reversed(planned.values())}
    for subtype, months in [
        ("pre_existing:{}_36_months", 36),
        ("specific_waiting:{}_24_months", 24),
        ("joint_replacement:{}_48_months", 48),
    ]:
        at = by_case[subtype.format("exactly")]
        short = by_case[subtype.format("1_day_short_of")]
        assert shift_months(at.policy_start_date, months) == at.admission_date
        assert shift_months(short.policy_start_date, months) == short.admission_date + timedelta(1)


def test_twins_differ_only_in_the_person_and_the_hospital(suite) -> None:
    _, planned, pairs = suite
    assert len(pairs) == len(RENAMED)
    identity = {"claim_id", "policy_number", "patient", "hospital", "bill_no"}
    for pair in pairs:
        a, b = planned[pair["base"]], planned[pair["variant"]]
        assert a.spec.model_dump(exclude=identity) == b.spec.model_dump(exclude=identity)
        assert a.spec.patient.name != b.spec.patient.name
        assert a.golden.expected_payable_amount == b.golden.expected_payable_amount


def test_heldout_shares_the_situations_but_no_claim_with_dev() -> None:
    dev, heldout = (build_suite(s)[0] for s in ("dev", "heldout"))
    assert [p.spec.subtype for p in dev] == [p.spec.subtype for p in heldout]
    assert len(dev) == len(CASES) + len(RENAMED)
    amounts = {p.spec.claimed_amount for p in dev} & {p.spec.claimed_amount for p in heldout}
    assert not amounts
