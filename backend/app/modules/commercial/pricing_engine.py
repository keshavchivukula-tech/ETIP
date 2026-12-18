"""Deterministic Commercial Pricing Engine using fixed-point Decimal arithmetic (zero AI)."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.core.exceptions import ValidationError

TWO_DP = Decimal("0.01")
FOUR_DP = Decimal("0.0001")
HUNDRED = Decimal("100")


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _q4(value: Decimal) -> Decimal:
    return value.quantize(FOUR_DP, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class EffortPricingInput:
    wbs_item_id: str
    description: str
    hours: Decimal
    cost_rate: Decimal
    bill_rate: Decimal


@dataclass(frozen=True)
class ComputedLineItem:
    wbs_item_id: str
    description: str
    hours: Decimal
    applied_cost_rate: Decimal
    applied_bill_rate: Decimal
    line_cost: Decimal
    line_sell: Decimal


@dataclass(frozen=True)
class CommercialCalculationResult:
    pricing_model: str
    currency: str
    fx_rate_to_base: Decimal
    total_hours: Decimal
    total_internal_cost: Decimal
    gross_sell_price: Decimal
    overhead_amount: Decimal
    contingency_amount: Decimal
    discount_amount: Decimal
    net_sell_price: Decimal
    tax_amount: Decimal
    total_bid_value: Decimal
    gross_margin_amount: Decimal
    gross_margin_pct: Decimal
    below_margin_threshold: bool
    line_items: list[ComputedLineItem]


def calculate_commercial_snapshot(
    *,
    items: Iterable[EffortPricingInput],
    pricing_model: str,
    currency: str,
    fx_rate_to_base: Decimal = Decimal("1.0000"),
    overhead_pct: Decimal = Decimal("0.00"),
    contingency_pct: Decimal = Decimal("0.00"),
    discount_pct: Decimal = Decimal("0.00"),
    tax_rate_pct: Decimal = Decimal("0.00"),
    min_margin_pct: Decimal = Decimal("20.00"),
) -> CommercialCalculationResult:
    """Deterministically calculate line extensions, taxes, totals, and gross margin."""
    if fx_rate_to_base <= Decimal("0"):
        raise ValidationError("fx_rate_to_base must be greater than zero.")
    for label, pct in (
        ("overhead_pct", overhead_pct),
        ("contingency_pct", contingency_pct),
        ("discount_pct", discount_pct),
        ("tax_rate_pct", tax_rate_pct),
        ("min_margin_pct", min_margin_pct),
    ):
        if pct < Decimal("0") or pct > HUNDRED:
            raise ValidationError(f"{label} must be between 0 and 100.")

    computed_lines: list[ComputedLineItem] = []
    total_hours = Decimal("0.00")
    total_cost = Decimal("0.00")
    gross_sell = Decimal("0.00")

    for entry in items:
        if entry.hours < Decimal("0"):
            raise ValidationError(f"Hours cannot be negative for '{entry.description}'.")
        if entry.cost_rate < Decimal("0") or entry.bill_rate < Decimal("0"):
            raise ValidationError(f"Rates cannot be negative for '{entry.description}'.")

        hours_q = _q2(entry.hours)
        cost_rate_q = _q2(entry.cost_rate)
        bill_rate_q = _q2(entry.bill_rate)
        line_cost = _q2(hours_q * cost_rate_q)
        line_sell = _q2(hours_q * bill_rate_q)

        total_hours += hours_q
        total_cost += line_cost
        gross_sell += line_sell
        computed_lines.append(
            ComputedLineItem(
                wbs_item_id=entry.wbs_item_id,
                description=entry.description,
                hours=hours_q,
                applied_cost_rate=cost_rate_q,
                applied_bill_rate=bill_rate_q,
                line_cost=line_cost,
                line_sell=line_sell,
            )
        )

    overhead_amt = _q2(gross_sell * (overhead_pct / HUNDRED))
    contingency_amt = _q2((gross_sell + overhead_amt) * (contingency_pct / HUNDRED))
    subtotal = gross_sell + overhead_amt + contingency_amt
    discount_amt = _q2(subtotal * (discount_pct / HUNDRED))
    net_sell = _q2(subtotal - discount_amt)
    tax_amt = _q2(net_sell * (tax_rate_pct / HUNDRED))
    total_bid = _q2(net_sell + tax_amt)

    margin_amt = _q2(net_sell - total_cost)
    margin_pct = (
        _q2((margin_amt / net_sell) * HUNDRED) if net_sell > Decimal("0") else Decimal("0.00")
    )
    below_threshold = margin_pct < _q2(min_margin_pct)

    return CommercialCalculationResult(
        pricing_model=pricing_model,
        currency=currency.upper(),
        fx_rate_to_base=_q4(fx_rate_to_base),
        total_hours=_q2(total_hours),
        total_internal_cost=_q2(total_cost),
        gross_sell_price=_q2(gross_sell),
        overhead_amount=overhead_amt,
        contingency_amount=contingency_amt,
        discount_amount=discount_amt,
        net_sell_price=net_sell,
        tax_amount=tax_amt,
        total_bid_value=total_bid,
        gross_margin_amount=margin_amt,
        gross_margin_pct=margin_pct,
        below_margin_threshold=below_threshold,
        line_items=computed_lines,
    )
