"""Service layer for Modules 1 & 15: Role-Scoped Dashboard, Outcomes & Reporting."""

import csv
import io
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Dict, List, Optional
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ResourceNotFoundError
from app.modules.approval.models import ApprovalRequest
from app.modules.commercial.models import CommercialSnapshot
from app.modules.iam.rbac import Permission, has_permission
from app.modules.knowledge.models import KnowledgeItem
from app.modules.matching.models import CapabilityMatch
from app.modules.proposal.validator import escape_spreadsheet_cell
from app.modules.reporting.analytics import TenderOutcomeSample, compute_history_kpis
from app.modules.reporting.schemas import (
    DashboardOverviewResponse,
    PendingApprovalItem,
    TenderHistoryItem,
    TenderHistoryKPIResponse,
    TenderHistoryResponse,
    TenderOutcomeRequest,
    UpcomingDeadlineItem,
)
from app.modules.tenders.models import Tender
from app.modules.tenders.state_machine import TenderStatus, validate_transition
from app.ports.auth import AuthenticatedUser

TERMINAL_STATUSES = {"WON", "LOST", "NO_BID", "CANCELLED"}


class ReportingService:
    """Computes role-scoped dashboard metrics, records outcomes, and exports history reports."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_dashboard_overview(
        self, current_user: AuthenticatedUser
    ) -> DashboardOverviewResponse:
        tenders = list((await self._db.execute(select(Tender))).scalars().all())
        tender_map = {t.id: t for t in tenders}

        by_stage: Dict[str, int] = {}
        active_tenders: List[Tender] = []
        now = datetime.now(timezone.utc)
        seven_days = now + timedelta(days=7)
        deadlines: List[UpcomingDeadlineItem] = []

        for t in tenders:
            by_stage[t.status] = by_stage.get(t.status, 0) + 1
            if t.status not in TERMINAL_STATUSES:
                active_tenders.append(t)
                if t.submission_deadline and now <= t.submission_deadline <= seven_days:
                    hrs = int((t.submission_deadline - now).total_seconds() // 3600)
                    deadlines.append(
                        UpcomingDeadlineItem(
                            tender_id=t.id,
                            tender_code=t.tender_code,
                            title=t.title,
                            submission_deadline=t.submission_deadline,
                            hours_remaining=max(0, hrs),
                            status=t.status,
                        )
                    )
        deadlines.sort(key=lambda d: d.hours_remaining)

        pending_approvals_all = list(
            (
                await self._db.execute(
                    select(ApprovalRequest).where(ApprovalRequest.status == "PENDING")
                )
            )
            .scalars()
            .all()
        )
        user_roles = set(current_user.roles)
        pending_for_me = [
            PendingApprovalItem(
                approval_id=a.id,
                tender_id=a.tender_id,
                tender_code=tender_map[a.tender_id].tender_code
                if a.tender_id in tender_map
                else "",
                stage=a.stage,
                assigned_role=a.assigned_role,
            )
            for a in pending_approvals_all
            if a.assigned_role in user_roles or "ADMIN" in user_roles
        ]

        missing_evidence_count = (
            await self._db.execute(
                select(func.count())
                .select_from(CapabilityMatch)
                .where(CapabilityMatch.match_level == "MISSING_EVIDENCE")
            )
        ).scalar_one()

        cert_cutoff = date.today() + timedelta(days=60)
        expiring_certs_count = (
            await self._db.execute(
                select(func.count())
                .select_from(KnowledgeItem)
                .where(
                    KnowledgeItem.status == "ACTIVE",
                    KnowledgeItem.valid_until.is_not(None),
                    KnowledgeItem.valid_until <= cert_cutoff,
                )
            )
        ).scalar_one()

        kpis = compute_history_kpis(
            TenderOutcomeSample(status=t.status, outcome=t.outcome) for t in tenders
        )

        # Commercial aggregate visibility check (never expose to Tech Reviewer / Delivery PM)
        pipeline_total_str: Optional[str] = None
        if has_permission(current_user.roles, Permission.COMMERCIAL_SUMMARY_READ):
            total_val = Decimal("0.00")
            for t in active_tenders:
                snap = (
                    await self._db.execute(
                        select(CommercialSnapshot)
                        .where(CommercialSnapshot.tender_id == t.id)
                        .order_by(CommercialSnapshot.version_no.desc())
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if snap:
                    total_val += Decimal(str(snap.total_bid_value))
            pipeline_total_str = f"{total_val:.2f}"

        return DashboardOverviewResponse(
            active_tenders_count=len(active_tenders),
            tenders_by_stage=by_stage,
            upcoming_deadlines_7d=deadlines,
            pending_approvals_for_me=pending_for_me,
            missing_evidence_count=int(missing_evidence_count),
            expiring_certs_60d_count=int(expiring_certs_count),
            win_rate_pct=kpis.win_rate_pct,
            pipeline_bid_total=pipeline_total_str,
        )

    async def record_outcome(
        self, tender_id: UUID, payload: TenderOutcomeRequest, user_id: UUID
    ) -> Tender:
        tender = (
            await self._db.execute(select(Tender).where(Tender.id == tender_id))
        ).scalar_one_or_none()
        if not tender:
            raise ResourceNotFoundError("Tender", tender_id)

        target_status = TenderStatus(payload.outcome.value)
        validate_transition(TenderStatus(tender.status), target_status)
        tender.status = target_status.value
        tender.outcome = payload.outcome.value
        tender.outcome_notes = payload.outcome_notes.strip()

        if payload.promote_lesson_to_knowledge and payload.outcome_notes.strip():
            self._db.add(
                KnowledgeItem(
                    item_type="BOILERPLATE",
                    title=(payload.lesson_title or f"Lessons Learned: {tender.tender_code}")[:255],
                    summary=payload.outcome_notes.strip(),
                    domain_tags=[tender.client_sector] if tender.client_sector else [],
                    tech_tags=[],
                    metadata_json={
                        "source_tender_code": tender.tender_code,
                        "outcome": payload.outcome.value,
                    },
                    is_referenceable=False,
                    status="ACTIVE",
                    created_by=user_id,
                )
            )

        await self._db.flush()
        await self._db.refresh(tender)
        return tender

    async def get_tender_history(
        self,
        *,
        client: Optional[str] = None,
        outcome: Optional[str] = None,
        status: Optional[str] = None,
    ) -> TenderHistoryResponse:
        conditions = []
        if client:
            conditions.append(Tender.client_name.ilike(f"%{client.strip()}%"))
        if outcome:
            conditions.append(Tender.outcome == outcome.upper())
        if status:
            conditions.append(Tender.status == status.upper())

        where_clause = and_(*conditions) if conditions else True
        rows = list(
            (
                await self._db.execute(
                    select(Tender).where(where_clause).order_by(Tender.updated_at.desc())
                )
            )
            .scalars()
            .all()
        )
        kpis = compute_history_kpis(
            TenderOutcomeSample(status=r.status, outcome=r.outcome) for r in rows
        )
        return TenderHistoryResponse(
            kpis=TenderHistoryKPIResponse(
                total_tenders=kpis.total_tenders,
                active_count=kpis.active_count,
                won_count=kpis.won_count,
                lost_count=kpis.lost_count,
                no_bid_count=kpis.no_bid_count,
                win_rate_pct=kpis.win_rate_pct,
            ),
            items=[
                TenderHistoryItem(
                    id=r.id,
                    tender_code=r.tender_code,
                    title=r.title,
                    client_name=r.client_name,
                    client_sector=r.client_sector,
                    status=r.status,
                    outcome=r.outcome,
                    outcome_notes=r.outcome_notes,
                    currency=r.currency,
                    pricing_model=r.pricing_model,
                    created_at=r.created_at,
                    updated_at=r.updated_at,
                )
                for r in rows
            ],
        )

    async def export_history_csv(self) -> bytes:
        history = await self.get_tender_history()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "Tender Code",
                "Title",
                "Client",
                "Sector",
                "Status",
                "Outcome",
                "Pricing Model",
                "Currency",
                "Outcome Notes",
            ]
        )
        for item in history.items:
            writer.writerow(
                [
                    escape_spreadsheet_cell(item.tender_code),
                    escape_spreadsheet_cell(item.title),
                    escape_spreadsheet_cell(item.client_name),
                    escape_spreadsheet_cell(item.client_sector),
                    escape_spreadsheet_cell(item.status),
                    escape_spreadsheet_cell(item.outcome or ""),
                    escape_spreadsheet_cell(item.pricing_model),
                    escape_spreadsheet_cell(item.currency),
                    escape_spreadsheet_cell(item.outcome_notes),
                ]
            )
        return buf.getvalue().encode("utf-8")
