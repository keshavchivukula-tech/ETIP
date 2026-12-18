import unittest
from decimal import Decimal

from app.core.exceptions import ValidationError
from app.modules.commercial.pricing_engine import (
    EffortPricingInput,
    calculate_commercial_snapshot,
)


class TestDeterministicPricingEngine(unittest.TestCase):
    def test_exact_decimal_rollup_taxes_and_margin(self) -> None:
        items = [
            EffortPricingInput(
                wbs_item_id="w1",
                description="Backend Build",
                hours=Decimal("100"),
                cost_rate=Decimal("1500.00"),
                bill_rate=Decimal("2500.00"),
            ),
            EffortPricingInput(
                wbs_item_id="w2",
                description="QA",
                hours=Decimal("50"),
                cost_rate=Decimal("1000.00"),
                bill_rate=Decimal("2000.00"),
            ),
        ]
        # total_cost = 150000 + 50000 = 200000.00
        # gross_sell = 250000 + 100000 = 350000.00
        # overhead (10%) = 35000.00
        # contingency (5% of 385000) = 19250.00
        # subtotal = 404250.00
        # discount (10% of 404250) = 40425.00
        # net_sell = 363825.00
        # tax (18% of 363825) = 65488.50
        # total_bid = 429313.50
        # margin = 363825 - 200000 = 163825.00 (45.03%)
        res = calculate_commercial_snapshot(
            items=items,
            pricing_model="FIXED_PRICE",
            currency="INR",
            overhead_pct=Decimal("10"),
            contingency_pct=Decimal("5"),
            discount_pct=Decimal("10"),
            tax_rate_pct=Decimal("18"),
            min_margin_pct=Decimal("20"),
        )
        self.assertEqual(res.total_hours, Decimal("150.00"))
        self.assertEqual(res.total_internal_cost, Decimal("200000.00"))
        self.assertEqual(res.gross_sell_price, Decimal("350000.00"))
        self.assertEqual(res.overhead_amount, Decimal("35000.00"))
        self.assertEqual(res.contingency_amount, Decimal("19250.00"))
        self.assertEqual(res.discount_amount, Decimal("40425.00"))
        self.assertEqual(res.net_sell_price, Decimal("363825.00"))
        self.assertEqual(res.tax_amount, Decimal("65488.50"))
        self.assertEqual(res.total_bid_value, Decimal("429313.50"))
        self.assertEqual(res.gross_margin_amount, Decimal("163825.00"))
        self.assertEqual(res.gross_margin_pct, Decimal("45.03"))
        self.assertFalse(res.below_margin_threshold)

    def test_margin_threshold_boundary(self) -> None:
        # cost = 800.01, sell = 1000.00 => margin = 199.99 / 1000 = 20.00% vs 800.05 => 19.995% -> 20.00%
        low_items = [
            EffortPricingInput("w1", "Task", Decimal("10"), Decimal("80.10"), Decimal("100.00"))
        ]
        # cost = 801.00, sell = 1000.00 => margin = 19.90% < 20.00%
        res = calculate_commercial_snapshot(
            items=low_items,
            pricing_model="T_AND_M",
            currency="USD",
            min_margin_pct=Decimal("20.00"),
        )
        self.assertEqual(res.gross_margin_pct, Decimal("19.90"))
        self.assertTrue(res.below_margin_threshold)

    def test_zero_sell_price_and_invalid_inputs(self) -> None:
        zero_res = calculate_commercial_snapshot(
            items=[EffortPricingInput("w1", "Free", Decimal("10"), Decimal("0"), Decimal("0"))],
            pricing_model="FIXED_PRICE",
            currency="INR",
        )
        self.assertEqual(zero_res.gross_margin_pct, Decimal("0.00"))

        with self.assertRaises(ValidationError):
            calculate_commercial_snapshot(
                items=[EffortPricingInput("w1", "Bad", Decimal("-5"), Decimal("10"), Decimal("20"))],
                pricing_model="FIXED_PRICE",
                currency="INR",
            )


if __name__ == "__main__":
    unittest.main()
