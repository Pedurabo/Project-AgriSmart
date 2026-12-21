"""Integrated feed lifecycle and financial conservation acceptance."""

import unittest
from contextlib import closing
from urllib.parse import urlencode
from uuid import uuid4

import test_security_http as harness

from agri_core.adjustment import AdjustmentRegistry
from agri_core.database import open_database
from agri_core.feed_analytics import FeedAnalytics


class FeedIntegratedTests(unittest.TestCase):
    setUpClass = classmethod(
        harness.SecurityHttpTests.setUpClass.__func__
    )

    stop_server = classmethod(
        harness.SecurityHttpTests.stop_server.__func__
    )

    request = harness.SecurityHttpTests.request

    def setUp(self):
        self.identifier = str(uuid4())

        self.db = open_database(self.db_path)
        self.addCleanup(self.db.close)

        self.registry = AdjustmentRegistry(self.db)
        self.analytics = FeedAnalytics(self.db)

        self.maize = self.registry.register_item(
            self.farm,
            self.identifier + "-maize",
            "Integrated synthetic maize",
            10000,
        )

        self.bran = self.registry.register_item(
            self.farm,
            self.identifier + "-bran",
            "Integrated synthetic bran",
            5000,
        )

        self.mixed = self.registry.register_item(
            self.farm,
            self.identifier + "-mixed",
            "Integrated synthetic mixed feed",
            10000,
        )

        self.supplier = self.registry.register_supplier(
            self.farm,
            self.identifier,
        )

    def purchase(self):
        self.registry.receive(
            self.farm,
            self.maize,
            "2026-01-01",
            100000,
            200000,
            "purchase",
            self.supplier,
        )

        self.registry.receive(
            self.farm,
            self.bran,
            "2026-01-01",
            50000,
            50000,
            "purchase",
            self.supplier,
        )

    def production(self):
        recipe = self.registry.register_recipe(
            self.farm,
            self.identifier,
            self.mixed,
            {
                self.maize: 20000,
                self.bran: 10000,
            },
        )

        return self.registry.mix(
            self.farm,
            recipe,
            self.identifier,
            "2026-01-02",
            28000,
        )

    def depletion(self):
        for when, quantity in (
            ("2026-01-03", 5600),
            ("2026-01-04", 4200),
            ("2026-01-05", 4200),
        ):
            self.registry.issue(
                self.farm,
                self.mixed,
                when,
                quantity,
                "feeding",
            )

        self.registry.issue(
            self.farm,
            self.mixed,
            "2026-01-06",
            2800,
            "waste",
        )

        return self.registry.correct_count(
            self.farm,
            self.mixed,
            self.identifier,
            "2026-01-07",
            11200,
            8400,
            "Synthetic physical shortage",
        )

    def lifecycle(self):
        self.purchase()
        batch = self.production()
        correction = self.depletion()
        return batch, correction

    def report(self):
        return self.analytics.expenditure(
            self.farm,
            "2026-01-01",
            "2026-01-31",
        )

    def item_reports(self):
        return {
            row["item_id"]: row
            for row in self.report()["items"]
        }

    def path(self, suffix, params=None, farm=None):
        result = (
            f"/api/v1/farms/{farm or self.farm}"
            f"/feed/analytics{suffix}"
        )

        if params:
            result += "?" + urlencode(params)

        return result

    def period(self):
        return {
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
        }

    def test_01_complete_financial_conservation(self):
        batch, correction = self.lifecycle()

        self.assertEqual(batch["input_grams"], 30000)
        self.assertEqual(batch["output_grams"], 28000)
        self.assertEqual(batch["loss_grams"], 2000)
        self.assertEqual(batch["cost_ugx"], 50000)

        self.assertEqual(correction["delta_grams"], -2800)
        self.assertEqual(correction["cost_ugx"], 5000)

        reports = self.item_reports()

        purchased = sum(
            reports[item]["purchase_expenditure_ugx"]
            for item in (self.maize, self.bran, self.mixed)
        )

        mixed = reports[self.mixed]

        self.assertEqual(purchased, 250000)
        self.assertEqual(mixed["purchase_expenditure_ugx"], 0)
        self.assertEqual(mixed["feeding_cost_ugx"], 25000)
        self.assertEqual(mixed["waste_cost_ugx"], 5000)
        self.assertEqual(mixed["inventory_loss_ugx"], 5000)

        remaining = sum(
            self.registry.stock(
                self.farm, item
            )["value_ugx"]
            for item in (self.maize, self.bran, self.mixed)
        )

        self.assertEqual(remaining, 215000)

        self.assertEqual(
            purchased,
            remaining
            + mixed["feeding_cost_ugx"]
            + mixed["waste_cost_ugx"]
            + mixed["inventory_loss_ugx"],
        )

    def test_02_quantity_conservation(self):
        self.lifecycle()

        maize = self.registry.stock(
            self.farm, self.maize
        )

        bran = self.registry.stock(
            self.farm, self.bran
        )

        mixed = self.registry.stock(
            self.farm, self.mixed
        )

        self.assertEqual(maize["quantity_grams"], 80000)
        self.assertEqual(bran["quantity_grams"], 40000)
        self.assertEqual(mixed["quantity_grams"], 8400)

        remaining = (
            maize["quantity_grams"]
            + bran["quantity_grams"]
            + mixed["quantity_grams"]
        )

        self.assertEqual(remaining, 128400)

        self.assertEqual(
            150000,
            remaining + 2000 + 14000 + 2800 + 2800,
        )

    def test_03_production_not_double_counted(self):
        self.purchase()

        before = self.report()["totals"]

        self.production()

        after = self.report()["totals"]

        self.assertEqual(
            after["purchase_expenditure_ugx"],
            before["purchase_expenditure_ugx"],
        )

        self.assertEqual(
            after["recorded_depletion_cost_ugx"],
            before["recorded_depletion_cost_ugx"],
        )

        self.assertEqual(
            after["production_transfer_cost_ugx"]
            - before["production_transfer_cost_ugx"],
            50000,
        )

    def test_04_forecast_after_full_lifecycle(self):
        self.lifecycle()

        result = self.analytics.forecast(
            self.farm,
            self.mixed,
            "2026-01-11",
            lookback_days=10,
            reorder_days=7,
        )

        self.assertEqual(result["forecast_status"], "estimated")
        self.assertEqual(result["observed_days"], 10)
        self.assertEqual(result["active_consumption_days"], 3)
        self.assertEqual(result["feeding_grams"], 14000)
        self.assertEqual(result["stock_grams"], 8400)

        self.assertEqual(
            result["average_daily_depletion_grams"],
            1400.0,
        )

        self.assertEqual(
            result["estimated_days_remaining"],
            6.0,
        )

        self.assertTrue(result["reorder_alert"])

    def test_05_http_matches_domain_financial_report(self):
        self.lifecycle()

        expected = self.report()

        status, result = self.request(
            self.path("/expenditure", self.period()),
            self.owner,
        )

        self.assertEqual(status, 200, result)
        self.assertEqual(result, expected)

    def test_06_http_matches_domain_inventory(self):
        self.lifecycle()

        expected = self.analytics.inventory(self.farm)

        status, result = self.request(
            self.path("/inventory"),
            self.viewer,
        )

        self.assertEqual(status, 200, result)
        self.assertEqual(result, expected)

    def test_07_http_matches_domain_forecast(self):
        self.lifecycle()

        params = {
            "as_of_date": "2026-01-11",
            "lookback_days": 10,
            "reorder_days": 7,
        }

        expected = self.analytics.forecast(
            self.farm,
            self.mixed,
            **params,
        )

        status, result = self.request(
            self.path(
                f"/items/{self.mixed}/forecast",
                params,
            ),
            self.worker,
        )

        self.assertEqual(status, 200, result)
        self.assertEqual(result, expected)

    def test_08_http_matches_daily_consumption(self):
        self.lifecycle()

        expected = self.analytics.daily_consumption(
            self.farm,
            self.mixed,
            "2026-01-01",
            "2026-01-07",
        )

        status, result = self.request(
            self.path(
                f"/items/{self.mixed}/consumption",
                {
                    "start_date": "2026-01-01",
                    "end_date": "2026-01-07",
                },
            ),
            self.viewer,
        )

        self.assertEqual(status, 200, result)
        self.assertEqual(result, expected)

        self.assertEqual(
            sum(row["feeding_grams"] for row in result["items"]),
            14000,
        )

        self.assertEqual(
            sum(row["waste_grams"] for row in result["items"]),
            2800,
        )

    def test_09_integrated_farm_isolation(self):
        self.lifecycle()

        status, _ = self.request(
            self.path(
                "/inventory",
                farm=self.other,
            ),
            self.owner,
        )

        self.assertEqual(status, 403)

        status, _ = self.request(
            self.path("/inventory"),
            self.maintainer,
        )

        self.assertEqual(status, 403)

        status, _ = self.request(
            self.path("/inventory")
        )

        self.assertEqual(status, 401)

        other = self.analytics.inventory(self.other)

        foreign_ids = {
            row["item_id"]
            for row in other["items"]
        }

        self.assertFalse(
            foreign_ids & {
                self.maize,
                self.bran,
                self.mixed,
            }
        )

    def test_10_failed_issue_preserves_financial_state(self):
        self.lifecycle()

        before = list(self.db.iterdump())

        with self.assertRaises(ValueError):
            self.registry.issue(
                self.farm,
                self.mixed,
                "2026-01-08",
                999999,
                "feeding",
            )

        self.assertEqual(
            before,
            list(self.db.iterdump()),
        )

    def test_11_persistence_after_reopen(self):
        self.lifecycle()

        expected = {
            item: self.registry.stock(self.farm, item)
            for item in (self.maize, self.bran, self.mixed)
        }

        with closing(open_database(self.db_path)) as reopened:
            registry = AdjustmentRegistry(reopened)

            actual = {
                item: registry.stock(self.farm, item)
                for item in (self.maize, self.bran, self.mixed)
            }

            self.assertEqual(actual, expected)

    def test_12_integrated_database_integrity(self):
        self.lifecycle()

        before = list(self.db.iterdump())

        status, result = self.request(
            self.path("/expenditure", self.period()),
            self.viewer,
        )

        self.assertEqual(status, 200, result)

        self.assertEqual(
            before,
            list(self.db.iterdump()),
        )

        self.assertEqual(
            self.db.execute(
                "PRAGMA user_version"
            ).fetchone()[0],
            14,
        )

        self.assertEqual(
            self.db.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0],
            "ok",
        )

        self.assertEqual(
            self.db.execute(
                "PRAGMA foreign_key_check"
            ).fetchall(),
            [],
        )