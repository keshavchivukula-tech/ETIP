"""Pure-Python proposal citation validator and spreadsheet formula-injection sanitizer."""

import re
from dataclasses import dataclass, field
from typing import List, Set

KR_CITATION_RE = re.compile(r"\[KR:([0-9a-fA-F-]{8,36})(?:\|[^\]]*)?\]")
REQ_CITATION_RE = re.compile(r"\[REQ:([A-Za-z0-9_-]+)\]")


@dataclass(frozen=True)
class ProposalGroundingCheck:
    grounding_status: str  # "PASSED" | "WARNINGS" | "UNVERIFIED"
    valid_kr_ids: List[str]
    invalid_kr_ids: List[str]
    referenced_req_codes: List[str]
    warnings: List[str] = field(default_factory=list)


def validate_proposal_section_citations(
    *,
    content_md: str,
    allowed_kr_ids: Set[str],
    require_kr_citation: bool = True,
) -> ProposalGroundingCheck:
    """Verify inline [KR:<id>] citations in drafted proposal sections against Knowledge Repo IDs."""
    cited_kr = list(dict.fromkeys(KR_CITATION_RE.findall(content_md or "")))
    cited_reqs = list(dict.fromkeys(REQ_CITATION_RE.findall(content_md or "")))

    valid_kr = [k for k in cited_kr if k in allowed_kr_ids]
    invalid_kr = [k for k in cited_kr if k not in allowed_kr_ids]
    warnings: List[str] = []

    if invalid_kr:
        warnings.append(f"Unverified/unknown Knowledge Repository citations: {invalid_kr}")

    if require_kr_citation and content_md.strip() and not valid_kr:
        warnings.append("Section contains no verified [KR:<id>] Knowledge Repository citations.")

    if invalid_kr:
        status = "UNVERIFIED"
    elif warnings:
        status = "WARNINGS"
    else:
        status = "PASSED"

    return ProposalGroundingCheck(
        grounding_status=status,
        valid_kr_ids=valid_kr,
        invalid_kr_ids=invalid_kr,
        referenced_req_codes=cited_reqs,
        warnings=warnings,
    )


def escape_spreadsheet_cell(value: object) -> str:
    """Prevent CSV/XLSX formula injection by prefixing dangerous leading characters."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text
