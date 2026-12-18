import unittest

from app.modules.reporting.analytics import TenderOutcomeSample, compute_history_kpis


class TestReportingAnalytics(unittest.TestCase):
    def test_compute_history_kpis(self) -> None:
        samples = [
            TenderOutcomeSample(status="WON", outcome="WON"),
            TenderOutcomeSample(status="WON", outcome="WON"),
            TenderOutcomeSample(status="LOST", outcome="LOST"),
            TenderOutcomeSample(status="NO_BID", outcome="NO_BID"),
            TenderOutcomeSample(status="IN_APPROVAL", outcome=None),
            TenderOutcomeSample(status="CANCELLED", outcome="CANCELLED"),
        ]
        kpis = compute_history_kpis(samples)
        self.assertEqual(kpis.total_tenders, 6)
        self.assertEqual(kpis.active_count, 1)
        self.assertEqual(kpis.won_count, 2)
        self.assertEqual(kpis.lost_count, 1)
        self.assertEqual(kpis.no_bid_count, 1)
        self.assertEqual(kpis.win_rate_pct, 66.67)

    def test_zero_decided_bids_returns_zero_win_rate(self) -> None:
        kpis = compute_history_kpis([TenderOutcomeSample(status="INTAKE", outcome=None)])
        self.assertEqual(kpis.win_rate_pct, 0.0)


if __name__ == "__main__":
    unittest.main()
