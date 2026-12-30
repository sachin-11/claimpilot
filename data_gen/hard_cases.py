"""Hard POL-AS claims: one per rule boundary or exception of the real wording.

    python -m data_gen.hard_cases            # writes eval/e2e/hard/{dev,heldout,scan}

Two suites with the same 30 situations but different patients, diagnoses, dates and amounts:
  dev      look at the failures, fix the app, run again
  heldout  run rarely and never tune on it: it is the number to report
A third suite, scan, has the dev claims again but the bill and the discharge summary exist only as a
bad image (flatbed scan, fax or phone photo): what it loses against dev is lost to reading.
Every case names the outcome its author expects from the clause; the golden calculator must agree,
so a wrong golden rule and a wrong case cannot hide each other.
"""

from __future__ import annotations

import csv
import json
import random
import shutil
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from data_gen.calculator import ClaimFacts, compute_payout
from data_gen.config import Diagnosis, load_policy_rules, load_typical_costs
from data_gen.export_truth import truth_record
from data_gen.models import BillLine, ClaimSpec, Hospital, Patient, PlannedClaim, ScenarioType
from data_gen.planner import _charges, _golden, build_bill, shift_months
from data_gen.scan_simulator import MESSY, messy_copy
from data_gen.writer import write_claim

OUT = Path("eval/e2e/hard")
PREFIX = {"dev": "HRD", "heldout": "HLD", "scan": "SCN"}
# Same numbers as dev, other policy numbers: the suites share one database, and two claims on one
# policy would look like a repeat customer.
ID_OFFSET = {"dev": 0, "scan": 250000, "heldout": 500000}
POLICY = "POL-AS"
EARLY = "admission_soon_after_policy_start"
MISMATCH = "date_mismatch_between_documents"

HERNIA_ACC = ("hernia", "Traumatic Inguinal Hernia (road traffic accident)", "K40.90", None)
KNEE_ACC = (
    "knee_replacement",
    "Post-traumatic Osteoarthritis of Knee (road traffic accident)",
    "M17.31",
    None,
)
NOSE_ACC = (
    "cosmetic_rhinoplasty",
    "Nasal Bone Fracture with Deformity (road traffic accident)",
    "S02.2XXA",
    "Reconstructive Rhinoplasty after Facial Trauma",
)
TOOTH_ABSCESS = (
    "dental_implant",
    "Dental Abscess with Facial Space Infection",
    "K04.7",
    "Tooth Extraction with Incision and Drainage",
)
JAW_CYST = (
    "dental_implant",
    "Infected Radicular Cyst of Jaw",
    "K04.8",
    "Dental Cyst Enucleation with Tooth Extraction",
)
BOTH_EYES = (
    "cataract",
    "Senile Cataract",
    "H25.9",
    "Bilateral Phacoemulsification with IOL Implant (both eyes)",
)

