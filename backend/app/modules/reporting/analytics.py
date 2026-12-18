"""Pure-Python analytics helper for Module 15: Tender History & Conversion KPIs."""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class TenderOutcomeSample:
    status: str
    outcome: str | None


@dataclass(frozen=True)
class HistoryKPIs:
    total_tenders: int
    active_count: int
    won_count: int
    lost_count: int
    no_bid_count: int
    win_rate_pct: float


def compute_history_kpis(items: Iterable[TenderOutcomeSample]) -> HistoryKPIs:
    """Compute win/loss/no-bid counts and decisive win rate percentage."""
    total = 0
    won = 0
    lost = 0
    no_bid = 0
    active = 0

    for item in items:
        total += 1
        eff = (item.outcome or item.status or "").upper()
        if eff == "WON":
            won += 1
        elif eff == "LOST":
            lost += 1
        elif eff == "NO_BID":
            no_bid += 1
        elif eff != "CANCELLED":
            active += 1

    decided_bids = won + lost
    win_rate = round((won / decided_bids) * 100.0, 2) if decided_bids > 0 else 0.0
    return HistoryKPIs(
        total_tenders=total,
        active_count=active,
        won_count=won,
        lost_count=lost,
        no_bid_count=no_bid,
        win_rate_pct=win_rate,
    )
