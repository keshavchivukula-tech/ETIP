import unittest
from datetime import date

from app.modules.knowledge.filters import (
    build_qdrant_knowledge_filter,
    is_item_expired,
    is_item_expiring_soon,
)


class TestKnowledgeFilters(unittest.TestCase):
    def test_expiry_checks(self) -> None:
        today = date(2026, 12, 18)
        self.assertTrue(is_item_expired(date(2026, 12, 17), as_of=today))
        self.assertFalse(is_item_expired(date(2026, 12, 18), as_of=today))
        self.assertFalse(is_item_expired(None, as_of=today))

        self.assertTrue(is_item_expiring_soon(date(2027, 1, 15), within_days=60, as_of=today))
        self.assertFalse(is_item_expiring_soon(date(2027, 6, 1), within_days=60, as_of=today))
        self.assertFalse(is_item_expiring_soon(date(2026, 12, 1), within_days=60, as_of=today))

    def test_build_qdrant_filter(self) -> None:
        flt = build_qdrant_knowledge_filter(
            eligible_item_ids=["id-1", "id-2"],
            item_types=["POLICY_CERT", "CASE_STUDY"],
        )
        self.assertEqual(flt["knowledge_item_id"], ["id-1", "id-2"])
        self.assertEqual(flt["item_type"], ["POLICY_CERT", "CASE_STUDY"])


if __name__ == "__main__":
    unittest.main()
