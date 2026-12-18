import unittest

from app.adapters.parsers.chunking import chunk_blocks
from app.ports.parser import ExtractedBlock


class TestDocumentChunker(unittest.TestCase):
    def test_chunk_blocks_preserves_pages_and_splits_on_size(self) -> None:
        blocks = [
            ExtractedBlock(
                page_number=1,
                section_path="Sec 1",
                block_order=0,
                block_type="paragraph",
                content_text="A" * 400,
                content_md="A" * 400,
            ),
            ExtractedBlock(
                page_number=2,
                section_path="Sec 2",
                block_order=1,
                block_type="paragraph",
                content_text="B" * 400,
                content_md="B" * 400,
            ),
            ExtractedBlock(
                page_number=3,
                section_path="Sec 3",
                block_order=2,
                block_type="table",
                content_text="C" * 400,
                content_md="C" * 400,
            ),
        ]
        chunks = chunk_blocks(blocks, max_chars=500, overlap_chars=50)
        self.assertEqual(len(chunks), 3)
        self.assertEqual(chunks[0].page_number, 1)
        self.assertEqual(chunks[1].page_number, 2)
        self.assertEqual(chunks[2].page_number, 3)
        self.assertIn("Sec 2", chunks[1].section_path)

    def test_empty_blocks_returns_empty(self) -> None:
        self.assertEqual(chunk_blocks([]), [])


if __name__ == "__main__":
    unittest.main()
