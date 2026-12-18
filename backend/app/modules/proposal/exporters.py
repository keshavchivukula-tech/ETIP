"""DOCX and XLSX document exporters for Compliance Matrix and Technical Proposals."""

import io
from collections.abc import Iterable

from app.modules.proposal.schemas import ComplianceItemResponse
from app.modules.proposal.validator import escape_spreadsheet_cell


def export_compliance_matrix_xlsx(
    *, tender_code: str, tender_title: str, items: Iterable[ComplianceItemResponse]
) -> bytes:
    """Generate a formula-injection-safe Excel Compliance Matrix workbook."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Compliance Matrix"

    ws.append([f"ETIP Compliance Matrix - {tender_code}", tender_title])
    ws["A1"].font = Font(bold=True, size=12)

    headers = [
        "Req Code",
        "Mandatory",
        "Source Ref",
        "Page",
        "Requirement",
        "Compliance Status",
        "Evidence Citations",
        "Response Narrative",
        "Signed Off",
    ]
    ws.append(headers)
    header_fill = PatternFill(start_color="E0E7FF", end_color="E0E7FF", fill_type="solid")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=2, column=col_idx)
        cell.font = Font(bold=True)
        cell.fill = header_fill

    for item in items:
        ev_text = "; ".join(
            f"{ref.get('title', ref.get('knowledge_item_id', 'Evidence'))}"
            for ref in (item.evidence_refs_json or [])
        )
        ws.append(
            [
                escape_spreadsheet_cell(item.req_code),
                "Yes" if item.is_mandatory else "No",
                escape_spreadsheet_cell(item.source_clause_ref),
                item.source_page_number or "",
                escape_spreadsheet_cell(item.requirement_title),
                escape_spreadsheet_cell(item.compliance_status),
                escape_spreadsheet_cell(ev_text),
                escape_spreadsheet_cell(item.response_text),
                "Yes" if item.signed_off_by else "Pending",
            ]
        )

    widths = [14, 12, 18, 8, 42, 26, 36, 52, 12]
    for idx, width in enumerate(widths, start=1):
        col_letter = openpyxl.utils.get_column_letter(idx)
        ws.column_dimensions[col_letter].width = width

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_proposal_docx(
    *,
    tender_code: str,
    client_name: str,
    proposal_title: str,
    version_no: int,
    sections: list[tuple[str, str, str]],
) -> bytes:
    """Generate a structured branded Word (.docx) technical proposal."""
    import docx

    doc = docx.Document()
    doc.add_heading(proposal_title, level=0)
    meta = doc.add_paragraph()
    meta.add_run(
        f"Tender Code: {tender_code} | Client: {client_name} | Version: v{version_no}"
    ).italic = True
    doc.add_paragraph("Prepared by Espirit Technologies Pvt. Ltd. (ETIP)")
    doc.add_page_break()

    for idx, (title, content_md, grounding_status) in enumerate(sections, start=1):
        doc.add_heading(f"{idx}. {title}", level=1)
        if grounding_status != "PASSED":
            warn = doc.add_paragraph()
            run = warn.add_run(
                f"[Grounding Status: {grounding_status} - Reviewer Attention Required]"
            )
            run.bold = True
        for para in (content_md or "").split("\n\n"):
            cleaned = para.strip()
            if not cleaned:
                continue
            if cleaned.startswith("### "):
                doc.add_heading(cleaned[4:], level=3)
            elif cleaned.startswith("## "):
                doc.add_heading(cleaned[3:], level=2)
            else:
                doc.add_paragraph(cleaned)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
