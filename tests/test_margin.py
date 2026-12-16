"""The margin figures printed in the A6 article must fall out of published list prices."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from margin import cost_per_call, cost_per_task, gross_margin, revenue_to_inference  # noqa: E402

IN_TOK, OUT_TOK, IN_PRICE, OUT_PRICE, PRICE = 12_000, 800, 3.0, 15.0, 0.85


class TestArticleFigures(unittest.TestCase):
    def setUp(self):
        self.call = cost_per_call(IN_TOK, OUT_TOK, IN_PRICE, OUT_PRICE)

    def test_cost_per_call(self):
        # (12,000 × $3 + 800 × $15) / 1e6 = $0.048
        self.assertAlmostEqual(self.call, 0.048, places=6)

    def test_single_call_looks_like_saas(self):
        gm = gross_margin(self.call, PRICE)
        self.assertAlmostEqual(gm, 0.944, delta=0.001)

    def test_four_calls_lands_near_saas(self):
        gm = gross_margin(cost_per_task(self.call, 4), PRICE)
        self.assertAlmostEqual(gm, 0.774, delta=0.001)

    def test_agentic_loop_eight_calls(self):
        t = cost_per_task(self.call, 8)
        self.assertAlmostEqual(t, 0.384, places=6)
        self.assertAlmostEqual(gross_margin(t, PRICE), 0.548, delta=0.001)

    def test_revenue_to_inference_ratio(self):
        self.assertAlmostEqual(revenue_to_inference(PRICE, cost_per_task(self.call, 8)), 2.2, delta=0.05)

    def test_price_needed_for_75_percent(self):
        self.assertAlmostEqual(cost_per_task(self.call, 8) / 0.25, 1.536, places=3)

    def test_cached_prefix_recovers_margin(self):
        # 60% of the prompt is a cache hit billed at 10% of the input rate:
        # (4,800×$3 + 7,200×$0.30 + 800×$15)/1e6 = $0.02856 per call
        cached = cost_per_call(IN_TOK * 0.4, OUT_TOK, IN_PRICE, OUT_PRICE) + cost_per_call(IN_TOK * 0.6, 0, IN_PRICE * 0.1, OUT_PRICE)
        self.assertAlmostEqual(cached, 0.02856, places=5)
        self.assertAlmostEqual(gross_margin(cost_per_task(cached, 8), PRICE), 0.731, delta=0.002)

    def test_rejects_zero_price(self):
        with self.assertRaises(ValueError):
            gross_margin(0.1, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
