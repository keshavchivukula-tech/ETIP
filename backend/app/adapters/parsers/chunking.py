"""Section-aware document chunker preserving page provenance and tables."""

from dataclasses import dataclass

from app.ports.parser import ExtractedBlock


@dataclass(frozen=True)
class DocumentChunk:
    chunk_index: int
    page_number: int | None
    section_path: str
    block_orders: list[int]
    text: str


def chunk_blocks(
    blocks: list[ExtractedBlock],
    *,
    max_chars: int = 2000,
    overlap_chars: int = 250,
) -> list[DocumentChunk]:
    """Group extracted blocks into overlapping semantic chunks preserving page provenance."""
    if not blocks:
        return []

    chunks: list[DocumentChunk] = []
    buf_texts: list[str] = []
    buf_orders: list[int] = []
    buf_len = 0
    current_page = blocks[0].page_number
    current_section = blocks[0].section_path

    def flush_chunk() -> None:
        nonlocal buf_texts, buf_orders, buf_len
        if not buf_texts:
            return
        chunks.append(
            DocumentChunk(
                chunk_index=len(chunks),
                page_number=current_page,
                section_path=current_section,
                block_orders=list(buf_orders),
                text="\n\n".join(buf_texts),
            )
        )
        # Keep trailing overlap text from last block(s) if non-table
        tail = "\n\n".join(buf_texts)[-overlap_chars:] if overlap_chars > 0 else ""
        buf_texts = [tail] if tail.strip() else []
        buf_orders = []
        buf_len = len(tail) if buf_texts else 0

    for block in blocks:
        text = block.content_md.strip() or block.content_text.strip()
        if not text:
            continue

        # Flush on section change or table boundary when buffer already has substantial text
        if buf_orders and (
            (
                block.section_path
                and block.section_path != current_section
                and buf_len > max_chars // 3
            )
            or (buf_len + len(text) > max_chars)
        ):
            flush_chunk()
            current_page = block.page_number
            current_section = block.section_path

        if not buf_orders:
            current_page = block.page_number
            current_section = block.section_path

        buf_texts.append(text)
        buf_orders.append(block.block_order)
        buf_len += len(text)

    if buf_orders:
        chunks.append(
            DocumentChunk(
                chunk_index=len(chunks),
                page_number=current_page,
                section_path=current_section,
                block_orders=list(buf_orders),
                text="\n\n".join(buf_texts),
            )
        )

    return chunks
