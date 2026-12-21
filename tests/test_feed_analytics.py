"""Isolated AGRI-04D1 analytics acceptance."""

import unittest
from contextlib import closing
from datetime import date, timedelta

import test_security_http as harness

from agri_core.adjustment import AdjustmentRegistry
from agri_core.database import open_database
from agri_core.feed_analytics import FeedAnalytics


class FeedAnalyticsTests(unittest.TestCase):
    setUpClass = classmethod(
        harness.SecurityHttpTests.setUpClass.__func__
    )

    stop_server = classmethod(
        harness.SecurityHttpTests.stop_server.__func__
    )

    def setUp(self):
        from uuid import uuid4

        self.db = open_database(self.db_path)
        self.addCleanup(self.db.close)

        self.registry = AdjustmentRegistry(self.db)
        self.analytics = FeedAnalytics(self.db)

        self.identifier = str(uuid4())

        self.item = self.registry.register_item(
            self.farm,
            self.identifier,
            "Analytics synthetic feed",
            10,
        )

    def opening(self, grams=1000, cost=2000):
        return self.registry.receive(
            self.farm,
            self.item,
            "2026-01-01",
            grams,
            cost,
            "opening",
        )

    def feeding(self, when, grams):
        return self.registry.issue(
            self.farm,
            self.item,
            when,
            grams,
            "feeding",
        )

    def item_report(self, start="2026-01-01", end="2026-01-31"):
        report = self.analytics.expenditure(
            self.farm, start, end
        )

        return next(
            row for row in report["items"]
            if row["item_id"] == self.item
        )

    def test_01_purchase_expenditure(self):
        supplier = self.registry.register_supplier(
            self.farm, self.identifier
        )

        self.opening()

        self.registry.receive(
            self.farm,
            self.item,
            "2026-01-02",
            100,
            300,
            "purchase",
            supplier,
        )

        result = self.item_report()

        self.assertEqual(
            result["purchase_expenditure_ugx"], 300
        )

    def test_02_feeding_fifo_cost(self):
        self.opening()
        self.feeding("2026-01-02", 100)

        result = self.item_report()

        self.assertEqual(result["feeding_grams"], 100)
        self.assertEqual(result["feeding_cost_ugx"], 200)

    def test_03_waste_cost(self):
        self.opening()

        self.registry.issue(
            self.farm,
            self.item,
            "2026-01-02",
            50,
            "waste",
        )

        result = self.item_report()

        self.assertEqual(result["waste_grams"], 50)
        self.assertEqual(result["waste_cost_ugx"], 100)
        self.assertEqual(result["feeding_cost_ugx"], 0)

    def test_04_date_filter(self):
        self.opening()
        self.feeding("2026-01-02", 100)
        self.feeding("2026-01-03", 200)

        result = self.item_report(
            "2026-01-03", "2026-01-03"
        )

        self.assertEqual(result["feeding_grams"], 200)
        self.assertEqual(result["feeding_cost_ugx"], 400)

    def test_05_correction_losses(self):
        self.opening()

        self.registry.correct_count(
            self.farm,
            self.item,
            self.identifier,
            "2026-01-02",
            1000,
            900,
            "Synthetic shortage",
        )

        result = self.item_report()

        self.assertEqual(result["inventory_loss_ugx"], 200)
        self.assertEqual(result["feeding_cost_ugx"], 0)
        self.assertEqual(result["waste_cost_ugx"], 0)

    def test_06_correction_gains(self):
        self.opening()

        self.registry.correct_count(
            self.farm,
            self.item,
            self.identifier,
            "2026-01-02",
            1000,
            1100,
            "Synthetic gain",
            250,
        )

        result = self.item_report()

        self.assertEqual(result["inventory_gain_ugx"], 250)
        self.assertEqual(result["purchase_expenditure_ugx"], 0)

    def test_07_inventory_valuation(self):
        self.opening()
        self.feeding("2026-01-02", 100)

        result = self.analytics.inventory(self.farm)

        item = next(
            row for row in result["items"]
            if row["item_id"] == self.item
        )

        self.assertEqual(item["quantity_grams"], 900)
        self.assertEqual(item["value_ugx"], 1800)

        self.assertEqual(
            result["inventory_value_ugx"],
            sum(row["value_ugx"] for row in result["items"]),
        )

    def test_08_no_consumption(self):
        self.opening()

        result = self.analytics.forecast(
            self.farm, self.item, "2026-01-30"
        )

        self.assertEqual(
            result["forecast_status"],
            "no_recorded_consumption",
        )

        self.assertIsNone(result["estimated_days_remaining"])

    def test_09_insufficient_history(self):
        self.opening()
        self.feeding("2026-01-02", 100)

        result = self.analytics.forecast(
            self.farm, self.item, "2026-01-03"
        )

        self.assertEqual(
            result["forecast_status"],
            "insufficient_history",
        )

        self.assertIsNone(result["estimated_days_remaining"])

    def test_10_forecast_estimate(self):
        self.opening()

        for offset in range(1, 10):
            current = date(2026, 1, 1) + timedelta(days=offset)
            self.feeding(current.isoformat(), 100)

        result = self.analytics.forecast(
            self.farm,
            self.item,
            "2026-01-10",
            lookback_days=10,
        )

        self.assertEqual(result["forecast_status"], "estimated")
        self.assertEqual(result["stock_grams"], 100)
        self.assertEqual(
            result["average_daily_depletion_grams"], 90.0
        )
        self.assertEqual(result["estimated_days_remaining"], 1.11)
        self.assertTrue(result["reorder_alert"])

    def test_11_daily_series(self):
        self.opening()
        self.feeding("2026-01-02", 100)

        result = self.analytics.daily_consumption(
            self.farm,
            self.item,
            "2026-01-01",
            "2026-01-03",
        )

        self.assertEqual(
            [row["feeding_grams"] for row in result["items"]],
            [0, 100, 0],
        )

    def test_12_farm_isolation(self):
        with self.assertRaises(ValueError):
            self.analytics.forecast(
                self.other,
                self.item,
                "2026-01-30",
            )

        result = self.analytics.inventory(self.other)

        self.assertNotIn(
            self.item,
            [row["item_id"] for row in result["items"]],
        )

    def test_13_invalid_ranges(self):
        for start, end in (
            ("2026-02-30", "2026-03-01"),
            ("2026-01-02", "2026-01-01"),
            ("2000-01-01", "2026-01-01"),
        ):
            with self.subTest(start=start, end=end):
                with self.assertRaises(ValueError):
                    self.analytics.expenditure(
                        self.farm, start, end
                    )

    def test_14_historical_forecast_rejected(self):
        self.opening()
        self.feeding("2026-01-20", 100)

        with self.assertRaises(ValueError):
            self.analytics.forecast(
                self.farm,
                self.item,
                "2026-01-10",
            )

    def test_15_mixing_not_new_expenditure(self):
        self.opening()

        output = self.registry.register_item(
            self.farm,
            self.identifier + "-out",
            "Synthetic mixed feed",
        )

        recipe = self.registry.register_recipe(
            self.farm,
            self.identifier,
            output,
            {self.item: 100},
        )

        before = self.analytics.expenditure(
            self.farm,
            "2026-01-01",
            "2026-01-31",
        )["totals"]

        self.registry.mix(
            self.farm,
            recipe,
            self.identifier,
            "2026-01-02",
            90,
        )

        after = self.analytics.expenditure(
            self.farm,
            "2026-01-01",
            "2026-01-31",
        )["totals"]

        self.assertEqual(
            after["purchase_expenditure_ugx"],
            before["purchase_expenditure_ugx"],
        )

        self.assertEqual(
            after["production_transfer_cost_ugx"]
            - before["production_transfer_cost_ugx"],
            200,
        )

        self.assertEqual(
            after["production_loss_grams"]
            - before["production_loss_grams"],
            10,
        )

        self.assertEqual(
            after["recorded_depletion_cost_ugx"],
            before["recorded_depletion_cost_ugx"],
        )

    def test_16_mixing_forecast(self):
        self.opening()

        output = self.registry.register_item(
            self.farm,
            self.identifier + "-out",
            "Forecast mixed feed",
        )

        recipe = self.registry.register_recipe(
            self.farm,
            self.identifier,
            output,
            {self.item: 100},
        )

        for offset in range(1, 4):
            self.registry.mix(
                self.farm,
                recipe,
                self.identifier + str(offset),
                f"2026-01-0{offset + 1}",
                90,
            )

        result = self.analytics.forecast(
            self.farm,
            self.item,
            "2026-01-10",
            lookback_days=10,
        )

        self.assertEqual(result["mixing_grams"], 300)
        self.assertEqual(result["feeding_grams"], 0)
        self.assertEqual(
            result["average_daily_depletion_grams"], 30.0
        )
        self.assertEqual(result["estimated_days_remaining"], 23.33)

    def test_17_read_only(self):
        self.opening()

        before = list(self.db.iterdump())

        self.analytics.inventory(self.farm)

        self.analytics.expenditure(
            self.farm,
            "2026-01-01",
            "2026-01-31",
        )

        self.analytics.forecast(
            self.farm,
            self.item,
            "2026-01-31",
        )

        self.analytics.daily_consumption(
            self.farm,
            self.item,
            "2026-01-01",
            "2026-01-31",
        )

        after = list(self.db.iterdump())

        self.assertEqual(before, after)

    def test_18_empty_stock_alert(self):
        result = self.analytics.forecast(
            self.farm,
            self.item,
            "2026-01-31",
        )

        self.assertTrue(result["low_stock"])
        self.assertTrue(result["reorder_alert"])
        self.assertIsNone(result["estimated_days_remaining"])

    def test_19_invalid_forecast_parameters(self):
        for value in (True, 0, 6, 366, "30"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.analytics.forecast(
                        self.farm,
                        self.item,
                        "2026-01-31",
                        lookback_days=value,
                    )

    def test_20_database_integrity(self):
        self.assertEqual(
            self.db.execute("PRAGMA user_version").fetchone()[0],
            11,
        )

        self.assertEqual(
            self.db.execute("PRAGMA integrity_check").fetchone()[0],
            "ok",
        )

        self.assertEqual(
            self.db.execute("PRAGMA foreign_key_check").fetchall(),
            [],
        )