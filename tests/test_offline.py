"""Offline tests: no network, no LLM, no API keys.

    .venv/bin/python -m unittest discover tests
"""

import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import graph_tools
import market_tools
from seed_data import DATA_AS_OF, RELATIONSHIPS, STATUSES


def closes_from_returns(returns, start=100.0):
    day, price = date(2026, 1, 1), start
    closes = {day.isoformat(): price}
    for r in returns:
        day += timedelta(days=1)
        price *= 1 + r
        closes[day.isoformat()] = price
    return closes


class SeedData(unittest.TestCase):
    def test_every_edge_is_sourced_and_has_a_valid_status(self):
        for rel in RELATIONSHIPS:
            self.assertTrue(rel["source_url"].startswith("https://"), rel)
            self.assertIn(rel["status"], STATUSES)

    def test_no_duplicate_edges(self):
        keys = [(r["source"], r["relation"], r["target"], r["date"], r["status"]) for r in RELATIONSHIPS]
        self.assertEqual(len(keys), len(set(keys)))


class Totals(unittest.TestCase):
    def totals(self, company, other):
        out = graph_tools.get_relationships.invoke({"company": company})
        return out["totals_by_counterparty"][other]

    def test_letter_of_intent_is_not_counted(self):
        self.assertEqual(self.totals("Nvidia", "OpenAI")["investment_usd_b"], {"committed": 30})

    def test_conditional_money_stays_apart(self):
        self.assertEqual(
            self.totals("Amazon", "OpenAI")["investment_usd_b"], {"committed": 15, "up_to": 35})

    def test_joint_15b_is_split(self):
        self.assertEqual(self.totals("Microsoft", "Anthropic")["investment_usd_b"], {"up_to": 5})
        self.assertEqual(self.totals("Nvidia", "Anthropic")["investment_usd_b"], {"up_to": 10})


class Freshness(unittest.TestCase):
    def test_warns_only_when_old(self):
        as_of = date.fromisoformat(DATA_AS_OF)
        self.assertNotIn("warning", graph_tools._data_freshness(as_of + timedelta(days=60)))
        self.assertIn("warning", graph_tools._data_freshness(as_of + timedelta(days=61)))


class Graph(unittest.TestCase):
    def test_xai_resolves_to_spacex(self):
        self.assertEqual(graph_tools._resolve("xAI"), "spacex")

    def test_anthropic_is_two_hops_from_openai(self):
        hops = graph_tools.trace_exposure.invoke({"company": "OpenAI"})["exposure_by_hop"]
        entry = next(e for e in hops[2] if e["company"] == "Anthropic")
        for shared in ("Amazon", "Google", "Microsoft", "Nvidia"):
            self.assertIn(shared, entry["reached_through"])


class Sentences(unittest.TestCase):
    def test_every_relation_has_a_sentence(self):
        for rel in RELATIONSHIPS:
            self.assertIn(rel["relation"], graph_tools.RELATION_SENTENCES)

    def test_unfinalized_money_is_not_called_invested(self):
        self.assertIn(
            "Nvidia announced an intention to invest in OpenAI, never finalized (not_final, $100B)",
            graph_tools._links("nvidia", "openai"))

    def test_option_direction_is_explicit(self):
        self.assertIn(
            "OpenAI holds an option to buy shares of AMD (up_to)", graph_tools._links("amd", "openai"))


class Prices(unittest.TestCase):
    def test_nan_closes_are_dropped(self):
        import pandas as pd

        hist = pd.DataFrame(
            {"Close": [1.0, float("nan"), 2.0]}, index=pd.date_range("2026-01-01", periods=3))
        with patch.object(market_tools.yf, "Ticker") as ticker:
            ticker.return_value.history.return_value = hist
            closes = market_tools._daily_closes.__wrapped__("TEST", "5d")
        self.assertEqual(list(closes.values()), [1.0, 2.0])


class PriceImpact(unittest.TestCase):
    def estimate(self, origin_returns, target_returns, target="AMD"):
        series = {"NVDA": closes_from_returns(origin_returns)}
        series[market_tools.TICKERS[graph_tools._resolve(target)]] = closes_from_returns(target_returns)
        with patch.object(market_tools, "_daily_closes", lambda ticker, period: series[ticker]):
            return market_tools.estimate_price_impact.invoke({"origin": "Nvidia", "target": target})

    def test_beta_is_applied_to_the_last_day_not_the_whole_period(self):
        origin = [0.01, -0.02, 0.015, -0.03] * 20 + [-0.04]
        out = self.estimate(origin, [r * 0.5 for r in origin])
        self.assertEqual(out["origin_latest_daily_pct_change"], -4.0)
        self.assertAlmostEqual(out["full_period_beta"], 0.5, places=2)
        self.assertAlmostEqual(out["full_period_estimated_target_daily_pct_change"], -2.0, places=1)

    def test_recent_listing_gets_no_beta(self):
        out = self.estimate([0.01, -0.02] * 9, [0.02, -0.01] * 9, target="Anthropic")
        self.assertFalse(out["estimate_possible"])
        self.assertNotIn("full_period_beta", out)

    def test_private_company_gets_no_estimate(self):
        out = market_tools.estimate_price_impact.invoke({"origin": "OpenAI", "target": "Nvidia"})
        self.assertFalse(out["estimate_possible"])


if __name__ == "__main__":
    unittest.main()
