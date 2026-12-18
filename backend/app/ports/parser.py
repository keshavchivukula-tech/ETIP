"""Document parsing port definitions."""

from dataclasses import dataclass
from typing import List, Optional, Protocol


@dataclass(frozen=True)
class ExtractedBlock:
    page_number: Optional[int]
    section_path: str
    block_order: int
    block_type: str  # "heading" | "paragraph" | "table" | "list"
    content_text: str
    content_md: str


@dataclass(frozen=True)
class ParsedDocument:
    page_count: int
    ocr_pages_count: int
    blocks: List[ExtractedBlock]


class DocumentParser(Protocol):
    """Port implemented by Docling, PyMuPDF, python-docx, openpyxl, and OCR adapters."""

    def supports(self, mime_type: str, filename: str) -> bool: ...

    def parse(self, file_bytes: bytes, filename: str) -> ParsedDocument: ...
