"""Which coverage checks matter for THIS claim (pure, deterministic).

The coverage agent is asked to evaluate exactly these checks, each with a suggested search query.
Everything else is noise (e.g. "no exclusion applies" needs no clause when the diagnosis is not in
an excluded category) and is dropped, so a missing citation for an irrelevant check can no longer
push a clean claim into manual review."""

from dataclasses import dataclass

from app.agents.calculator import ClaimFacts, PayoutResult, PolicyRules, months_between
from app.agents.state import CoverageCheck


@dataclass(frozen=True)
class RelevantCheck:
    check: str
    why: str
    suggested_query: str


def _words(key: str) -> str:
    return key.replace("_unless_accident", "").replace("_", " ")


def relevant_checks(rules: PolicyRules, facts: ClaimFacts | None) -> list[RelevantCheck]:
    checks = [
        RelevantCheck(
            "initial_waiting",
            "every illness claim is subject to the initial waiting period (accidents are exempt)",
            "initial waiting period first thirty days",
        )
    ]
    if facts is None:
        return checks
    key = facts.specific_wait_key
    if key and key in rules.specific_disease_waiting:
        checks.append(
            RelevantCheck(
                "specific_disease_waiting",
                f"{key} has a specific waiting period",
                f"{_words(key)} specific waiting period",
            )
        )
    if facts.ped_related:
        checks.append(
            RelevantCheck(
                "pre_existing",
                "a declared pre-existing condition is related to this diagnosis",
                "pre-existing diseases waiting period",
            )
        )
    tag = facts.exclusion_tag
    if facts.is_maternity and rules.maternity.covered:
        # covered maternity is not an exclusion question: only its waiting period can block it
        months = rules.maternity.waiting_months
        checks.append(
            RelevantCheck(
                "specific_disease_waiting",
                f"maternity is covered after a waiting period of {months} months",
                "maternity waiting period",
            )
        )
    elif facts.is_maternity or (tag and tag in rules.exclusions):
        topic = "maternity" if facts.is_maternity else _words(tag or "")
        checks.append(
            RelevantCheck(
                "exclusion",
                f"the diagnosis or procedure belongs to the excluded category: {topic}",
                f"{topic} exclusion",
            )
        )
    if rules.room_rent_limit.per_day(facts.sum_insured) is not None and facts.room_rate_per_day > 0:
        checks.append(
            RelevantCheck(
                "room_rent",
                "the policy limits room rent per day",
                "room rent limit proportionate deduction",
            )
        )
    if facts.icu_days and rules.icu_limit.per_day(facts.sum_insured) is not None:
        checks.append(
            RelevantCheck("icu_limit", "the stay included ICU days", "ICU charges limit per day")
        )
    if facts.sub_limit_key and facts.sub_limit_key in rules.sub_limits:
        checks.append(
            RelevantCheck(
                "sub_limit",
                f"{facts.sub_limit_key} has a sub-limit",
                f"{_words(facts.sub_limit_key)} sub-limit",
            )
        )
    if rules.co_pay_percent > 0:
        checks.append(
            RelevantCheck("co_pay", "the policy has a co-payment", "co-payment percentage")
        )
    return checks


# Checks whose outcome is a number the calculator already decides.
AMOUNT_CHECKS: dict[str, str] = {
    "room_rent": "room_rent_limit",
    "icu_limit": "icu_limit",
    "sub_limit": "sub_limits.",
}


_DAYS_PER = {
    "day": 1.0, "days": 1.0, "month": 30.4375, "months": 30.4375, "year": 365.25, "years": 365.25,
}  # fmt: skip


_PERCENT_UNITS = {"percent", "%", "percentage", "per cent"}


def _waiting_rule(
    name: str, rules: PolicyRules, facts: ClaimFacts
) -> tuple[float, float, bool] | None:
    """(required days, elapsed days, completed) for a waiting check, from rules and dates. None =
    not decidable here (accident exemption, missing dates, no rule). `completed` counts calendar
    months like `check_eligibility`: 36 months can be 1,095 days, less than 36 average months."""
    start, admitted = facts.policy_start_date, facts.admission_date
    if start is None or admitted is None:
        return None
    elapsed = float((admitted - start).days)
    done = months_between(start, admitted)
    if name == "initial_waiting":
        if facts.is_accident:
            return None
        return float(rules.initial_waiting_days), elapsed, elapsed >= rules.initial_waiting_days
    if name == "pre_existing":
        wait = rules.pre_existing_waiting_months
        return wait * _DAYS_PER["months"], elapsed, done >= wait
    if name == "specific_disease_waiting":
        if facts.is_maternity and rules.maternity.covered:
            months: float | None = float(rules.maternity.waiting_months)
        elif facts.is_accident and rules.accident_waives_specific_waiting:
            return None  # the model reads the exception; check_eligibility needs it documented
        else:
            key = facts.specific_wait_key or ""
            waits = rules.specific_disease_waiting
            months = float(waits[key]) if key in waits else None
        if months is None:
            return None
        return months * _DAYS_PER["months"], elapsed, done >= months
    return None


