"""Reviewer feedback: the human's decision compared with the agents' draft (pure + the admin view)."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from agent_helpers import make_agent_world
from auth_helpers import bearer
from sqlalchemy.ext.asyncio import AsyncSession
from test_auth import client_for, make_settings, make_user

from app.agents.feedback import Review, classify, summarize
from app.models import ApprovalAction, ClaimApproval, ClaimDecision, DecisionType, UserRole

D = Decimal
T0 = datetime(2026, 12, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    ("draft", "draft_amount", "action", "final", "expected"),
    [
        ("approve", D("1000"), "approved", D("1000"), "accepted"),
        ("partial_approve", D("800"), "approved", D("800"), "accepted"),
        ("partial_approve", D("800"), "edited", D("800"), "accepted"),  # same amount re-typed
        ("partial_approve", D("800"), "edited", D("950"), "amount_changed"),
        ("approve", D("1000"), "edited", D("600"), "amount_changed"),
        ("approve", D("1000"), "rejected", D("0"), "overturned"),
        ("partial_approve", D("800"), "rejected", D("0"), "overturned"),
        ("reject", D("0"), "rejected", D("0"), "accepted"),
        ("reject", D("0"), "approved", D("0"), "accepted"),  # accepting a reject draft
        ("reject", D("0"), "edited", D("500"), "overturned"),  # paid what the agents denied
        ("request_documents", None, "approved", None, "accepted"),
        ("request_documents", None, "rejected", D("0"), "overturned"),
        ("flag_for_review", None, "edited", D("700"), "flag_resolved"),
        ("flag_for_review", None, "rejected", D("0"), "flag_resolved"),
    ],
)
def test_classify(draft, draft_amount, action, final, expected) -> None:
    assert classify(draft, draft_amount, action, final) == expected


def review(n: int, draft: str, action: str, draft_amount=None, final=None, **kw) -> Review:
    return Review(
        claim_number=f"CLM-{n:03d}",
        run_id=f"run-{n}",
        draft=draft,
        draft_amount=draft_amount,
        claimed_amount=D("10000"),
        action=action,
        final_amount=final,
        reviewed_at=T0 + timedelta(hours=n),
        **kw,
    )


def test_summary_rates_breakdowns_and_disagreements() -> None:
    rows = [
        review(1, "approve", "approved", D("5000"), D("5000")),
        review(2, "partial_approve", "approved", D("4000"), D("4000"), deduction_rules=("room_rent_limit",)),
        review(3, "partial_approve", "edited", D("4000"), D("4600"), comment="room was in limit",
               deduction_rules=("room_rent_limit", "room_rent_limit", "co_pay_percent")),
        review(4, "approve", "rejected", D("5000"), D("0"), risk_flags=("early_admission",)),
        review(5, "flag_for_review", "edited", None, D("3000"), risk_flags=("early_admission",)),
        review(6, "partial_approve", "edited", D("4000"), D("3800"), deduction_rules=("room_rent_limit",)),
    ]  # fmt: skip
    out = summarize(rows)
    totals = out["totals"]
    assert (totals["reviewed"], totals["decided"], totals["flag_resolved"]) == (6, 5, 1)
    assert (totals["accepted"], totals["amount_changed"], totals["overturned"]) == (2, 2, 1)
    assert totals["agreement_rate"] == 0.4 and totals["overturn_rate"] == 0.2
    assert totals["mean_abs_amount_change"] == D("400.00")  # |+600| and |-200|
    assert totals["net_amount_change"] == D("400")  # the humans paid Rs 400 more overall

    by_rule = {r["key"]: r for r in out["by_deduction_rule"]}
    # a rule listed twice on one claim counts once
    assert by_rule["room_rent_limit"]["reviewed"] == 3
    assert by_rule["room_rent_limit"]["agreement_rate"] == round(1 / 3, 4)
    assert out["by_deduction_rule"][0]["key"] == "co_pay_percent"  # worst agreement first (0.0)

    flags = {r["key"]: r for r in out["by_risk_flag"]}
    # one overturned, one flag_resolved: rate over decided drafts only
    assert (
        flags["early_admission"]["reviewed"] == 2
        and flags["early_admission"]["agreement_rate"] == 0.0
    )
    by_decision = {r["key"]: r for r in out["by_draft_decision"]}
    assert by_decision["flag_for_review"]["agreement_rate"] is None  # nothing to agree with

    recent = out["recent_disagreements"]
    assert [r["claim_number"] for r in recent] == ["CLM-006", "CLM-004", "CLM-003"]  # newest first
    assert recent[2]["amount_delta"] == D("600") and recent[2]["comment"] == "room was in limit"
    assert recent[1]["outcome"] == "overturned" and recent[1]["amount_delta"] == D("-5000")


def test_a_rejected_draft_that_was_paid_shows_what_the_reviewer_paid() -> None:
    out = summarize([review(1, "reject", "edited", D("0"), D("6400"))])
    (row,) = out["recent_disagreements"]
    assert row["outcome"] == "overturned" and row["amount_delta"] == D("6400")
    assert out["totals"]["mean_abs_amount_change"] is None  # only amount_changed drafts count there


def test_summary_of_nothing() -> None:
    out = summarize([])
    assert out["totals"]["reviewed"] == 0 and out["totals"]["agreement_rate"] is None
    assert out["totals"]["mean_abs_amount_change"] is None and out["recent_disagreements"] == []


async def test_feedback_endpoint_reads_approvals_and_is_admin_only(session: AsyncSession) -> None:
    officer = await make_user(session, "off@example.com")
    admin = await make_user(session, "boss@example.com", UserRole.ADMIN)
    world = await make_agent_world(session)
    other = await make_agent_world(session, number="CLM-A2", policy_code="POL-T2")
    kept = ClaimDecision(
        claim_id=world.claim.id,
        decision=DecisionType.PARTIAL_APPROVE,
        payable_amount=D("44175.00"),
        deductions=[{"description": "Room rent", "amount": "20700", "clause": "room_rent_limit"}],
        risk_flags=[],
        agent_run_id="run-kept",
    )
    changed = ClaimDecision(
        claim_id=other.claim.id,
        decision=DecisionType.APPROVE,
        payable_amount=D("50000.00"),
        risk_flags=["bill_above_typical"],
        agent_run_id="run-changed",
    )
    session.add_all([kept, changed])
    await session.flush()
    session.add_all(
        [
            ClaimApproval(
                claim_id=world.claim.id,
                decision_id=kept.id,
                reviewer_id=officer.id,
                action=ApprovalAction.APPROVED,
                final_amount=D("44175.00"),
            ),
            ClaimApproval(
                claim_id=other.claim.id,
                decision_id=changed.id,
                reviewer_id=officer.id,
                action=ApprovalAction.EDITED,
                final_amount=D("42000.00"),
                comment="bill padded",
            ),
        ]
    )
    await session.flush()

    settings = make_settings()
    async with client_for(session, settings) as (http, _, _):
        forbidden = await http.get("/admin/feedback", headers=bearer(settings, officer))
        assert forbidden.status_code == 403
        resp = await http.get("/admin/feedback?days=7", headers=bearer(settings, admin))
    assert resp.status_code == 200
    body = resp.json()
    assert body["days"] == 7
    assert body["totals"]["reviewed"] == 2 and body["totals"]["agreement_rate"] == 0.5
    assert body["by_deduction_rule"][0]["key"] == "room_rent_limit"
    assert body["by_risk_flag"][0] == {
        "key": "bill_above_typical",
        "reviewed": 1,
        "accepted": 0,
        "amount_changed": 1,
        "overturned": 0,
        "flag_resolved": 0,
        "agreement_rate": 0.0,
    }
    (only,) = body["recent_disagreements"]
    assert only["claim_number"] == "CLM-A2" and only["run_id"] == "run-changed"
    assert D(only["amount_delta"]) == D("-8000.00") and only["comment"] == "bill padded"