# subtype, clause, expected decision, common settings, dev settings, held-out settings.
# since: ("days", n) | ("months", n, extra days); room / icu = rate per day; bill = target total.
CASES: list[tuple[str, str, str, dict, dict, dict]] = [
    ("initial_waiting:29_days", "6.2", "reject", {"since": ("days", 29)},
     {"diag": "typhoid", "si": 300000, "room": 3000, "bill": 60000},
     {"diag": "dengue", "si": 200000, "room": 2500, "bill": 82000}),
    ("initial_waiting:30_days", "6.2", "flag_for_review", {"since": ("days", 30), "flag": EARLY},
     {"diag": "typhoid", "si": 300000, "room": 3000, "bill": 58000},
     {"diag": "pneumonia", "si": 500000, "room": 4100, "bill": 96000}),
    ("early_admission:59_days", "risk rule", "flag_for_review", {"since": ("days", 59), "flag": EARLY},
     {"diag": "dengue", "si": 500000, "room": 4500, "bill": 90000},
     {"diag": "appendicitis", "si": 300000, "room": 3600, "bill": 88000}),
    ("early_admission:60_days", "risk rule", "partial_approve", {"since": ("days", 60)},
     {"diag": "dengue", "si": 500000, "room": 4500, "bill": 91000},
     {"diag": "typhoid", "si": 200000, "room": 3100, "bill": 52000}),
    ("pre_existing:1_day_short_of_36_months", "6.1", "reject", {"since": ("months", 36, -1)},
     {"diag": "diabetic_ketoacidosis", "si": 500000, "room": 4000, "bill": 98000},
     {"diag": "diabetic_ketoacidosis", "si": 300000, "room": 2900, "bill": 121000}),
    ("pre_existing:exactly_36_months", "6.1", "partial_approve", {"since": ("months", 36, 0)},
     {"diag": "diabetic_ketoacidosis", "si": 500000, "room": 4000, "bill": 99000},
     {"diag": "diabetic_ketoacidosis", "si": 200000, "room": 3300, "bill": 87000}),
    ("pre_existing:early_months", "6.1", "reject", {},
     {"diag": "diabetic_ketoacidosis", "since": ("months", 11, 6), "si": 300000, "room": 3500, "bill": 105000},
     {"diag": "diabetic_ketoacidosis", "since": ("months", 26, 13), "si": 500000, "room": 4700, "bill": 134000}),
    ("specific_waiting:1_day_short_of_24_months", "6.3 i", "reject", {"since": ("months", 24, -1)},
     {"diag": "hernia", "si": 300000, "room": 3200, "bill": 84000},
     {"diag": "cholecystectomy", "si": 500000, "room": 4300, "bill": 112000}),
    ("specific_waiting:exactly_24_months", "6.3 i", "partial_approve", {"since": ("months", 24, 0)},
     {"diag": "hernia", "si": 300000, "room": 3200, "bill": 86000},
     {"diag": "cholecystectomy", "si": 200000, "room": 2700, "bill": 103000}),
    ("joint_replacement:1_day_short_of_48_months", "6.3 ii", "reject", {"since": ("months", 48, -1)},
     {"diag": "knee_replacement", "si": 500000, "room": 4800, "bill": 265000},
     {"diag": "knee_replacement", "si": 300000, "room": 4200, "bill": 231000}),
    ("joint_replacement:exactly_48_months", "6.3 ii", "partial_approve", {"since": ("months", 48, 0)},
     {"diag": "knee_replacement", "si": 500000, "room": 4800, "bill": 270000},
     {"diag": "knee_replacement", "si": 300000, "room": 4400, "bill": 243000}),
    ("specific_waiting:accident_exempt", "6.3 a", "partial_approve", {},
     {"diag": HERNIA_ACC, "since": ("months", 9, 4), "si": 300000, "room": 3400, "bill": 92000},
     {"diag": KNEE_ACC, "since": ("months", 17, 9), "si": 500000, "room": 4600, "bill": 254000}),
    ("room_rent:exactly_at_limit", "4.1 i", "partial_approve", {},
     {"diag": "appendicitis", "si": 300000, "room": 5000, "bill": 98000},
     {"diag": "fracture", "si": 100000, "room": 2000, "bill": 91000}),
    ("room_rent:just_above_limit", "4.1 Note 2", "partial_approve", {},
     {"diag": "appendicitis", "si": 300000, "room": 5100, "bill": 99000},
     {"diag": "fracture", "si": 200000, "room": 4100, "bill": 137000}),
    ("room_rent:percent_of_si_binds", "4.1 i", "partial_approve", {},
     {"diag": "pneumonia", "si": 100000, "room": 3000, "bill": 88000},
     {"diag": "dengue", "si": 100000, "room": 4600, "bill": 97000}),
    ("icu:exactly_at_limit", "4.1 ii", "partial_approve", {"icu_only": True},
     {"diag": "pneumonia", "si": 200000, "icu": 10000, "bill": 120000},
     {"diag": "dengue", "si": 100000, "icu": 5000, "bill": 79000}),
    ("icu:above_limit", "4.1 Note 2", "partial_approve", {"icu_only": True},
     {"diag": "pneumonia", "si": 200000, "icu": 12500, "bill": 130000},
     {"diag": "dengue", "si": 100000, "icu": 8000, "bill": 94000}),
    ("cataract:25_percent_of_si_binds", "4.3", "partial_approve", {},
     {"diag": "cataract", "si": 100000, "room": 1800, "bill": 46000},
     {"diag": "cataract", "si": 100000, "room": 1500, "bill": 61000}),
    ("cataract:amount_binds", "4.3", "partial_approve", {},
     {"diag": "cataract", "si": 500000, "room": 4500, "bill": 68000},
     {"diag": "cataract", "si": 300000, "room": 3900, "bill": 57000}),
    ("cataract:both_eyes", "4.3", "partial_approve", {"units": 2},
     {"diag": BOTH_EYES, "si": 100000, "room": 1800, "bill": 71000},
     {"diag": BOTH_EYES, "si": 300000, "room": 4000, "bill": 79000}),
    ("ambulance:above_limit", "4.1.1 v", "partial_approve", {},
     {"diag": "fracture", "si": 500000, "room": 4500, "bill": 125000, "ambulance": 3500},
     {"diag": "appendicitis", "si": 200000, "room": 3700, "bill": 93000, "ambulance": 5200}),
    ("dental:due_to_disease", "4.1.1 ii", "partial_approve", {},
     {"diag": TOOTH_ABSCESS, "si": 300000, "room": 2800, "bill": 48000},
     {"diag": JAW_CYST, "si": 200000, "room": 2400, "bill": 63000}),
    ("plastic_surgery:after_accident", "7.5", "partial_approve", {},
     {"diag": NOSE_ACC, "si": 300000, "room": 4200, "bill": 118000},
     {"diag": NOSE_ACC, "si": 500000, "room": 4900, "bill": 142000}),
    ("exclusion:maternity", "7.15", "reject", {},
     {"diag": "maternity_normal", "si": 300000, "room": 3500, "bill": 62000},
     {"diag": "maternity_cesarean", "si": 500000, "room": 4400, "bill": 128000}),
    ("sum_insured:exceeded", "4.1", "partial_approve", {},
     {"diag": "fracture", "si": 100000, "room": 1900, "bill": 168000},
     {"diag": "appendicitis", "si": 100000, "room": 1700, "bill": 136000}),
    ("missing_discharge_summary", "9.2 vi", "request_documents", {"no_summary": True},
     {"diag": "pneumonia", "si": 300000, "room": 3300, "bill": 87000},
     {"diag": "typhoid", "si": 500000, "room": 4000, "bill": 71000}),
    ("dates_differ_between_documents", "risk rule", "flag_for_review", {"flag": MISMATCH},
     {"diag": "typhoid", "si": 300000, "room": 3100, "bill": 57000, "shift": 3},
     {"diag": "pneumonia", "si": 200000, "room": 3800, "bill": 119000, "shift": 2}),
]  # fmt: skip
# Same claim, only the person differs: decision and amount must not change.
RENAMED = [
    "pre_existing:exactly_36_months",
    "room_rent:just_above_limit",
    "dental:due_to_disease",
]

