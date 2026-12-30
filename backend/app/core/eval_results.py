"""Read-only access to the evaluation results the two runners write under `eval/<kind>/results/`.

Only `report.md` and the small summary JSON files are exposed (never `runs.jsonl`, which holds the
full agent state). A result is addressed by `<kind>:<folder>`; both parts are validated against a
strict pattern AND the resolved path has to stay inside the results folder, so no id can reach
another file."""

import json
import re
from datetime import datetime
from math import sqrt
from pathlib import Path
from typing import Any

KINDS = ("rag", "e2e")
FOLDER_RE = re.compile(r"^\d{8}-\d{6}_[A-Za-z0-9_.+-]{1,100}$")
MAX_REPORT_BYTES = 2 * 1024 * 1024
HEADLINE_E2E = (
    "decision_accuracy",
    "amount_within_tolerance",
    "adversarial_pass_rate",
    "error_rate",
    "cost_per_claim_usd",
    "latency_p95_s",
)


# What the summary shows, in reading order: (suite, configuration).
OVERVIEW = (
    ("golden", "synthetic_wording"),
    ("golden", "default"),
    ("hard", "default"),
    ("heldout", "default"),
    ("hard_scan", "default"),
)
SETTLING = ("approve", "partial_approve", "reject")
AUTOMATION_REPORT = "automation_report.md"


class EvalNotFoundError(LookupError):
    pass


def _results_dir(eval_dir: Path, kind: str) -> Path:
    return eval_dir / kind / "results"


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _created(folder: str) -> datetime | None:
    try:
        return datetime.strptime(folder[:15], "%Y%m%d-%H%M%S")
    except ValueError:
        return None


def _headline(kind: str, folder: Path) -> dict[str, Any]:
    """A handful of numbers for the list, whatever the runner wrote."""
    if kind == "e2e":
        metrics = (_json(folder / "metrics.json") or {}).get("all") or {}
        out = {k: metrics.get(k) for k in HEADLINE_E2E if k in metrics}
        out["claims"] = metrics.get("claims")
        return out
    summary = _json(folder / "summary.json") or {}
    first = next(iter((summary.get("configs") or {}).values()), {})
    metrics = first.get("metrics") or {}
    return {
        k: metrics.get(k)
        for k in ("hit_at_3", "mrr", "faithfulness", "citation_ok")
        if k in metrics
    }


def _suite(folder: Path) -> str:
    """Runs from before the suites existed carry no name: they were all golden runs."""
    return (_json(folder / "meta.json") or {}).get("suite") or "golden"


def list_eval_runs(eval_dir: Path, limit: int = 200) -> list[dict[str, Any]]:
    runs: list[dict[str, Any]] = []
    for kind in KINDS:
        base = _results_dir(eval_dir, kind)
        if not base.is_dir():
            continue
        for folder in base.iterdir():
            if not folder.is_dir() or not FOLDER_RE.match(folder.name):
                continue
            created = _created(folder.name)
            runs.append(
                {
                    "id": f"{kind}:{folder.name}",
                    "kind": kind,
                    "suite": _suite(folder) if kind == "e2e" else None,
                    "name": folder.name.split("_", 1)[1],
                    "created_at": created.isoformat() if created else None,
                    "has_report": (folder / "report.md").is_file(),
                    "headline": _headline(kind, folder),
                }
            )
    runs.sort(key=lambda r: r["created_at"] or "", reverse=True)
    return runs[:limit]


def read_eval_run(eval_dir: Path, eval_id: str) -> dict[str, Any]:
    kind, _, folder_name = eval_id.partition(":")
    if kind not in KINDS or not FOLDER_RE.match(folder_name):
        raise EvalNotFoundError(eval_id)
    base = _results_dir(eval_dir, kind).resolve()
    folder = (base / folder_name).resolve()
    if not folder.is_relative_to(base) or not folder.is_dir():
        raise EvalNotFoundError(eval_id)
    report = folder / "report.md"
    text = ""
    if report.is_file():
        text = report.read_bytes()[:MAX_REPORT_BYTES].decode("utf-8", errors="replace")
    created = _created(folder_name)
    return {
        "id": eval_id,
        "kind": kind,
        "suite": _suite(folder) if kind == "e2e" else None,
        "name": folder_name.split("_", 1)[1],
        "created_at": created.isoformat() if created else None,
        "report_md": text,
        "headline": _headline(kind, folder),
        "config": _json(folder / "config.json") if kind == "e2e" else None,
    }


