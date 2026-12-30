"""How much could be settled without a human, and what could that cost? (no LLM, no database)

    python -m eval.e2e.automation RESULTS_DIR [RESULTS_DIR ...] [--out report.md]

The product always asks a human before paying; this asks what WOULD have happened if some drafts
had been settled automatically. Two numbers matter:
  automation rate   share of claims settled without a reviewer
  money at risk     rupees paid or withheld wrongly on those claims
With few or no errors seen, the observed loss is not the risk. The report therefore also gives a
pessimistic estimate: the upper end of the 95% interval of the error rate, times the average amount.
"""

import argparse
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eval.e2e.common import AMOUNT_TOLERANCE
from eval.stats import wilson

SETTLING = ("approve", "partial_approve", "reject")
REVIEWING = ("flag_for_review", "request_documents")


@dataclass(frozen=True)
class Rule:
    """Which drafts would be settled without a reviewer."""

    name: str
    allows: Callable[[dict[str, Any]], bool]


def _pays(s: dict[str, Any], cap: float | None = None) -> bool:
    return s["predicted_decision"] in ("approve", "partial_approve") and (
        cap is None or float(s["payable_pred"] or 0) <= cap
    )


RULES = [
    Rule("Every draft with a clear decision", lambda s: s["predicted_decision"] in SETTLING),
    Rule("Payments only (a human confirms every rejection)", _pays),
    Rule("Payments up to Rs 1,00,000", lambda s: _pays(s, 100_000)),
    Rule("Payments up to Rs 50,000", lambda s: _pays(s, 50_000)),
    Rule("Payments, digital documents only", lambda s: _pays(s) and not s.get("scan_kind")),
]


def money_error(s: dict[str, Any]) -> tuple[float, float]:
    """(paid too much, withheld from the customer) if this draft were settled as it is."""
    paid = 0.0 if s["predicted_decision"] == "reject" else float(s["payable_pred"] or 0)
    if s["expected_decision"] in REVIEWING:
        # The right answer was "ask somebody": the whole payment is unjustified until they have.
        return paid, 0.0
    diff = paid - float(s["payable_expected"] or 0)
    if abs(diff) <= AMOUNT_TOLERANCE:
        return 0.0, 0.0
    return max(diff, 0.0), max(-diff, 0.0)


def is_wrong(s: dict[str, Any]) -> bool:
    return not s["decision_correct"] or s["amount_ok"] is False


def simulate(scores: list[dict[str, Any]], rule: Rule) -> dict[str, Any]:
    auto = [s for s in scores if s["ok_run"] and rule.allows(s)]
    wrong = [s for s in auto if is_wrong(s)]
    errors = [money_error(s) for s in auto]
    # A rejection carries no amount of its own. Counting it as Rs 0 would make automating
    # rejections look cheap, although a wrong one withholds a whole claim.
    amounts = [float(s["payable_pred"]) for s in scores if _pays(s) and rule.allows(s)]
    mean_amount = sum(amounts) / len(amounts) if amounts else 0.0
    interval = wilson(len(wrong), len(auto))
    return {
        "rule": rule.name,
        "claims": len(scores),
        "auto": len(auto),
        "wrong": [s["claim_id"] for s in wrong],
        "overpaid": sum(o for o, _ in errors),
        "withheld": sum(w for _, w in errors),
        "error_upper": interval[1] if interval else None,
        # every error assumed to lose a whole average claim
        "risk_per_claim": interval[1] * mean_amount if interval else None,
    }


def claims_needed(error_rate: float) -> int:
    """Claims without a single error needed before the 95% interval ends below `error_rate`."""
    n = 1
    while wilson(0, n)[1] > error_rate:  # type: ignore[index]
        n += 1
    return n


def unneeded_reviews(scores: list[dict[str, Any]]) -> list[str]:
    """Sent to a human although the right answer was a settlement: work, not damage."""
    return [
        s["claim_id"]
        for s in scores
        if s["predicted_decision"] in REVIEWING and s["expected_decision"] in SETTLING
    ]