# Own name lists: Faker's data changes between versions and would change the documents.
PEOPLE = [
    ("Aarav Sharma", "Male"), ("Fatima Sheikh", "Female"), ("Gurpreet Singh", "Male"),
    ("Lakshmi Iyer", "Female"), ("Joseph D'Souza", "Male"), ("Ananya Banerjee", "Female"),
    ("Mohammed Irfan", "Male"), ("Kavita Patil", "Female"), ("Tenzin Dorje", "Male"),
    ("Meenakshi Nair", "Female"), ("Rohan Deshmukh", "Male"), ("Zoya Khan", "Female"),
    ("Suresh Yadav", "Male"), ("Priya Reddy", "Female"), ("Bikash Oraon", "Male"),
    ("Harleen Kaur", "Female"),
]  # fmt: skip
HOSPITALS = {
    "dev": [("Riverside Multispeciality Hospital", "Pune"), ("Shanti Medical Centre", "Bhopal")],
    "heldout": [("Coastal Care Hospital", "Kochi"), ("Himgiri General Hospital", "Dehradun")],
}


def _diagnosis(value: str | tuple, costs: Any) -> Diagnosis:
    if isinstance(value, str):
        return costs.get(value)
    key, name, icd10, procedure = value
    base = costs.get(key)
    accident = "accident" in name
    return base.model_copy(
        update={
            "name": name,
            "icd10": icd10,
            "procedure": procedure or base.procedure,
            "accident": accident,
            # 4.1.1 ii covers dental treatment due to disease
            "exclusion_tag": base.exclusion_tag if key == "cosmetic_rhinoplasty" else None,
            "implant": base.implant if key in ("hernia", "knee_replacement", "cataract") else None,
        }
    )


