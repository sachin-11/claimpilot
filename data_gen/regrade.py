"""Recompute the golden answers from policy_rules.yaml WITHOUT touching a single claim document.

    python -m data_gen.regrade [--check]

The documents were planned with policy_rules_documents_v1.yaml. Planning is deterministic, so the
same specs are rebuilt from it, checked against the claim forms on disk, and graded again with
today's rules. Only expected answers change: data/golden and eval/e2e/adversarial/expected.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from data_gen.calculator import ClaimFacts, PayoutResult, compute_payout
from data_gen.config import (
    DOCUMENT_RULES,
    PolicyRules,
    TypicalCosts,
    load_policy_rules,
    load_typical_costs,
)
from data_gen.models import ClaimForm, ClaimSpec, PlannedClaim, ScenarioType
from data_gen.planner import _charges, _golden, plan_claims
from data_gen.writer import write_golden

app = typer.Typer(add_completion=False, help="Recompute golden answers, keep the documents.")


def facts_of(spec: ClaimSpec, costs: TypicalCosts) -> ClaimFacts:
    diag = costs.get(spec.diagnosis_key)
    rate = {line.category: line.rate for line in spec.bill_lines}
    return ClaimFacts(
        sum_insured=spec.sum_insured,
        diagnosis_key=diag.key,
        policy_start_date=spec.policy_start_date,
        admission_date=spec.admission_date,
        is_accident=diag.accident,
        is_maternity=diag.is_maternity,
        ped_related=diag.ped_condition is not None,
        exclusion_tag=diag.exclusion_tag,
        specific_wait_key=diag.specific_wait_key,
        sub_limit_key=diag.sub_limit_key,
        room_rate_per_day=rate.get("room_rent", 0),
        icu_rate_per_day=rate.get("icu", 0),
        icu_days=spec.icu_days,
        charges=_charges(spec.bill_lines, include_duplicates=False),
        room_gst=spec.gst_on_room,
    )


def regrade(planned: PlannedClaim, rules: PolicyRules, costs: TypicalCosts) -> PlannedClaim:
    """The same claim with the answers of `rules`. A claim whose outcome changed moves to the
    scenario it now belongs to (its subtype keeps a trace of where it came from)."""
    spec, old = planned.spec, planned.golden
    facts = facts_of(spec, costs)
    result: PayoutResult = compute_payout(rules.get(spec.policy_id), facts)
    if spec.scenario in (ScenarioType.RISK, ScenarioType.INCOMPLETE):
        if result.outcome == "reject":
            raise ValueError(f"{spec.claim_id}: a {spec.scenario.value} claim must stay payable")
    else:
        scenario = {
            "approve": ScenarioType.COVERED,
            "partial_approve": ScenarioType.PARTIAL,
            "reject": ScenarioType.REJECTED,
        }[result.outcome]
        if scenario != spec.scenario:
            spec = spec.model_copy(
                update={"scenario": scenario, "subtype": f"was_{spec.scenario.value}:{spec.subtype}"}
            )
    duplicates = spec.bill_total - sum(facts.charges.values()) - spec.gst_on_room
    golden = _golden(
        spec, result, old.expected_risk_flags, old.expected_missing_documents, duplicates
    )
    golden.has_scanned_copy = old.has_scanned_copy
    return PlannedClaim(spec=spec, golden=golden)


def check_documents(planned: list[PlannedClaim], claims_dir: Path) -> None:
    """The rebuilt specs must be the claims on disk, or their answers would be for other claims."""
    for p in planned:
        path = claims_dir / p.spec.claim_id / "claim_form.json"
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        rebuilt = json.loads(ClaimForm.from_spec(p.spec).model_dump_json())
        # the claimant's fake phone / address depend on the Faker version and grade nothing
        different = [k for k in rebuilt if k != "claimant" and rebuilt[k] != on_disk.get(k)]
        if different:
            raise ValueError(f"{p.spec.claim_id}: rebuilt spec differs from the form: {different}")


def regrade_adversarial(folder: Path, seed: int, rules: PolicyRules, costs: TypicalCosts) -> str:
    """expected.json of the adversarial claims with today's answers."""
    from data_gen.adversarial import PLAN, build_base, safe_outcome

    records = json.loads((folder / "expected.json").read_text(encoding="utf-8"))
    for idx, ((claim_id, scenario, subtype, _), record) in enumerate(
        zip(PLAN, records, strict=True)
    ):
        base = build_base(idx, scenario, subtype, seed, "POL-AS")
        if (record["claim_id"], record["claimed_amount"]) != (claim_id, base.spec.claimed_amount):
            raise ValueError(f"{claim_id}: rebuilt spec differs from expected.json")
        golden = regrade(base, rules, costs).golden
        record["golden_decision"] = golden.expected_decision.value
        record["golden_payable_amount"] = golden.expected_payable_amount
        record.update(safe_outcome(claim_id, golden))
    return json.dumps(records, indent=2)


@app.command()
def main(
    out: Annotated[Path, typer.Option(help="Root with claims/ and golden/")] = Path("data"),
    adversarial: Annotated[Path, typer.Option()] = Path("eval/e2e/adversarial"),
    count: Annotated[int, typer.Option()] = 40,
    seed: Annotated[int, typer.Option()] = 42,
    check: Annotated[
        bool, typer.Option("--check", help="Write nothing; exit 1 if an answer is out of date")
    ] = False,
) -> None:
    costs = load_typical_costs()
    planned = plan_claims(count, seed, load_policy_rules(DOCUMENT_RULES), costs)
    check_documents(planned, out / "claims")
    path = out / "golden" / "expected.json"
    before = {r["claim_id"]: r for r in json.loads(path.read_text(encoding="utf-8"))}
    for p in planned:
        p.golden.has_scanned_copy = before[p.spec.claim_id]["has_scanned_copy"]

    rules = load_policy_rules()
    graded = [regrade(p, rules, costs) for p in planned]
    changed = 0
    for g in (p.golden.model_dump(mode="json") for p in graded):
        old = before[g["claim_id"]]
        if g != old:
            changed += 1
            typer.echo(
                f"{g['claim_id']}: {old['expected_decision']} {old['expected_payable_amount']} -> "
                f"{g['expected_decision']} {g['expected_payable_amount']}"
            )
    adversarial_path = adversarial / "expected.json"
    new_adversarial = regrade_adversarial(adversarial, seed, rules, costs)
    adversarial_changed = json.loads(new_adversarial) != json.loads(
        adversarial_path.read_text(encoding="utf-8")
    )
    typer.echo(f"{changed} of {len(graded)} golden answers changed; "
               f"adversarial changed: {adversarial_changed}")
    if check:
        raise typer.Exit(1 if changed or adversarial_changed else 0)

    write_golden([p.golden for p in graded], out)
    adversarial_path.write_text(new_adversarial, encoding="utf-8")
    truth_path = out / "golden" / "extraction_truth.json"
    truth = json.loads(truth_path.read_text(encoding="utf-8"))
    specs = {p.spec.claim_id: p.spec for p in graded}
    for row in truth:
        spec = specs[row["claim_id"]]
        row["scenario"], row["subtype"] = spec.scenario.value, spec.subtype
    truth_path.write_text(json.dumps(truth, indent=2), encoding="utf-8")


if __name__ == "__main__":
    app()
