import unittest

from app.core.exceptions import ConflictError
from app.modules.tenders.state_machine import TenderStatus, validate_transition


class TestTenderStateMachine(unittest.TestCase):
    def test_valid_happy_path_transitions(self) -> None:
        path = [
            (TenderStatus.INTAKE, TenderStatus.DOCS_PROCESSED),
            (TenderStatus.DOCS_PROCESSED, TenderStatus.ANALYSIS_REVIEW),
            (TenderStatus.ANALYSIS_REVIEW, TenderStatus.BID_ASSESSMENT),
            (TenderStatus.BID_ASSESSMENT, TenderStatus.PROPOSAL_DRAFTING),
            (TenderStatus.PROPOSAL_DRAFTING, TenderStatus.COMMERCIAL_PRICING),
            (TenderStatus.COMMERCIAL_PRICING, TenderStatus.IN_APPROVAL),
            (TenderStatus.IN_APPROVAL, TenderStatus.APPROVED),
            (TenderStatus.APPROVED, TenderStatus.SUBMITTED),
            (TenderStatus.SUBMITTED, TenderStatus.WON),
        ]
        for current, target in path:
            validate_transition(current, target)

    def test_invalid_skip_from_intake_to_drafting_rejected(self) -> None:
        with self.assertRaises(ConflictError):
            validate_transition(TenderStatus.INTAKE, TenderStatus.PROPOSAL_DRAFTING)

    def test_terminal_states_disallow_transitions(self) -> None:
        for terminal in (
            TenderStatus.NO_BID,
            TenderStatus.WON,
            TenderStatus.LOST,
            TenderStatus.CANCELLED,
        ):
            with self.assertRaises(ConflictError):
                validate_transition(terminal, TenderStatus.PROPOSAL_DRAFTING)


if __name__ == "__main__":
    unittest.main()
