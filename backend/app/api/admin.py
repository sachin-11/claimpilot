"""Admin only: audit-log search, LLM spend and user management."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.feedback import Review, summarize
from app.auth.deps import CurrentUser, require_admin
from app.core.db import get_session
from app.core.eval_results import EvalNotFoundError, eval_overview, list_eval_runs, read_eval_run
from app.models import (
    ActorType,
    AuditLog,
    Claim,
    ClaimApproval,
    ClaimDecision,
    ClaimStatus,
    User,
    UserRole,
)
from app.observability.usage import IST, read_runs, read_spend, today
from app.repositories.audit import AuditLogRepository

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


class AuditLogOut(BaseModel):
    id: UUID
    created_at: datetime
    actor_type: str
    actor_id: str | None
    actor_email: str | None = None  # resolved for actor_type=user (actor_id is the user's UUID)
    action: str
    entity_type: str
    entity_id: str
    details: dict[str, Any]
    request_id: str | None


def _as_uuid(value: str | None) -> UUID | None:
    try:
        return UUID(value) if value else None
    except ValueError:
        return None


@router.get("/audit-logs")
async def audit_logs(
    entity_type: str | None = None,
    entity_id: str | None = None,
    actor_id: str | None = None,
    action: str | None = None,
    since: datetime | None = Query(None, description="created_at >= (ISO 8601)"),
    until: datetime | None = Query(None, description="created_at < (ISO 8601)"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    conditions = []
    if entity_type:
        conditions.append(AuditLog.entity_type == entity_type)
    if entity_id:
        conditions.append(AuditLog.entity_id == entity_id)
    if actor_id:
        conditions.append(AuditLog.actor_id == actor_id)
    if action:
        conditions.append(AuditLog.action == action)
    if since:
        conditions.append(AuditLog.created_at >= since)
    if until:
        conditions.append(AuditLog.created_at < until)
    total = (
        await session.execute(select(func.count()).select_from(AuditLog).where(*conditions))
    ).scalar_one()
    rows = (
        (
            await session.execute(
                select(AuditLog)
                .where(*conditions)
                .order_by(AuditLog.created_at.desc(), AuditLog.id)
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    user_ids = {
        uid
        for r in rows
        if r.actor_type == ActorType.USER and (uid := _as_uuid(r.actor_id)) is not None
    }
    emails: dict[str, str] = {}
    if user_ids:
        found = await session.execute(select(User.id, User.email).where(User.id.in_(user_ids)))
        emails = {str(uid): email for uid, email in found.all()}
    return {
        "total": total,
        "items": [
            AuditLogOut(
                id=r.id,
                created_at=r.created_at,
                actor_type=r.actor_type.value,
                actor_id=r.actor_id,
                actor_email=emails.get(str(_as_uuid(r.actor_id)))
                if r.actor_type == ActorType.USER
                else None,
                action=r.action,
                entity_type=r.entity_type,
                entity_id=r.entity_id,
                details=dict(r.details or {}),
                request_id=r.request_id,
            )
            for r in rows
        ],
    }


@router.get("/usage")
async def usage(request: Request, days: int = Query(7, ge=1, le=10)) -> dict[str, Any]:
    """Estimated LLM spend (INR) today against the daily budget, and the last few days."""
    settings = request.app.state.settings
    redis = request.app.state.redis
    now = datetime.now(IST)
    history = [
        await read_spend(redis, today(now - timedelta(days=offset))) for offset in range(days)
    ]
    current = history[0]
    budget = settings.daily_llm_budget_inr
    return {
        "currency": "INR",
        "usd_inr_rate": settings.usd_inr_rate,
        "today": {
            **current,
            "budget_inr": budget,
            "remaining_inr": round(max(budget - current["inr"], 0), 4) if budget > 0 else None,
            "budget_used_percent": round(100 * current["inr"] / budget, 1) if budget > 0 else None,
        },
        "history": [
            {k: h[k] for k in ("day", "inr", "calls", "tokens_in", "tokens_out")} for h in history
        ],
        "note": "estimates from list prices (app/observability/pricing.yaml), not a bill",
    }


class UserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    role: str
    is_active: bool


def _user(u: User) -> UserOut:
    return UserOut(
        id=u.id, email=u.email, full_name=u.full_name, role=u.role.value, is_active=u.is_active
    )


class UserCreate(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=12, max_length=128)
    role: UserRole = UserRole.OFFICER


class UserUpdate(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None


@router.get("/users")
async def list_users(session: AsyncSession = Depends(get_session)) -> list[UserOut]:
    rows = (await session.execute(select(User).order_by(User.email))).scalars().all()
    return [_user(u) for u in rows]


@router.post("/users", status_code=201)
async def create_user(
    body: UserCreate,
    request: Request,
    admin: CurrentUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    user = User(
        email=body.email.lower(),
        full_name=body.full_name,
        role=body.role,
        password_hash=bcrypt.hashpw(body.password.encode()[:72], bcrypt.gensalt()).decode(),
    )
    session.add(user)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(409, "a user with this e-mail already exists") from exc
    await AuditLogRepository(session).log(
        actor_type=ActorType.USER,
        actor_id=str(admin.id),
        action="user_created",
        entity_type="user",
        entity_id=user.id,
        details={"role": user.role.value},
        request_id=getattr(request.state, "request_id", None),
    )
    await session.commit()
    return _user(user)


@router.patch("/users/{user_id}")
async def update_user(
    user_id: UUID,
    body: UserUpdate,
    request: Request,
    admin: CurrentUser = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
) -> UserOut:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(404, "user not found")
    if user.id == admin.id and (body.is_active is False or body.role == UserRole.OFFICER):
        raise HTTPException(409, "you cannot disable or demote your own account")
    changes: dict[str, Any] = {}
    if body.role is not None and body.role != user.role:
        user.role = body.role
        changes["role"] = body.role.value
    if body.is_active is not None and body.is_active != user.is_active:
        user.is_active = body.is_active
        changes["is_active"] = body.is_active
    if changes:
        await AuditLogRepository(session).log(
            actor_type=ActorType.USER,
            actor_id=str(admin.id),
            action="user_updated",
            entity_type="user",
            entity_id=user.id,
            details=changes,
            request_id=getattr(request.state, "request_id", None),
        )
    await session.commit()
    return _user(user)


# ------------------------------------------------------------------ evaluation results


@router.get("/evals")
async def evals(request: Request) -> list[dict[str, Any]]:
    """The RAG and end-to-end evaluation runs found on disk, newest first."""
    return list_eval_runs(request.app.state.settings.eval_dir)


# Declared before /evals/{eval_id}, which would otherwise take "overview" for an id.
@router.get("/evals/overview")
async def evals_overview(request: Request) -> dict[str, Any]:
    """The newest full run of every suite and the automation-vs-risk report."""
    return eval_overview(request.app.state.settings.eval_dir)


@router.get("/evals/{eval_id}")
async def eval_run(eval_id: str, request: Request) -> dict[str, Any]:
    """One run (`<kind>:<folder>`, from the list): its report.md and headline numbers."""
    try:
        return read_eval_run(request.app.state.settings.eval_dir, eval_id)
    except EvalNotFoundError as exc:
        raise HTTPException(404, "evaluation run not found") from exc


# ------------------------------------------------------------------ dashboard numbers

FALLBACK_PROVIDERS = frozenset({"groq"})


@router.get("/metrics/summary")
async def metrics_summary(
    request: Request, session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    """What the admin dashboard shows: today's spend against the budget, how often the fallback
    model answered, agent runs by outcome today and the claims by status. Spend and runs are counted
    by the API and the worker into Redis, so this is the same number whichever process asks."""
    settings = request.app.state.settings
    redis = request.app.state.redis
    day = today()
    spend = await read_spend(redis, day)
    runs = await read_runs(redis, day)
    by_provider = spend["calls_by_provider"]
    total_calls = sum(by_provider.values())
    fallback_calls = sum(n for p, n in by_provider.items() if p in FALLBACK_PROVIDERS)
    budget = settings.daily_llm_budget_inr
    claim_rows = (
        await session.execute(select(Claim.status, func.count()).group_by(Claim.status))
    ).all()
    by_status = {status.value: 0 for status in ClaimStatus}
    by_status.update({status.value: count for status, count in claim_rows})
    return {
        "day": day,
        "spend_inr": spend["inr"],
        "budget_inr": budget,
        "budget_used_percent": round(100 * spend["inr"] / budget, 1) if budget > 0 else None,
        "llm_calls": total_calls,
        "calls_by_provider": by_provider,
        "fallback_calls": fallback_calls,
        "fallback_rate": round(fallback_calls / total_calls, 4) if total_calls else None,
        "runs_today": runs,
        "claims_by_status": by_status,
    }


# ------------------------------------------------------------------ reviewer feedback


@router.get("/feedback")
async def feedback(
    days: int = Query(30, ge=1, le=365), session: AsyncSession = Depends(get_session)
) -> dict[str, Any]:
    """How often the human reviewer agreed with the agents' draft over the last `days` days, broken
    down by draft decision, deduction rule and risk flag, with the latest disagreements. In
    production this is the ground truth the golden set only approximates."""
    since = datetime.now(UTC) - timedelta(days=days)
    rows = (
        await session.execute(
            select(ClaimApproval, ClaimDecision, Claim.claim_number, Claim.claimed_amount)
            .join(ClaimDecision, ClaimDecision.id == ClaimApproval.decision_id)
            .join(Claim, Claim.id == ClaimApproval.claim_id)
            .where(ClaimApproval.created_at >= since)
            .order_by(ClaimApproval.created_at)
        )
    ).all()
    reviews = [
        Review(
            claim_number=claim_number,
            run_id=decision.agent_run_id,
            draft=decision.decision.value,
            draft_amount=decision.payable_amount,
            claimed_amount=claimed,
            action=approval.action.value,
            final_amount=approval.final_amount,
            reviewed_at=approval.created_at,
            comment=approval.comment,
            deduction_rules=tuple(
                str(d.get("clause")) for d in decision.deductions or [] if d.get("clause")
            ),
            risk_flags=tuple(str(f) for f in decision.risk_flags or []),
        )
        for approval, decision, claim_number, claimed in rows
    ]
    return {"days": days, **summarize(reviews)}
