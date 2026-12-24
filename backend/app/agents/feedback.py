"""Reviewer feedback: how often the human reviewer agreed with the agents' draft decision (pure).

The golden set measures the system offline; in production the reviewer's decision is the ground
truth. Every approval is compared with the draft it settled, so disagreement can be watched over
time and broken down by what the draft relied on (decision type, deduction rules, risk flags).

Outcome of one review:
    accepted       the reviewer kept the draft (same decision; same amount when there is one)
    amount_changed the reviewer kept the direction but paid a different amount
    overturned     the reviewer reversed the draft (paid a claim the draft rejected, rejected one
                   the draft approved, or decided a document request differently)
    flag_resolved  the draft was flag_for_review: there was no automatic decision to agree with, so
                   these count as review load and are left out of the agreement rate
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

Outcome = Literal["accepted", "amount_changed", "overturned", "flag_resolved"]
DISAGREEMENTS: frozenset[str] = frozenset({"amount_changed", "overturned"})
PAYING_DRAFTS = frozenset({"approve", "partial_approve"})


@dataclass(frozen=True)
class Review:
    """One settled draft: the agents' decision and what the reviewer did with it."""

    claim_number: str
    run_id: str | None
    draft: str  # DecisionType value
    draft_amount: Decimal | None  # the draft's payable amount
    claimed_amount: Decimal | None
    action: str  # ApprovalAction value: approved | edited | rejected
    final_amount: Decimal | None
    reviewed_at: datetime
    comment: str | None = None  # the reviewer's internal note (never sent to the customer)
    deduction_rules: tuple[str, ...] = ()
    risk_flags: tuple[str, ...] = ()


def classify(
    draft: str, draft_amount: Decimal | None, action: str, final_amount: Decimal | None
) -> Outcome:
    if draft == "flag_for_review":
        return "flag_resolved"
    if action == "approved":
        return "accepted"  # the draft as it is
    if action == "rejected":
        return "accepted" if draft == "reject" else "overturned"
    # edited: the reviewer set the amount
    if draft not in PAYING_DRAFTS:
        return "overturned"  # paid a claim the draft rejected (or asked documents for)
    if draft_amount is not None and final_amount == draft_amount:
        return "accepted"
    return "amount_changed"


def amount_delta(review: Review) -> Decimal | None:
    """Reviewer's amount minus the draft's payable amount (positive = the human paid more)."""
    if review.final_amount is None or review.draft_amount is None:
        return None  # a document request or a flagged draft has no amount to compare with
    return review.final_amount - review.draft_amount


@dataclass
class _Tally:
    reviewed: int = 0
    accepted: int = 0
    amount_changed: int = 0
    overturned: int = 0
    flag_resolved: int = 0

    def add(self, outcome: Outcome) -> None:
        self.reviewed += 1
        setattr(self, outcome, getattr(self, outcome) + 1)

    @property
    def decided(self) -> int:
        return self.reviewed - self.flag_resolved

    def as_dict(self) -> dict[str, Any]:
        return {
            "reviewed": self.reviewed,
            "accepted": self.accepted,
            "amount_changed": self.amount_changed,
            "overturned": self.overturned,
            "flag_resolved": self.flag_resolved,
            "agreement_rate": _rate(self.accepted, self.decided),
        }


@dataclass
class _Groups:
    tallies: dict[str, _Tally] = field(default_factory=dict)

    def add(self, key: str, outcome: Outcome) -> None:
        self.tallies.setdefault(key, _Tally()).add(outcome)

    def rows(self) -> list[dict[str, Any]]:
        """Worst agreement first (then the most reviewed), so the weak spot is on top."""
        rows = [{"key": k, **t.as_dict()} for k, t in self.tallies.items()]
        return sorted(
            rows,
            key=lambda r: (
                r["agreement_rate"] if r["agreement_rate"] is not None else 2.0,
                -r["reviewed"],
                r["key"],
            ),
        )


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def summarize(reviews: Iterable[Review], *, recent: int = 20) -> dict[str, Any]:
    """Totals, breakdowns and the latest disagreements, for the admin feedback page."""
    total = _Tally()
    by_decision, by_rule, by_flag = _Groups(), _Groups(), _Groups()
    deltas: list[Decimal] = []
    disagreements: list[dict[str, Any]] = []

    for review in reviews:
        outcome = classify(review.draft, review.draft_amount, review.action, review.final_amount)
        total.add(outcome)
        by_decision.add(review.draft, outcome)
        for rule in dict.fromkeys(review.deduction_rules):  # a rule twice on one claim counts once
            by_rule.add(rule, outcome)
        for flag in dict.fromkeys(review.risk_flags):
            by_flag.add(flag, outcome)
        delta = amount_delta(review)
        if outcome == "amount_changed" and delta is not None:
            deltas.append(delta)
        if outcome in DISAGREEMENTS:
            disagreements.append(
                {
                    "claim_number": review.claim_number,
                    "run_id": review.run_id,
                    "outcome": outcome,
                    "draft": review.draft,
                    "draft_amount": review.draft_amount,
                    "action": review.action,
                    "final_amount": review.final_amount,
                    "claimed_amount": review.claimed_amount,
                    "amount_delta": delta,
                    "comment": review.comment,
                    "reviewed_at": review.reviewed_at,
                }
            )

    disagreements.sort(key=lambda d: d["reviewed_at"], reverse=True)
    totals = total.as_dict()
    totals["decided"] = total.decided
    totals["overturn_rate"] = _rate(total.overturned, total.decided)
    totals["mean_abs_amount_change"] = (
        (sum(abs(d) for d in deltas) / len(deltas)).quantize(Decimal("0.01")) if deltas else None
    )
    totals["net_amount_change"] = sum(deltas, Decimal("0.00")) if deltas else None
    return {
        "totals": totals,
        "by_draft_decision": by_decision.rows(),
        "by_deduction_rule": by_rule.rows(),
        "by_risk_flag": by_flag.rows(),
        "recent_disagreements": disagreements[:recent],
    }
