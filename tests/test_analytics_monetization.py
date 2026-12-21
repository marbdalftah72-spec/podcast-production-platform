import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from podcast_platform.analytics import AnalyticsService
from podcast_platform.monetization import MonetizationService, cpm_revenue
from podcast_platform.validation import ConflictError


class TestAnalytics(unittest.TestCase):
    def setUp(self):
        self.analytics = AnalyticsService()
        self.analytics.record("episode-1", "2026-01-06", 800, "US", "web", 520)
        self.analytics.record("episode-1", "2026-01-07", 600, "EG", "app", 360)
        self.analytics.record("episode-2", "2026-01-13", 1000, "US", "web", 700)

    def test_totals_and_completion(self):
        self.assertEqual(self.analytics.total_downloads(), 2400)
        self.assertEqual(self.analytics.total_downloads("episode-1"), 1400)
        self.assertAlmostEqual(self.analytics.completion_rate("episode-2"), 70.0)

    def test_breakdowns_and_top(self):
        by_platform = self.analytics.breakdown("platform")
        self.assertEqual(by_platform["web"]["downloads"], 1800)
        self.assertEqual(self.analytics.top_episodes(1)[0]["episode_id"], "episode-1")
        self.assertEqual(self.analytics.best_day()["downloads"], 1000)

    def test_series_growth_retention(self):
        self.assertEqual(len(self.analytics.daily_series()), 3)
        self.assertEqual(len(self.analytics.weekly_totals()), 2)
        self.assertIn("change_percent", self.analytics.growth())
        curve = self.analytics.retention_estimate()
        self.assertEqual(curve[-1]["checkpoint_percent"], 100)
        self.assertLess(curve[-1]["retained_percent"], curve[0]["retained_percent"])

    def test_summary_and_validation(self):
        summary = self.analytics.summary()
        self.assertEqual(summary["episodes_tracked"], 2)
        with self.assertRaises(ValueError):
            self.analytics.record("episode-1", "2026-01-08", 10, completed=20)


class TestMonetization(unittest.TestCase):
    def setUp(self):
        self.money = MonetizationService()
        self.sponsor = self.money.create_sponsor(
            "Northwind Audio", contact_email="ads@example.com",
            cpm_rate=25.0, budget=1000.0)

    def test_cpm_revenue(self):
        self.assertEqual(cpm_revenue(12000, 25.0), 300.0)
        self.assertEqual(cpm_revenue(0, 25.0), 0.0)

    def test_book_and_record(self):
        slot = self.money.book_slot("episode-1", self.sponsor.id, "pre-roll", 30, 60)
        self.money.record_impressions(slot.id, 12000)
        self.assertEqual(slot.revenue, 300.0)
        self.assertEqual(self.sponsor.remaining_budget, 700.0)
        self.assertEqual(self.money.total_revenue(), 300.0)
        self.assertEqual(self.money.effective_cpm(self.sponsor.id), 25.0)

    def test_overlap_and_budget_guards(self):
        self.money.book_slot("episode-1", self.sponsor.id, "pre-roll", 30, 60)
        with self.assertRaises(ConflictError):
            self.money.book_slot("episode-1", self.sponsor.id, "mid-roll", 60, 60)
        slot = self.money.book_slot("episode-2", self.sponsor.id, "pre-roll", 0, 60)
        with self.assertRaises(ConflictError):
            self.money.record_impressions(slot.id, 100000)

    def test_invoice_and_forecast(self):
        slot = self.money.book_slot("episode-1", self.sponsor.id, "mid-roll", 900, 60)
        self.money.record_impressions(slot.id, 4000)
        invoice = self.money.invoice(self.sponsor.id, "INV-100")
        self.assertEqual(invoice["total"], 100.0)
        self.assertEqual(invoice["lines"][0]["position"], "mid-roll")
        forecast = self.money.forecast_revenue(5000, 4, 20.0, slots_per_episode=2)
        self.assertEqual(forecast["expected_impressions"], 40000)
        self.assertEqual(forecast["expected_revenue"], 800.0)

    def test_inactive_sponsor_cannot_book(self):
        self.money.deactivate_sponsor(self.sponsor.id)
        with self.assertRaises(ConflictError):
            self.money.book_slot("episode-1", self.sponsor.id)


if __name__ == "__main__":
    unittest.main()