def _table(scores: list[dict[str, Any]]) -> list[str]:
    out = [
        "| settle automatically | automated | wrong | overpaid Rs | withheld Rs "
        "| error rate could be up to | pessimistic loss per claim Rs |",
        "|---|---|---|---|---|---|---|",
    ]
    for rule in RULES:
        r = simulate(scores, rule)
        if not r["auto"]:
            out.append(f"| {r['rule']} | 0/{r['claims']} | - | - | - | - | - |")
            continue
        out.append(
            f"| {r['rule']} | {r['auto']}/{r['claims']} ({r['auto'] / r['claims']:.0%}) "
            f"| {len(r['wrong'])} | {r['overpaid']:,.0f} | {r['withheld']:,.0f} "
            f"| {r['error_upper']:.0%} | {r['risk_per_claim']:,.0f} |"
        )
    return out


def render(runs: dict[str, list[dict[str, Any]]]) -> str:
    out = [
        "# Automation vs risk",
        "",
        "What would have happened if some drafts had been settled without a reviewer. The product "
        "asks a human before every settlement today; this is a simulation on saved eval results.",
        "",
        "How to read it: *wrong* is what was seen. *Error rate could be up to* is the upper end of "
        "the 95% interval, because a small test with no errors does not prove there are none. "
        "*Pessimistic loss* assumes that rate and that each error loses a whole average claim; "
        "automating pays off only where a manual review costs more than that.",
        "",
        f"To claim an error rate below 5% / 2% / 1%, about {claims_needed(0.05)} / "
        f"{claims_needed(0.02)} / {claims_needed(0.01)} independent claims must be settled "
        "automatically in a test without one error.",
        "",
        "The claims are synthetic and mostly sit on rule boundaries: neither the automation rate "
        "nor the loss is a forecast for real traffic. Suites that share situations are not "
        "independent, which makes a pooled interval look narrower than it is.",
    ]
    pooled = [s for scores in runs.values() for s in scores]
    sections = dict(runs)
    if len(runs) > 1:
        sections = {"All runs pooled": pooled, **runs}
    for name, scores in sections.items():
        out += ["", f"## {name}", "", *_table(scores)]
        reviews = unneeded_reviews(scores)
        failed = [s["claim_id"] for s in scores if not s["ok_run"]]
        out += [
            "",
            f"Reviews that a perfect system would not need: {len(reviews)}"
            + (f" ({', '.join(reviews)})." if 0 < len(reviews) <= 12 else "."),
        ]
        if failed:
            out.append(f"Runs that failed, left to a human: {', '.join(failed)}.")
        wrong = [s for s in scores if s["ok_run"] and RULES[0].allows(s) and is_wrong(s)]
        if wrong and name != "All runs pooled":
            out += ["", "| wrong settlement | expected | drafted | overpaid Rs | withheld Rs |"]
            out.append("|---|---|---|---|---|")
            for s in wrong:
                over, held = money_error(s)
                out.append(
                    f"| {s['claim_id']} {s['subtype']} | {s['expected_decision']} "
                    f"{s['payable_expected']} | {s['predicted_decision']} {s['payable_pred']} "
                    f"| {over:,.0f} | {held:,.0f} |"
                )
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m eval.e2e.automation", description=__doc__)
    p.add_argument("runs", nargs="+", type=Path)
    p.add_argument("--policy", help="only claims on this policy, e.g. POL-AS (real wording)")
    p.add_argument("--out", type=Path)
    args = p.parse_args(argv)
    runs = {}
    for folder in args.runs:
        scores = json.loads((folder / "scores.json").read_text(encoding="utf-8"))
        runs[folder.name] = [s for s in scores if args.policy in (None, s["policy_id"])]
    text = render(runs)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)  # noqa: T201 - a command line report
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