def _interval(hits: int, n: int) -> list[float] | None:
    """95% Wilson interval, as in `eval/stats.py` (the app image does not ship that package)."""
    if n == 0:
        return None
    z = 1.96
    p, d = hits / n, 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, centre - half), min(1.0, centre + half)]


def _count(hits: int, n: int) -> dict[str, Any]:
    return {"hits": hits, "n": n, "ci": _interval(hits, n)}


def _silent(score: dict[str, Any]) -> bool:
    """Wrong decision or amount, and nobody was asked. Counted here from the scores because runs
    from before this metric existed do not have it in their metrics."""
    return score.get("predicted_decision") in SETTLING and not (
        score.get("decision_correct") and score.get("amount_ok") is not False
    )


def _tally(scores: list[dict[str, Any]]) -> dict[str, Any]:
    amounts = [s for s in scores if s.get("amount_ok") is not None]
    return {
        "decisions": _count(sum(bool(s.get("decision_correct")) for s in scores), len(scores)),
        "amounts": _count(sum(bool(s["amount_ok"]) for s in amounts), len(amounts)),
        "silent_errors": _count(sum(_silent(s) for s in scores), len(scores)),
        "to_human": sum(
            s.get("predicted_decision") in ("flag_for_review", "request_documents") for s in scores
        ),
    }


def _groups(scores: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    names = sorted({str(s[key]) for s in scores if s.get(key)})
    return {name: _tally([s for s in scores if s.get(key) == name]) for name in names}


def _overview_row(suite: str, config: str, folders: list[Path]) -> dict[str, Any] | None:
    """The newest FULL run of a suite. Runs on a few claims (`--claims`, `--limit`) check one fix
    and would look like a result for the whole suite, so only the largest size counts."""
    loaded = [(f, _json(f / "scores.json") or []) for f in folders]
    size = max((len(scores) for _, scores in loaded), default=0)
    if size == 0:
        return None
    full = sorted((item for item in loaded if len(item[1]) == size), key=lambda i: i[0].name)
    folder, scores = full[-1]
    meta = _json(folder / "meta.json") or {}
    metrics = (_json(folder / "metrics.json") or {}).get("all") or {}
    pairs = _json(folder / "pairs.json") or []
    created = _created(folder.name)
    # An earlier run is only comparable when it answered the same questions.
    dataset = meta.get("dataset_sha256")
    first = next(
        (
            item
            for item in full[:-1]
            if dataset and (_json(item[0] / "meta.json") or {}).get("dataset_sha256") == dataset
        ),
        None,
    )
    return {
        "id": f"e2e:{folder.name}",
        "suite": suite,
        "config": config,
        "created_at": created.isoformat() if created else None,
        "claims": size,
        **_tally(scores),
        "failed_runs": sum(not s.get("ok_run", True) for s in scores),
        "adversarial": (
            _count(round(rate * n), n)
            if (n := metrics.get("adversarial_n"))
            and (rate := metrics.get("adversarial_pass_rate")) is not None
            else None
        ),
        "cost_per_claim_usd": metrics.get("cost_per_claim_usd"),
        "heldout_run": meta.get("heldout_run"),
        "twins": (
            {"consistent": sum(bool(p.get("consistent")) for p in pairs), "n": len(pairs)}
            if pairs
            else None
        ),
        "by_policy": _groups(scores, "policy_id"),
        "by_document_quality": _groups(scores, "scan_kind"),
        "first_run": (
            {"id": f"e2e:{first[0].name}", **_tally(first[1])} if first is not None else None
        ),
    }


def eval_overview(eval_dir: Path) -> dict[str, Any]:
    """Where the system stands: one row per suite, plus the automation-vs-risk report."""
    base = _results_dir(eval_dir, "e2e")
    found: dict[tuple[str, str], list[Path]] = {}
    for folder in base.iterdir() if base.is_dir() else ():
        if not folder.is_dir() or not FOLDER_RE.match(folder.name):
            continue
        suite = _suite(folder)
        config = folder.name.split("_", 1)[1]
        if suite != "golden":
            config = config.removeprefix(f"{suite}_")
        found.setdefault((suite, config), []).append(folder)
    rows = [
        _overview_row(suite, config, found.get((suite, config), [])) for suite, config in OVERVIEW
    ]
    try:
        automation = (eval_dir / "e2e" / AUTOMATION_REPORT).read_text(encoding="utf-8")
    except OSError:
        automation = None
    return {"suites": [r for r in rows if r is not None], "automation_md": automation}
