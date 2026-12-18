import unittest

from app.adapters.parsers.document_parsers import parse_document_bytes
from app.core.exceptions import ValidationError


class TestDocumentParserRouter(unittest.TestCase):
    def test_parse_txt_and_csv(self) -> None:
        parsed = parse_document_bytes(b"Clause 1: ISO 27001\n\nClause 2: SOC 2", "rfp.txt")
        self.assertEqual(parsed.page_count, 1)
        self.assertEqual(parsed.ocr_pages_count, 0)
        self.assertEqual(len(parsed.blocks), 2)
        self.assertEqual(parsed.blocks[0].page_number, 1)
        self.assertIn("ISO 27001", parsed.blocks[0].content_text)

    def test_unsupported_extension_raises(self) -> None:
        with self.assertRaises(ValidationError):
            parse_document_bytes(b"data", "archive.rar")


if __name__ == "__main__":
    unittest.main()
