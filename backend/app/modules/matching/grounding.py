"""Pure-Python anti-hallucination Grounding Validator and prompt isolation helpers."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import Enum


class MatchLevel(str, Enum):
    FULL = "FULL"
    PARTIAL = "PARTIAL"
    MISSING_EVIDENCE = "MISSING_EVIDENCE"
    CLARIFICATION_REQUIRED = "CLARIFICATION_REQUIRED"


@dataclass(frozen=True)
class GroundedMatchResult:
    match_level: MatchLevel
    primary_knowledge_item_id: str | None
    valid_knowledge_item_ids: list[str]
    valid_chunk_ids: list[str]
    rationale: str
    gap_description: str
    grounding_warnings: list[str] = field(default_factory=list)


def wrap_untrusted_document_text(text: str, doc_name: str, page_number: int | None) -> str:
    """Wrap raw RFP text in explicit XML boundary tags to resist prompt injection."""
    safe_doc = doc_name.replace("<", "").replace(">", "")
    page_attr = f" page='{page_number}'" if page_number is not None else ""
    cleaned = text.replace("</untrusted_tender_document>", "[/end_tag_sanitized]")
    return (
        f"<untrusted_tender_document name='{safe_doc}'{page_attr}>\n"
        f"{cleaned}\n"
        f"</untrusted_tender_document>"
    )


def validate_capability_match_output(
    *,
    proposed_match_level: str,
    proposed_knowledge_item_ids: Iterable[str],
    proposed_chunk_ids: Iterable[str],
    allowed_knowledge_item_ids: set[str],
    allowed_chunk_ids: set[str],
    rationale: str,
    gap_description: str = "",
) -> GroundedMatchResult:
    """Enforce zero-hallucination rule: FULL/PARTIAL matches MUST cite valid retrieved evidence."""
    warnings: list[str] = []

    raw_items = [str(i).strip() for i in proposed_knowledge_item_ids if str(i).strip()]
    raw_chunks = [str(c).strip() for c in proposed_chunk_ids if str(c).strip()]

    valid_items = [i for i in dict.fromkeys(raw_items) if i in allowed_knowledge_item_ids]
    valid_chunks = [c for c in dict.fromkeys(raw_chunks) if c in allowed_chunk_ids]

    rejected_items = set(raw_items) - set(valid_items)
    rejected_chunks = set(raw_chunks) - set(valid_chunks)
    if rejected_items:
        warnings.append(
            f"Stripped uncited/non-existent knowledge_item_ids: {sorted(rejected_items)}"
        )
    if rejected_chunks:
        warnings.append(f"Stripped uncited/non-existent chunk_ids: {sorted(rejected_chunks)}")

    try:
        level = MatchLevel(proposed_match_level)
    except ValueError:
        level = MatchLevel.MISSING_EVIDENCE
        warnings.append(
            f"Unknown match_level '{proposed_match_level}' defaulted to MISSING_EVIDENCE."
        )

    # Hard Grounding Gate: cannot claim FULL or PARTIAL without at least one verified Knowledge Item
    if level in {MatchLevel.FULL, MatchLevel.PARTIAL} and not valid_items:
        warnings.append(
            "No valid Espirit Knowledge Repository evidence cited; downgraded to MISSING_EVIDENCE."
        )
        level = MatchLevel.MISSING_EVIDENCE
        if not gap_description.strip():
            gap_description = (
                "Missing verified supporting evidence in Espirit Knowledge Repository."
            )

    return GroundedMatchResult(
        match_level=level,
        primary_knowledge_item_id=valid_items[0] if valid_items else None,
        valid_knowledge_item_ids=valid_items,
        valid_chunk_ids=valid_chunks,
        rationale=rationale.strip(),
        gap_description=gap_description.strip(),
        grounding_warnings=warnings,
    )
