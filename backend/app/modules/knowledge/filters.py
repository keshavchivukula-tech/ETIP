"""Pure-Python expiry and hybrid-retrieval filter helpers for Module 7."""

from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional


def is_item_expired(valid_until: Optional[date], as_of: Optional[date] = None) -> bool:
    """Return True if a certification/policy has passed its valid_until date."""
    if valid_until is None:
        return False
    ref = as_of or date.today()
    return valid_until < ref


def is_item_expiring_soon(
    valid_until: Optional[date],
    within_days: int = 60,
    as_of: Optional[date] = None,
) -> bool:
    """Return True if valid_until falls between today and today + within_days."""
    if valid_until is None:
        return False
    ref = as_of or date.today()
    return ref <= valid_until <= (ref + timedelta(days=within_days))


def build_qdrant_knowledge_filter(
    *,
    eligible_item_ids: Iterable[str],
    item_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Build Qdrant payload filter constraining vector hits to active PG-approved items."""
    ids = [str(i) for i in eligible_item_ids]
    filters: Dict[str, Any] = {"knowledge_item_id": ids}
    if item_types:
        filters["item_type"] = item_types
    return filters
