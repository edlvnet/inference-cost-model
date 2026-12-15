"""Checks that the model reproduces the figures published in the article.

Run: python3 -m unittest discover -s tests -v
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from inference_cost import (  # noqa: E402
    break_even_utilization,
    cost_per_million,
    load_inputs,
    tokens_per_hour,
    unit_hourly_cost,
)


class TestIdentities(unittest.TestCase):
    def test_tokens_per_hour(self):
        self.assertEqual(tokens_per_hour(1), 3600)
        self.assertEqual(tokens_per_hour(87444), 314_798_400)

    def test_unit_cost_scales_with_gpu_count(self):
        self.assertEqual(unit_hourly_cost(6.69, 8), 53.52)
        self.assertEqual(unit_hourly_cost(2.0), 2.0)

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            tokens_per_hour(0)
        with self.assertRaises(ValueError):
            break_even_utilization(53.52, 87444, 0)


class TestArticleFigures(unittest.TestCase):
    """The four numbers the article prints must fall out of the published inputs."""

    @classmethod
    def setUpClass(cls):
        data = load_inputs()
        server, interactive = data["serving"][0], data["serving"][1]
        cls.unit = unit_hourly_cost(server["gpu_hour_usd"], server["gpus"])
        cls.cpm_server = cost_per_million(cls.unit, server["tokens_per_second"])
        cls.cpm_interactive = cost_per_million(cls.unit, interactive["tokens_per_second"])

    def test_cost_per_million_server_limit(self):
        self.assertAlmostEqual(self.cpm_server, 0.17, places=2)

    def test_cost_per_million_interactive_limit(self):
        self.assertAlmostEqual(self.cpm_interactive, 1.13, places=2)

    def test_latency_swing_is_6_6x(self):
        self.assertAlmostEqual(self.cpm_interactive / self.cpm_server, 6.6, delta=0.1)

    def test_break_even_band_16_to_28_percent(self):
        # The source analysis quotes break-even in this band against the per-token
        # prices it compared. Reproducing the band fixes the API-price range used.
        low_api, high_api = 1.06, 0.61
        self.assertAlmostEqual(
            break_even_utilization(self.unit, 87444, low_api), 0.16, delta=0.01
        )
        self.assertAlmostEqual(
            break_even_utilization(self.unit, 87444, high_api), 0.28, delta=0.01
        )

    def test_interactive_limit_never_breaks_even_in_band(self):
        for api in (0.61, 1.06):
            self.assertGreater(break_even_utilization(self.unit, 13155, api), 1.0)


class TestDatasetIntegrity(unittest.TestCase):
    def test_capex_periods_are_labelled(self):
        """The four filings mix 3-month and 9-month columns; never sum them blindly."""
        data = load_inputs()
        periods = {row["period"] for row in data["capex"]}
        self.assertGreater(len(periods), 1)
        self.assertTrue(any("3 months" in p for p in periods))
        self.assertTrue(any("9 months" in p for p in periods))

    def test_every_record_carries_a_source(self):
        data = load_inputs()
        for section in ("serving", "capex", "price_decline", "utilization"):
            for row in data[section]:
                self.assertTrue(row.get("source"), f"{section} row missing source: {row}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
