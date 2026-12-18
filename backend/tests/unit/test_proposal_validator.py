import unittest

from app.modules.proposal.validator import (
    escape_spreadsheet_cell,
    validate_proposal_section_citations,
)


class TestProposalAndExportValidators(unittest.TestCase):
    def test_valid_kr_citation_passes(self) -> None:
        kr_id = "11111111-2222-3333-4444-555555555555"
        res = validate_proposal_section_citations(
            content_md=f"Espirit holds ISO 27001 [KR:{kr_id}|p.1] and complies with [REQ:REQ-001].",
            allowed_kr_ids={kr_id},
        )
        self.assertEqual(res.grounding_status, "PASSED")
        self.assertEqual(res.valid_kr_ids, [kr_id])
        self.assertEqual(res.referenced_req_codes, ["REQ-001"])

    def test_fabricated_kr_citation_marked_unverified(self) -> None:
        res = validate_proposal_section_citations(
            content_md="Claiming [KR:99999999-aaaa-bbbb-cccc-dddddddddddd] experience.",
            allowed_kr_ids={"11111111-2222-3333-4444-555555555555"},
        )
        self.assertEqual(res.grounding_status, "UNVERIFIED")
        self.assertEqual(len(res.invalid_kr_ids), 1)

    def test_uncited_text_produces_warnings(self) -> None:
        res = validate_proposal_section_citations(
            content_md="Espirit has 20 years of defense cloud deployments.",
            allowed_kr_ids={"11111111-2222-3333-4444-555555555555"},
        )
        self.assertEqual(res.grounding_status, "WARNINGS")

    def test_spreadsheet_formula_injection_escaped(self) -> None:
        self.assertEqual(escape_spreadsheet_cell("=CMD('calc')"), "'=CMD('calc')")
        self.assertEqual(escape_spreadsheet_cell("+SUM(A1:A2)"), "'+SUM(A1:A2)")
        self.assertEqual(escape_spreadsheet_cell("-1+1"), "'-1+1")
        self.assertEqual(escape_spreadsheet_cell("@SUM(1,2)"), "'@SUM(1,2)")
        self.assertEqual(escape_spreadsheet_cell("Compliant"), "Compliant")


if __name__ == "__main__":
    unittest.main()