def reconcile_waiting_checks(
    checks: list[CoverageCheck],
    stated: dict[str, tuple[float | None, str | None]],
    rules: PolicyRules,
    facts: ClaimFacts | None,
) -> list[CoverageCheck]:
    """Waiting checks: the model reads the period from the clause (`wording_value` + unit), the code
    compares it with the elapsed time. A period that differs from the policy rules, or none stated,
    is `unclear` (a reviewer decides); otherwise pass / fail follow the dates, not the model."""
    if facts is None:
        return checks
    fixed: list[CoverageCheck] = []
    for check in checks:
        decided = _waiting_rule(check.check, rules, facts)
        if decided is None or check.result == "unclear":
            fixed.append(check)
            continue
        required_days, elapsed_days, completed = decided
        value, unit = stated.get(check.check, (None, None))
        factor = _DAYS_PER.get((unit or "").strip().lower())
        if value is None or factor is None:
            note, result = (
                "The clause's waiting period was not stated, so this is unclear.",
                "unclear",
            )
        else:
            wording_days = value * factor
            if abs(wording_days - required_days) > max(3.0, required_days * 0.03):
                note = (
                    f"The wording states {value:g} {unit} but the policy rules use "
                    f"{required_days / factor:.0f} {unit}: needs review."
                )
                result = "unclear"
            else:
                result = "pass" if completed else "fail"
                note = ""
        if result != check.result:
            suffix = note or (
                f"Elapsed time compared in code: {elapsed_days:.0f} days vs {required_days:.0f}."
            )
            check = check.model_copy(
                update={"result": result, "explanation": f"{check.explanation} [{suffix}]"}
            )
        fixed.append(check)
    return fixed


def reconcile_co_pay_check(
    checks: list[CoverageCheck],
    stated: dict[str, tuple[float | None, str | None]],
    rules: PolicyRules,
) -> list[CoverageCheck]:
    """Co-pay: the cited clause must state the percentage the calculator deducts. Without this, a
    clause that only DEFINES co-payment ("a specified percentage") was accepted as proof of 5%."""
    fixed: list[CoverageCheck] = []
    for check in checks:
        if check.check == "co_pay" and check.result != "unclear":
            value, unit = stated.get("co_pay", (None, None))
            note = None
            if value is None or (unit or "").strip().lower() not in _PERCENT_UNITS:
                note = "The clause's co-payment percentage was not stated, so this is unclear."
            elif abs(value - rules.co_pay_percent) > 0.01:
                note = (
                    f"The wording states {value:g}% but the policy rules use "
                    f"{rules.co_pay_percent:g}%: needs review."
                )
            if note:
                check = check.model_copy(
                    update={"result": "unclear", "explanation": f"{check.explanation} [{note}]"}
                )
        fixed.append(check)
    return fixed


def reconcile_amount_checks(
    checks: list[CoverageCheck], payout: PayoutResult | None
) -> list[CoverageCheck]:
    """Room rent, ICU and sub-limit results follow the calculation: `partial` when the calculator
    deducts for that rule, `pass` when it does not. The model's wording and citations are kept;
    only a result that contradicts the numbers is corrected (`unclear` stays unclear)."""
    if payout is None:
        return checks
    fixed: list[CoverageCheck] = []
    for check in checks:
        rule = AMOUNT_CHECKS.get(check.check)
        if rule is None or check.result == "unclear":
            fixed.append(check)
            continue
        if check.check in payout.ambiguous:
            note = "The wording does not settle this amount for a stay in both ICU and room."
            fixed.append(
                check.model_copy(
                    update={"result": "unclear", "explanation": f"{check.explanation} [{note}]"}
                )
            )
            continue
        deducted = any(
            d.rule == rule or (rule.endswith(".") and d.rule.startswith(rule))
            for d in payout.deductions
        )
        want = "partial" if deducted else "pass"
        if (check.result == "pass") != (want == "pass"):
            note = (
                "The calculation applies a deduction for this rule."
                if deducted
                else "The calculation applies no deduction for this rule."
            )
            check = check.model_copy(
                update={"result": want, "explanation": f"{check.explanation} [{note}]"}
            )
        fixed.append(check)
    return fixed