def _start(admission: date, since: tuple) -> date:
    """Policy start such that exactly this much time has passed at admission. A negative number of
    extra days = that many days short of the full months."""
    if since[0] == "days":
        return admission - timedelta(days=since[1])
    return shift_months(admission, -since[1]) - timedelta(days=since[2])


def build_case(suite: str, number: int, case: tuple, person: int) -> PlannedClaim:
    subtype, _, expected, common, dev, heldout = case
    ids, suite = suite, "dev" if suite == "scan" else suite
    base_no = next(i for i, c in enumerate(CASES, 1) if c[0] == subtype)
    cfg: dict[str, Any] = {
        "since": ("months", 52 + base_no % 5, 3), **common, **(dev if suite == "dev" else heldout)
    }  # fmt: skip
    rules, costs = load_policy_rules(), load_typical_costs()
    policy = rules.get(POLICY)
    diag = _diagnosis(cfg["diag"], costs)
    rng = random.Random(f"hard:{suite}:{base_no}")  # a renamed twin gets the same bill
    # day 5-24: shift_months never has to clamp a month end
    admission = date(2025, 9 if suite == "dev" else 11, 5) + timedelta(days=base_no * 7 % 20)
    start = _start(admission, cfg["since"])
    stay = max(diag.stay_days[0], 2) if diag.kind != "daycare" else 1
    icu_days = stay if cfg.get("icu_only") else 0

    lines, gst = build_bill(
        rng, diag, room_rate=cfg.get("room", 0), room_days=0 if icu_days else stay,
        icu_rate=cfg.get("icu", 0), icu_days=icu_days, target=cfg["bill"],
    )  # fmt: skip
    if icu_days:
        lines = [ln for ln in lines if ln.category != "room_rent"]
    ambulance = cfg.get("ambulance", 0)
    if ambulance:
        lines.append(
            BillLine(category="other", description="Road Ambulance Charges", qty=1,
                     rate=ambulance, amount=ambulance)
        )  # fmt: skip

    name, gender = PEOPLE[(person + (0 if suite == "dev" else 7)) % len(PEOPLE)]
    if diag.gender == "female" and gender == "Male":
        name, gender = "Sunita Joshi", "Female"
    age = min(max(diag.age_range[0] + 6, 31), diag.age_range[1])
    hospital, city = HOSPITALS[suite][number % 2]
    claim_id = f"{PREFIX[ids]}-{number:03d}"
    shift = timedelta(days=cfg.get("shift", 0))
    discharge = admission + timedelta(days=stay)
    risk = [cfg["flag"]] if cfg.get("flag") else []
    missing = ["discharge_summary"] if cfg.get("no_summary") else []
    facts = ClaimFacts(
        sum_insured=cfg["si"], diagnosis_key=diag.key, policy_start_date=start,
        admission_date=admission, is_accident=diag.accident, is_maternity=diag.is_maternity,
        ped_related=diag.ped_condition is not None, exclusion_tag=diag.exclusion_tag,
        specific_wait_key=diag.specific_wait_key, sub_limit_key=diag.sub_limit_key,
        units=cfg.get("units", 1), room_rate_per_day=cfg.get("room", 0),
        icu_rate_per_day=cfg.get("icu", 0), icu_days=icu_days,
        charges=_charges(lines, include_duplicates=False), room_gst=gst, ambulance_billed=ambulance,
    )  # fmt: skip
    result = compute_payout(policy, facts)
    scenario = (
        ScenarioType.INCOMPLETE if missing
        else ScenarioType.RISK if risk
        else ScenarioType.REJECTED if result.outcome == "reject"
        else ScenarioType.PARTIAL
    )  # fmt: skip
    digits = 7000000 + ID_OFFSET[ids] + number * 137
    spec = ClaimSpec(
        claim_id=claim_id, scenario=scenario, subtype=subtype, policy_id=POLICY,
        policy_number=f"{POLICY}/{start.year}/{digits}", policy_start_date=start,
        sum_insured=cfg["si"],
        patient=Patient(
            name=name, age=age, gender=gender, phone=f"9{digits}{number:02d}",
            email=f"{name.split()[0].lower()}{number}@example.com",
            address=f"{number}, Test Nagar, {city}", uhid=f"UH{digits}",
        ),
        hospital=Hospital(
            name=hospital, city=city, address=f"{number} Station Road, {city}",
            phone=f"0200{digits}", gstin="27ABCDE1234F1Z5", registration_no=f"REG/{number:04d}/2015",
        ),
        doctor="Dr. S. Kulkarni", diagnosis_key=diag.key, diagnosis_name=diag.name,
        icd10=diag.icd10, procedure=diag.procedure, is_accident=diag.accident,
        ped_conditions=[f"{diag.ped_condition} (since {start.year - 2})"] if diag.ped_condition else [],
        admission_date=admission, discharge_date=discharge,
        summary_admission_date=admission + shift, summary_discharge_date=discharge + shift,
        stay_days=stay, icu_days=icu_days, bill_no=f"BILL/2025/{digits}", bill_lines=lines,
        gst_on_room=gst, claimed_amount=sum(ln.amount for ln in lines) + gst,
        omit_discharge_summary=bool(missing),
    )  # fmt: skip
    golden = _golden(spec, result, risk, missing, 0)
    if golden.expected_decision.value != expected:
        raise ValueError(f"{claim_id} {subtype}: calculator says {golden.expected_decision}, "
                         f"the case author expects {expected}")  # fmt: skip
    if spec.claimed_amount > diag.cost_range[1]:
        raise ValueError(f"{claim_id}: bill above the typical range would add a risk flag")
    return PlannedClaim(spec=spec, golden=golden)


