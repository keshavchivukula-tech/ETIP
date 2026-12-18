"""Multi-format DocumentParser router: Docling, PyMuPDF + OCR fallback, DOCX, XLSX, TXT."""

import io
import os

from app.core.exceptions import ValidationError
from app.ports.parser import DocumentParser, ExtractedBlock, ParsedDocument


class TextDocumentParser:
    """Parses plain text and CSV documents."""

    def supports(self, mime_type: str, filename: str) -> bool:
        return filename.lower().endswith((".txt", ".csv"))

    def parse(self, file_bytes: bytes, filename: str) -> ParsedDocument:
        decoded = file_bytes.decode("utf-8", errors="replace")
        paragraphs = [p.strip() for p in decoded.split("\n\n") if p.strip()]
        blocks = [
            ExtractedBlock(
                page_number=1,
                section_path=filename,
                block_order=idx,
                block_type="paragraph",
                content_text=p,
                content_md=p,
            )
            for idx, p in enumerate(paragraphs)
        ]
        return ParsedDocument(page_count=1, ocr_pages_count=0, blocks=blocks)


class DocxDocumentParser:
    """Parses Word (.docx) files preserving headings and tables via python-docx."""

    def supports(self, mime_type: str, filename: str) -> bool:
        return filename.lower().endswith(".docx")

    def parse(self, file_bytes: bytes, filename: str) -> ParsedDocument:
        import docx

        doc = docx.Document(io.BytesIO(file_bytes))
        blocks: list[ExtractedBlock] = []
        current_section = "Document"
        order = 0

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            style_name = (para.style.name or "").lower() if para.style else ""
            is_heading = "heading" in style_name
            if is_heading:
                current_section = text[:160]
            blocks.append(
                ExtractedBlock(
                    page_number=None,
                    section_path=current_section,
                    block_order=order,
                    block_type="heading" if is_heading else "paragraph",
                    content_text=text,
                    content_md=f"## {text}" if is_heading else text,
                )
            )
            order += 1

        for t_idx, table in enumerate(doc.tables):
            rows_md: list[str] = []
            for r_idx, row in enumerate(table.rows):
                cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                rows_md.append("| " + " | ".join(cells) + " |")
                if r_idx == 0:
                    rows_md.append("| " + " | ".join(["---"] * len(cells)) + " |")
            table_md = "\n".join(rows_md)
            if table_md.strip():
                blocks.append(
                    ExtractedBlock(
                        page_number=None,
                        section_path=f"{current_section} / Table {t_idx + 1}",
                        block_order=order,
                        block_type="table",
                        content_text=table_md,
                        content_md=table_md,
                    )
                )
                order += 1

        return ParsedDocument(page_count=1, ocr_pages_count=0, blocks=blocks)


class XlsxDocumentParser:
    """Parses Excel (.xlsx) workbooks sheet-by-sheet preserving sheet names and cell values."""

    def supports(self, mime_type: str, filename: str) -> bool:
        return filename.lower().endswith(".xlsx")

    def parse(self, file_bytes: bytes, filename: str) -> ParsedDocument:
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
        blocks: list[ExtractedBlock] = []
        order = 0
        for sheet_idx, sheet_name in enumerate(wb.sheetnames, start=1):
            ws = wb[sheet_name]
            rows_md: list[str] = []
            for row in ws.iter_rows(values_only=True):
                vals = ["" if v is None else str(v).strip() for v in row]
                if any(vals):
                    rows_md.append("| " + " | ".join(vals) + " |")
                    if len(rows_md) == 1:
                        rows_md.append("| " + " | ".join(["---"] * len(vals)) + " |")
            if rows_md:
                table_md = "\n".join(rows_md)
                blocks.append(
                    ExtractedBlock(
                        page_number=sheet_idx,
                        section_path=f"Sheet: {sheet_name}",
                        block_order=order,
                        block_type="table",
                        content_text=table_md,
                        content_md=table_md,
                    )
                )
                order += 1
        wb.close()
        return ParsedDocument(
            page_count=max(1, len(wb.sheetnames)), ocr_pages_count=0, blocks=blocks
        )


class PdfDocumentParser:
    """Parses PDFs using PyMuPDF per-page extraction with optional Docling & OCR fallback."""

    MIN_NATIVE_CHARS_PER_PAGE = 40

    def supports(self, mime_type: str, filename: str) -> bool:
        return filename.lower().endswith(".pdf")

    def parse(self, file_bytes: bytes, filename: str) -> ParsedDocument:
        import fitz  # PyMuPDF

        doc = fitz.open(stream=file_bytes, filetype="pdf")
        blocks: list[ExtractedBlock] = []
        ocr_pages = 0
        order = 0
        total_pages = len(doc)

        for page_index in range(total_pages):
            page_no = page_index + 1
            page = doc[page_index]
            text = (page.get_text("text") or "").strip()
            used_ocr = False

            if len(text) < self.MIN_NATIVE_CHARS_PER_PAGE:
                ocr_text = self._run_ocr_on_page(page)
                if ocr_text:
                    text = ocr_text
                    used_ocr = True
                    ocr_pages += 1

            if text:
                blocks.append(
                    ExtractedBlock(
                        page_number=page_no,
                        section_path=f"{filename} (Page {page_no})",
                        block_order=order,
                        block_type="paragraph",
                        content_text=text,
                        content_md=text,
                    )
                )
                order += 1
            elif used_ocr:
                ocr_pages += 1

        doc.close()
        return ParsedDocument(
            page_count=total_pages,
            ocr_pages_count=ocr_pages,
            blocks=blocks,
        )

    @staticmethod
    def _run_ocr_on_page(page: object) -> str:
        """Attempt OCR via RapidOCR or pytesseract when a PDF page is scanned."""
        try:
            pix = page.get_pixmap(dpi=250)  # type: ignore[attr-defined]
            img_bytes = pix.tobytes("png")
        except Exception:
            return ""

        try:
            from rapidocr_onnxruntime import RapidOCR

            ocr = RapidOCR()
            result, _ = ocr(img_bytes)
            if result:
                return "\n".join(line[1] for line in result if len(line) > 1).strip()
        except ImportError:
            pass
        except Exception:
            return ""

        try:
            import pytesseract
            from PIL import Image

            img = Image.open(io.BytesIO(img_bytes))
            return pytesseract.image_to_string(img).strip()
        except Exception:
            return ""


def parse_document_bytes(file_bytes: bytes, filename: str, mime_type: str = "") -> ParsedDocument:
    """Route uploaded document bytes to the appropriate DocumentParser adapter."""
    parsers: list[DocumentParser] = [
        PdfDocumentParser(),
        DocxDocumentParser(),
        XlsxDocumentParser(),
        TextDocumentParser(),
    ]
    _, ext = os.path.splitext(filename.lower())
    for parser in parsers:
        if parser.supports(mime_type, filename):
            return parser.parse(file_bytes, filename)
    raise ValidationError(f"No document parser available for extension '{ext}'.")
