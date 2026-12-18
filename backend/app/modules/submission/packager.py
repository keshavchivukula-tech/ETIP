"""Pure-Python submission readiness validator and ZIP/manifest builder."""

import hashlib
import io
import json
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.core.exceptions import PolicyViolationError


@dataclass(frozen=True)
class ChecklistItem:
    code: str
    label: str
    required: bool
    completed: bool
    notes: str = ""


DEFAULT_SUBMISSION_CHECKLIST: List[Dict[str, Any]] = [
    {
        "code": "TECH_PROPOSAL",
        "label": "Final Approved Technical Proposal (.docx/.pdf)",
        "required": True,
        "completed": False,
        "notes": "",
    },
    {
        "code": "COMPLIANCE_MATRIX",
        "label": "Signed-off Compliance Matrix (.xlsx)",
        "required": True,
        "completed": False,
        "notes": "",
    },
    {
        "code": "COMMERCIAL_BOQ",
        "label": "Approved Commercial Schedule / BoQ (client-facing only)",
        "required": True,
        "completed": False,
        "notes": "",
    },
    {
        "code": "CERTS_AND_FORMS",
        "label": "Mandatory Certificates, Declarations & Annexures",
        "required": True,
        "completed": False,
        "notes": "",
    },
]


def validate_submission_readiness(
    *,
    tender_status: str,
    checklist: List[Dict[str, Any]],
) -> None:
    """Block final submission bundle build unless tender is APPROVED and required items checked."""
    if tender_status not in {"APPROVED", "SUBMITTED"}:
        raise PolicyViolationError(
            code="TENDER_NOT_APPROVED",
            message=(
                f"Cannot compile final submission package while tender status is '{tender_status}'. "
                "Management Final Approval is required first."
            ),
        )
    missing = [
        item.get("label", item.get("code", "item"))
        for item in checklist
        if item.get("required", True) and not item.get("completed", False)
    ]
    if missing:
        raise PolicyViolationError(
            code="SUBMISSION_CHECKLIST_INCOMPLETE",
            message=f"Required submission checklist items incomplete: {', '.join(missing)}.",
            details={"missing_items": missing},
        )


def build_submission_zip(
    *,
    tender_code: str,
    tender_title: str,
    client_name: str,
    version_no: int,
    files: Dict[str, bytes],
    approvals_summary: List[Dict[str, Any]],
) -> tuple[bytes, Dict[str, Any]]:
    """Build a deterministic ZIP submission bundle with SHA-256 manifest.json."""
    file_entries: List[Dict[str, Any]] = []
    for filename, data in sorted(files.items()):
        file_entries.append(
            {
                "filename": filename,
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )

    manifest: Dict[str, Any] = {
        "tender_code": tender_code,
        "tender_title": tender_title,
        "client_name": client_name,
        "package_version": version_no,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "auto_submit_disabled": True,
        "approvals": approvals_summary,
        "artifacts": file_entries,
    }

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for filename, data in sorted(files.items()):
            zf.writestr(filename, data)
        zf.writestr("manifest.json", json.dumps(manifest, indent=2).encode("utf-8"))

    return buf.getvalue(), manifest
