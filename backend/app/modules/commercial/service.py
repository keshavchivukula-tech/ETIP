"""Service layer for Module 12: Rate Cards, WBS Effort, and Deterministic Pricing."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import ConflictError, ResourceNotFoundError, ValidationError
from app.modules.commercial.models import (
    CommercialLineItem,
    CommercialSnapshot,
    RateCard,
    RateCardItem,
    WBSEffortItem,
)
from app.modules.commercial.pricing_engine import (
    EffortPricingInput,
    calculate_commercial_snapshot,
)
from app.modules.commercial.schemas import (
    CommercialCalculateRequest,
    CommercialDetailResponse,
    CommercialLineItemResponse,
    CommercialSummaryResponse,
    RateCardCreateRequest,
    RateCardItemResponse,
    RateCardResponse,
    WBSEffortItemInput,
    WBSEffortResponse,
)
from app.modules.config.service import ConfigService
from app.modules.tenders.models import Tender


def serialize_snapshot_for_role(
    snapshot: CommercialSnapshot, *, include_details: bool
) -> CommercialDetailResponse | CommercialSummaryResponse:
    """Strictly omit internal cost, unit rates, and margin % for summary-only callers."""
    if not include_details:
        return CommercialSummaryResponse(
            id=snapshot.id,
            tender_id=snapshot.tender_id,
            version_no=snapshot.version_no,
            pricing_model=snapshot.pricing_model,
            currency=snapshot.currency,
            total_hours=snapshot.total_hours,
            net_sell_price=snapshot.net_sell_price,
            tax_amount=snapshot.tax_amount,
            total_bid_value=snapshot.total_bid_value,
            below_margin_threshold=snapshot.below_margin_threshold,
            is_locked=snapshot.is_locked,
            created_at=snapshot.created_at,
        )
    return CommercialDetailResponse(
        id=snapshot.id,
        tender_id=snapshot.tender_id,
        version_no=snapshot.version_no,
        pricing_model=snapshot.pricing_model,
        currency=snapshot.currency,
        total_hours=snapshot.total_hours,
        net_sell_price=snapshot.net_sell_price,
        tax_amount=snapshot.tax_amount,
        total_bid_value=snapshot.total_bid_value,
        below_margin_threshold=snapshot.below_margin_threshold,
        is_locked=snapshot.is_locked,
        created_at=snapshot.created_at,
        rate_card_id=snapshot.rate_card_id,
        fx_rate_to_base=snapshot.fx_rate_to_base,
        total_internal_cost=snapshot.total_internal_cost,
        gross_sell_price=snapshot.gross_sell_price,
        overhead_amount=snapshot.overhead_amount,
        contingency_amount=snapshot.contingency_amount,
        discount_amount=snapshot.discount_amount,
        gross_margin_amount=snapshot.gross_margin_amount,
        gross_margin_pct=snapshot.gross_margin_pct,
        line_items=[
            CommercialLineItemResponse(
                id=li.id,
                wbs_item_id=li.wbs_item_id,
                description=li.description,
                quantity_hours=li.quantity_hours,
                applied_cost_rate=li.applied_cost_rate,
                applied_bill_rate=li.applied_bill_rate,
                line_cost=li.line_cost,
                line_sell=li.line_sell,
            )
            for li in (snapshot.line_items or [])
        ],
    )


class CommercialService:
    """Manages Rate Cards, WBS Effort, and Deterministic Commercial Calculations."""

    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self._db = db
        self._settings = settings

    async def _ensure_tender(self, tender_id: UUID) -> Tender:
        tender = (
            await self._db.execute(select(Tender).where(Tender.id == tender_id))
        ).scalar_one_or_none()
        if not tender:
            raise ResourceNotFoundError("Tender", tender_id)
        return tender

    # --- Rate Cards ---
    async def list_rate_cards(self) -> list[RateCardResponse]:
        rows = list(
            (await self._db.execute(select(RateCard).order_by(RateCard.name))).scalars().all()
        )
        return [
            RateCardResponse(
                id=rc.id,
                name=rc.name,
                currency=rc.currency,
                effective_from=rc.effective_from,
                effective_to=rc.effective_to,
                is_active=rc.is_active,
                items=[
                    RateCardItemResponse(
                        id=i.id,
                        role_grade_code=i.role_grade_code,
                        location_tier=i.location_tier,
                        hourly_cost_rate=i.hourly_cost_rate,
                        hourly_bill_rate=i.hourly_bill_rate,
                    )
                    for i in (rc.items or [])
                ],
            )
            for rc in rows
        ]

    async def create_rate_card(self, payload: RateCardCreateRequest) -> RateCardResponse:
        existing = (
            await self._db.execute(select(RateCard).where(RateCard.name == payload.name.strip()))
        ).scalar_one_or_none()
        if existing:
            raise ConflictError(f"Rate card '{payload.name}' already exists.")
        rc = RateCard(
            name=payload.name.strip(),
            currency=payload.currency.upper(),
            effective_from=payload.effective_from,
            effective_to=payload.effective_to,
            is_active=True,
        )
        self._db.add(rc)
        await self._db.flush()

        for item in payload.items:
            self._db.add(
                RateCardItem(
                    rate_card_id=rc.id,
                    role_grade_code=item.role_grade_code.strip().upper(),
                    location_tier=item.location_tier.strip().upper(),
                    hourly_cost_rate=item.hourly_cost_rate,
                    hourly_bill_rate=item.hourly_bill_rate,
                )
            )
        await self._db.flush()
        await self._db.refresh(rc)
        return (await self.list_rate_cards())[0] if rc else None  # type: ignore[return-value]

    # --- WBS Effort ---
    async def list_wbs(self, tender_id: UUID) -> list[WBSEffortResponse]:
        await self._ensure_tender(tender_id)
        rows = list(
            (
                await self._db.execute(
                    select(WBSEffortItem)
                    .where(WBSEffortItem.tender_id == tender_id)
                    .order_by(WBSEffortItem.phase_name, WBSEffortItem.task_name)
                )
            )
            .scalars()
            .all()
        )
        return [
            WBSEffortResponse(
                id=w.id,
                tender_id=w.tender_id,
                phase_name=w.phase_name,
                task_name=w.task_name,
                role_grade_code=w.role_grade_code,
                location_tier=w.location_tier,
                estimated_hours=w.estimated_hours,
                assumptions=w.assumptions,
            )
            for w in rows
        ]

    async def replace_wbs(
        self, tender_id: UUID, items: list[WBSEffortItemInput], user_id: UUID
    ) -> list[WBSEffortResponse]:
        await self._ensure_tender(tender_id)
        locked = (
            await self._db.execute(
                select(CommercialSnapshot).where(
                    CommercialSnapshot.tender_id == tender_id,
                    CommercialSnapshot.is_locked.is_(True),
                )
            )
        ).scalar_one_or_none()
        if locked:
            raise ConflictError("Commercials are locked for an approved proposal.")

        await self._db.execute(delete(WBSEffortItem).where(WBSEffortItem.tender_id == tender_id))
        for item in items:
            self._db.add(
                WBSEffortItem(
                    tender_id=tender_id,
                    phase_name=item.phase_name.strip(),
                    task_name=item.task_name.strip(),
                    role_grade_code=item.role_grade_code.strip().upper(),
                    location_tier=item.location_tier.strip().upper(),
                    estimated_hours=item.estimated_hours,
                    assumptions=item.assumptions.strip(),
                    created_by=user_id,
                )
            )
        await self._db.flush()
        return await self.list_wbs(tender_id)

    # --- Deterministic Commercial Snapshots ---
    async def calculate_snapshot(
        self, tender_id: UUID, payload: CommercialCalculateRequest, user_id: UUID
    ) -> CommercialSnapshot:
        tender = await self._ensure_tender(tender_id)
        rate_card = (
            await self._db.execute(select(RateCard).where(RateCard.id == payload.rate_card_id))
        ).scalar_one_or_none()
        if not rate_card:
            raise ResourceNotFoundError("RateCard", payload.rate_card_id)

        wbs_items = list(
            (
                await self._db.execute(
                    select(WBSEffortItem).where(WBSEffortItem.tender_id == tender_id)
                )
            )
            .scalars()
            .all()
        )
        if not wbs_items:
            raise ValidationError(
                "WBS effort items must be entered before calculating commercials."
            )

        rate_lookup = {
            (r.role_grade_code.upper(), r.location_tier.upper()): r for r in (rate_card.items or [])
        }
        pricing_inputs: list[EffortPricingInput] = []
        for w in wbs_items:
            rate_row = rate_lookup.get((w.role_grade_code.upper(), w.location_tier.upper()))
            if not rate_row:
                raise ValidationError(
                    f"Rate card '{rate_card.name}' has no rate for "
                    f"{w.role_grade_code}/{w.location_tier}."
                )
            pricing_inputs.append(
                EffortPricingInput(
                    wbs_item_id=str(w.id),
                    description=f"{w.phase_name} - {w.task_name} ({w.role_grade_code})",
                    hours=Decimal(str(w.estimated_hours)),
                    cost_rate=Decimal(str(rate_row.hourly_cost_rate)),
                    bill_rate=Decimal(str(rate_row.hourly_bill_rate)),
                )
            )

        comm_cfg = await ConfigService(self._db, self._settings).get_commercial_settings()
        tax_map = {t.code: Decimal(str(t.rate_pct)) for t in comm_cfg.tax_profiles}
        if payload.tax_profile_code not in tax_map:
            raise ValidationError(f"Unknown tax_profile_code '{payload.tax_profile_code}'.")

        fx_rate = Decimal(str(comm_cfg.fx_rates_to_base.get(rate_card.currency, 1.0)))
        calc = calculate_commercial_snapshot(
            items=pricing_inputs,
            pricing_model=payload.pricing_model or tender.pricing_model,
            currency=rate_card.currency,
            fx_rate_to_base=fx_rate,
            overhead_pct=payload.overhead_pct,
            contingency_pct=payload.contingency_pct,
            discount_pct=payload.discount_pct,
            tax_rate_pct=tax_map[payload.tax_profile_code],
            min_margin_pct=Decimal(str(comm_cfg.min_margin_pct)),
        )

        max_ver = (
            await self._db.execute(
                select(func.coalesce(func.max(CommercialSnapshot.version_no), 0)).where(
                    CommercialSnapshot.tender_id == tender_id
                )
            )
        ).scalar_one()

        snapshot = CommercialSnapshot(
            tender_id=tender_id,
            version_no=int(max_ver) + 1,
            rate_card_id=rate_card.id,
            pricing_model=calc.pricing_model,
            currency=calc.currency,
            fx_rate_to_base=calc.fx_rate_to_base,
            total_hours=calc.total_hours,
            total_internal_cost=calc.total_internal_cost,
            gross_sell_price=calc.gross_sell_price,
            overhead_amount=calc.overhead_amount,
            contingency_amount=calc.contingency_amount,
            discount_amount=calc.discount_amount,
            net_sell_price=calc.net_sell_price,
            tax_amount=calc.tax_amount,
            total_bid_value=calc.total_bid_value,
            gross_margin_amount=calc.gross_margin_amount,
            gross_margin_pct=calc.gross_margin_pct,
            below_margin_threshold=calc.below_margin_threshold,
            created_by=user_id,
        )
        self._db.add(snapshot)
        await self._db.flush()

        for li in calc.line_items:
            self._db.add(
                CommercialLineItem(
                    snapshot_id=snapshot.id,
                    wbs_item_id=UUID(li.wbs_item_id),
                    description=li.description,
                    quantity_hours=li.hours,
                    applied_cost_rate=li.applied_cost_rate,
                    applied_bill_rate=li.applied_bill_rate,
                    line_cost=li.line_cost,
                    line_sell=li.line_sell,
                )
            )
        await self._db.flush()
        await self._db.refresh(snapshot)
        return snapshot

    async def list_snapshots(self, tender_id: UUID) -> list[CommercialSnapshot]:
        await self._ensure_tender(tender_id)
        stmt = (
            select(CommercialSnapshot)
            .where(CommercialSnapshot.tender_id == tender_id)
            .order_by(CommercialSnapshot.version_no.desc())
        )
        return list((await self._db.execute(stmt)).scalars().all())