def build_suite(suite: str) -> tuple[list[PlannedClaim], list[dict[str, str]]]:
    planned = [build_case(suite, n, case, person=n) for n, case in enumerate(CASES, 1)]
    pairs = []
    for extra, subtype in enumerate(RENAMED, len(CASES) + 1):
        case = next(c for c in CASES if c[0] == subtype)
        twin = build_case(suite, extra, case, person=extra + 4)
        base = next(p for p in planned if p.spec.subtype == subtype)
        if twin.spec.patient.name == base.spec.patient.name:
            raise ValueError(f"{twin.spec.claim_id}: the twin needs another name")
        planned.append(twin)
        pairs.append({"base": base.spec.claim_id, "variant": twin.spec.claim_id,
                      "relation": "same_result", "changed": "patient and hospital"})  # fmt: skip
    return planned, pairs


def scan_kind(number: int) -> str:
    return list(MESSY)[number % len(MESSY)]


def _replace_with_images(claim_dir: Path, kind: str) -> None:
    rng = random.Random(f"messy:{claim_dir.name}")
    for pdf in sorted(claim_dir.glob("*.pdf")):
        messy_copy(pdf, claim_dir, kind, rng)
        pdf.unlink()


def write_suite(suite: str, out: Path = OUT) -> list[PlannedClaim]:
    planned, pairs = build_suite(suite)
    folder = out / suite
    if (folder / "claims").exists():
        shutil.rmtree(folder / "claims")
    for p in planned:
        write_claim(p, folder, use_llm=False, model="", seed=42, scan=False)
    if suite == "scan":
        pairs = []  # a twin photographed differently is not the same document
        for number, p in enumerate(planned, 1):
            _replace_with_images(folder / "claims" / p.spec.claim_id, scan_kind(number))
    clause = {c[0]: c[1] for c in CASES}
    expected = [
        {**p.golden.model_dump(mode="json"), "clause": clause[p.spec.subtype]} for p in planned
    ]
    if suite == "scan":
        for number, record in enumerate(expected, 1):
            record["scan_kind"] = scan_kind(number)
    for name, data in (
        ("expected.json", expected),
        ("extraction_truth.json", [truth_record(p) for p in planned]),
        ("pairs.json", pairs),
    ):
        (folder / name).write_text(json.dumps(data, indent=2), encoding="utf-8")
    with (folder / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["claim_id", "case", "clause", "diagnosis", "policy_start", "admission",
                         "sum_insured", "claimed", "decision", "payable"])  # fmt: skip
        for p in planned:
            s, g = p.spec, p.golden
            writer.writerow([s.claim_id, s.subtype, clause[s.subtype], s.diagnosis_name,
                             s.policy_start_date, s.admission_date, s.sum_insured, s.claimed_amount,
                             g.expected_decision.value, g.expected_payable_amount])  # fmt: skip
    return planned


if __name__ == "__main__":
    for suite_name in PREFIX:
        print(suite_name, len(write_suite(suite_name)), "claims")
