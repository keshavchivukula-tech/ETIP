import unittest

from app.core.exceptions import PolicyViolationError
from app.modules.analysis.bid_gate import (
    BidRecommendation,
    CriterionScoreInput,
    CriterionWeightInput,
    MandatoryRequirementInput,
    evaluate_bid_assessment,
    verify_proposal_drafting_gate,
)


class TestBidGateEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.criteria = [
            CriterionWeightInput(code="TECH", name="Technical Fit", weight_pct=60.0),
            CriterionWeightInput(code="COMM", name="Commercial Fit", weight_pct=40.0),
        ]

    def test_all_mandatory_met_and_high_score_recommends_go(self) -> None:
        res = evaluate_bid_assessment(
            configured_criteria=self.criteria,
            submitted_scores=[
                CriterionScoreInput(criterion_code="TECH", raw_score=8.0),
                CriterionScoreInput(criterion_code="COMM", raw_score=7.5),
            ],
            mandatory_requirements=[
                MandatoryRequirementInput("REQ-001", True, "VERIFIED", "MET"),
            ],
            min_go_score=65.0,
        )
        self.assertEqual(res.weighted_score, 78.0)
        self.assertTrue(res.hard_gate_passed)
        self.assertEqual(res.recommendation, BidRecommendation.GO)

    def test_failed_mandatory_forces_no_go_despite_high_score(self) -> None:
        res = evaluate_bid_assessment(
            configured_criteria=self.criteria,
            submitted_scores=[
                CriterionScoreInput(criterion_code="TECH", raw_score=10.0),
                CriterionScoreInput(criterion_code="COMM", raw_score=9.0),
            ],
            mandatory_requirements=[
                MandatoryRequirementInput("REQ-001", True, "VERIFIED", "NOT_MET"),
            ],
            min_go_score=65.0,
        )
        self.assertEqual(res.weighted_score, 96.0)
        self.assertFalse(res.hard_gate_passed)
        self.assertEqual(res.recommendation, BidRecommendation.NO_GO)

    def test_rejected_mandatory_requirement_ignored(self) -> None:
        res = evaluate_bid_assessment(
            configured_criteria=self.criteria,
            submitted_scores=[
                CriterionScoreInput(criterion_code="TECH", raw_score=8.0),
                CriterionScoreInput(criterion_code="COMM", raw_score=8.0),
            ],
            mandatory_requirements=[
                MandatoryRequirementInput("REQ-001", True, "REJECTED", "NOT_MET"),
            ],
        )
        self.assertTrue(res.hard_gate_passed)
        self.assertEqual(res.recommendation, BidRecommendation.GO)

    def test_drafting_gate_blocks_unapproved_or_failed_hard_gate(self) -> None:
        with self.assertRaises(PolicyViolationError):
            verify_proposal_drafting_gate(
                decision="APPROVED_BID", hard_gate_passed=False, exception_justification=""
            )
        with self.assertRaises(PolicyViolationError):
            verify_proposal_drafting_gate(
                decision="EXCEPTION_APPROVED", hard_gate_passed=False, exception_justification="   "
            )
        # Valid exception with justification passes
        verify_proposal_drafting_gate(
            decision="EXCEPTION_APPROVED",
            hard_gate_passed=False,
            exception_justification="Partnering via consortium agreement.",
        )


if __name__ == "__main__":
    unittest.main()
