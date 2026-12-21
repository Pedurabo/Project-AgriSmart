"""Live loopback acceptance for authenticated feed analytics."""

import unittest
from contextlib import closing
from datetime import date, timedelta
from urllib.parse import urlencode
from uuid import uuid4

import test_security_http as harness

from agri_api.feed_analytics_routes import ANALYTICS_READ_ROUTES
from agri_api.feed_routes import FEED_READ_ROUTES, FEED_WRITE_ROUTES
from agri_api.security import READ_ROUTES, WRITE_ROUTES, create_secure_app
from agri_core.adjustment import AdjustmentRegistry
from agri_core.database import open_database


class FeedAnalyticsHttpTests(unittest.TestCase):
    setUpClass = classmethod(
        harness.SecurityHttpTests.setUpClass.__func__
    )

    stop_server = classmethod(
        harness.SecurityHttpTests.stop_server.__func__
    )

    request = harness.SecurityHttpTests.request

    def setUp(self):
        self.identifier = str(uuid4())

        with closing(open_database(self.db_path)) as db:
            registry = AdjustmentRegistry(db)

            self.item = registry.register_item(
                self.farm,
                self.identifier,
                "Synthetic analytics feed",
                10,
            )

    def path(self, suffix, farm=None, params=None):
        result = (
            f"/api/v1/farms/{farm or self.farm}"
            f"/feed/analytics{suffix}"
        )

        if params:
            result += "?" + urlencode(params)

        return result

    def call(self, suffix, params=None, token=None, farm=None):
        return self.request(
            self.path(suffix, farm, params),
            self.owner if token is None else token,
        )

    def period(self):
        return {
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
        }

    def forecast_params(self):
        return {
            "as_of_date": "2026-01-31",
            "lookback_days": 30,
            "reorder_days": 7,
        }

    def endpoints(self):
        return [
            ("/expenditure", self.period()),
            ("/inventory", None),
            (
                f"/items/{self.item}/forecast",
                self.forecast_params(),
            ),
            (
                f"/items/{self.item}/consumption",
                self.period(),
            ),
        ]

    def opening(self, quantity=1000, cost=2000):
        with closing(open_database(self.db_path)) as db:
            registry = AdjustmentRegistry(db)

            registry.receive(
                self.farm,
                self.item,
                "2026-01-01",
                quantity,
                cost,
                "opening",
            )

    def issue(self, when, quantity, purpose="feeding"):
        with closing(open_database(self.db_path)) as db:
            return AdjustmentRegistry(db).issue(
                self.farm,
                self.item,
                when,
                quantity,
                purpose,
            )

    def test_01_route_contract(self):
        app = create_secure_app(self.db_path, self.store)

        analytics_actual = {
            (method, route.path)
            for route in app.routes
            if "/feed/analytics/" in route.path
            for method in route.methods
        }

        analytics_expected = {
            ("GET", path)
            for path in ANALYTICS_READ_ROUTES
        }

        self.assertEqual(
            analytics_actual,
            analytics_expected,
        )

        self.assertEqual(len(analytics_actual), 4)

        self.assertTrue(
            ANALYTICS_READ_ROUTES <= READ_ROUTES
        )

        self.assertFalse(
            ANALYTICS_READ_ROUTES & WRITE_ROUTES
        )

        # Independently verify the complete feed API contract.
        combined_actual = {
            (method, route.path)
            for route in app.routes
            if "/feed/" in route.path
            for method in route.methods
        }

        combined_expected = {
            ("GET", path)
            for path in FEED_READ_ROUTES
        } | {
            ("POST", path)
            for path in FEED_WRITE_ROUTES
        } | analytics_expected

        self.assertEqual(
            combined_actual,
            combined_expected,
        )

        self.assertEqual(len(combined_actual), 19)

        self.assertEqual(
            sum(
                method == "GET"
                for method, path in combined_actual
            ),
            12,
        )

        self.assertEqual(
            sum(
                method == "POST"
                for method, path in combined_actual
            ),
            7,
        )

        self.assertTrue(
            FEED_READ_ROUTES <= READ_ROUTES
        )

        self.assertTrue(
            FEED_WRITE_ROUTES <= WRITE_ROUTES
        )

    def test_02_owner_access(self):
        for suffix, params in self.endpoints():
            with self.subTest(suffix=suffix):
                status, result = self.call(suffix, params)

                self.assertEqual(status, 200, result)
                self.assertEqual(result["farm_id"], self.farm)

    def test_03_worker_access(self):
        for suffix, params in self.endpoints():
            with self.subTest(suffix=suffix):
                status, result = self.call(
                    suffix, params, token=self.worker
                )

                self.assertEqual(status, 200, result)

    def test_04_viewer_access(self):
        for suffix, params in self.endpoints():
            with self.subTest(suffix=suffix):
                status, result = self.call(
                    suffix, params, token=self.viewer
                )

                self.assertEqual(status, 200, result)

    def test_05_missing_authentication(self):
        for suffix, params in self.endpoints():
            with self.subTest(suffix=suffix):
                status, _ = self.request(
                    self.path(suffix, params=params)
                )

                self.assertEqual(status, 401)

    def test_06_invalid_session(self):
        for suffix, params in self.endpoints():
            with self.subTest(suffix=suffix):
                status, _ = self.call(
                    suffix, params, token="invalid"
                )

                self.assertEqual(status, 401)

    def test_07_maintainer_denied(self):
        for suffix, params in self.endpoints():
            with self.subTest(suffix=suffix):
                status, _ = self.call(
                    suffix, params, token=self.maintainer
                )

                self.assertEqual(status, 403)

    def test_08_cross_farm_denied(self):
        for suffix, params in self.endpoints():
            with self.subTest(suffix=suffix):
                status, _ = self.call(
                    suffix, params, farm=self.other
                )

                self.assertEqual(status, 403)

    def test_09_foreign_item_denied(self):
        with closing(open_database(self.db_path)) as db:
            foreign = AdjustmentRegistry(db).register_item(
                self.other,
                str(uuid4()),
                "Foreign synthetic feed",
            )

        for suffix, params in (
            (
                f"/items/{foreign}/forecast",
                self.forecast_params(),
            ),
            (
                f"/items/{foreign}/consumption",
                self.period(),
            ),
        ):
            with self.subTest(suffix=suffix):
                status, _ = self.call(suffix, params)

                self.assertEqual(status, 404)

    def test_10_expenditure_values(self):
        self.opening()

        with closing(open_database(self.db_path)) as db:
            registry = AdjustmentRegistry(db)

            supplier = registry.register_supplier(
                self.farm, self.identifier
            )

            registry.receive(
                self.farm,
                self.item,
                "2026-01-02",
                100,
                300,
                "purchase",
                supplier,
            )

        self.issue("2026-01-03", 100)
        self.issue("2026-01-04", 50, "waste")

        status, result = self.call(
            "/expenditure", self.period()
        )

        self.assertEqual(status, 200, result)
        self.assertEqual(result["currency"], "UGX")
        self.assertEqual(result["period_days"], 31)

        row = next(
            item for item in result["items"]
            if item["item_id"] == self.item
        )

        self.assertEqual(
            row["purchase_expenditure_ugx"], 300
        )

        self.assertEqual(row["feeding_cost_ugx"], 200)
        self.assertEqual(row["waste_cost_ugx"], 100)

    def test_11_inventory_values(self):
        self.opening()
        self.issue("2026-01-02", 100)

        status, result = self.call("/inventory")

        self.assertEqual(status, 200, result)

        row = next(
            item for item in result["items"]
            if item["item_id"] == self.item
        )

        self.assertEqual(row["quantity_grams"], 900)
        self.assertEqual(row["value_ugx"], 1800)

        self.assertEqual(
            result["inventory_value_ugx"],
            sum(
                item["value_ugx"]
                for item in result["items"]
            ),
        )

    def test_12_forecast_values(self):
        self.opening()

        for offset in range(1, 10):
            current = date(2026, 1, 1) + timedelta(days=offset)
            self.issue(current.isoformat(), 100)

        status, result = self.call(
            f"/items/{self.item}/forecast",
            {
                "as_of_date": "2026-01-10",
                "lookback_days": 10,
                "reorder_days": 7,
            },
        )

        self.assertEqual(status, 200, result)

        self.assertEqual(
            result["forecast_status"], "estimated"
        )

        self.assertEqual(result["stock_grams"], 100)

        self.assertEqual(
            result["average_daily_depletion_grams"], 90.0
        )

        self.assertEqual(
            result["estimated_days_remaining"], 1.11
        )

        self.assertTrue(result["reorder_alert"])

    def test_13_forecast_without_history(self):
        status, result = self.call(
            f"/items/{self.item}/forecast",
            self.forecast_params(),
        )

        self.assertEqual(status, 200, result)

        self.assertEqual(
            result["forecast_status"],
            "insufficient_history",
        )

        self.assertIsNone(
            result["estimated_days_remaining"]
        )

    def test_14_consumption_series(self):
        self.opening()
        self.issue("2026-01-02", 100)

        status, result = self.call(
            f"/items/{self.item}/consumption",
            {
                "start_date": "2026-01-01",
                "end_date": "2026-01-03",
            },
        )

        self.assertEqual(status, 200, result)

        self.assertEqual(
            [
                row["feeding_grams"]
                for row in result["items"]
            ],
            [0, 100, 0],
        )

    def test_15_invalid_dates(self):
        for value in (
            "2026-02-30",
            "20260101",
            "2026-W01-1",
            "not-a-date",
        ):
            with self.subTest(value=value):
                status, _ = self.call(
                    "/expenditure",
                    {
                        "start_date": value,
                        "end_date": "2026-01-31",
                    },
                )

                self.assertEqual(status, 422)

    def test_16_invalid_ranges(self):
        for start, end in (
            ("2026-02-01", "2026-01-01"),
            ("2000-01-01", "2026-01-01"),
        ):
            with self.subTest(start=start, end=end):
                params = {
                    "start_date": start,
                    "end_date": end,
                }

                self.assertEqual(
                    self.call("/expenditure", params)[0],
                    422,
                )

                self.assertEqual(
                    self.call(
                        f"/items/{self.item}/consumption",
                        params,
                    )[0],
                    422,
                )

    def test_17_invalid_forecast_parameters(self):
        path = f"/items/{self.item}/forecast"

        for changes in (
            {"lookback_days": 6},
            {"lookback_days": 366},
            {"lookback_days": "invalid"},
            {"reorder_days": 0},
            {"reorder_days": 91},
            {"as_of_date": "2026-02-30"},
        ):
            with self.subTest(changes=changes):
                params = {
                    **self.forecast_params(),
                    **changes,
                }

                self.assertEqual(
                    self.call(path, params)[0], 422
                )

    def test_18_missing_required_parameters(self):
        self.assertEqual(
            self.call("/expenditure")[0], 422
        )

        self.assertEqual(
            self.call(f"/items/{self.item}/forecast")[0],
            422,
        )

        self.assertEqual(
            self.call(f"/items/{self.item}/consumption")[0],
            422,
        )

    def test_19_revoked_and_expired_sessions(self):
        revoked = self.store.issue(
            "analytics-revoked", "owner", self.farm
        )

        self.store.revoke(revoked)

        for suffix, params in self.endpoints():
            self.assertEqual(
                self.call(
                    suffix, params, token=revoked
                )[0],
                401,
            )

        expired = self.store.issue(
            "analytics-expired", "owner", self.farm
        )

        with closing(self.store.connect()) as db:
            with db:
                db.execute(
                    "UPDATE sessions SET expires_at=0 WHERE subject_id=?",
                    ("analytics-expired",),
                )

        for suffix, params in self.endpoints():
            self.assertEqual(
                self.call(
                    suffix, params, token=expired
                )[0],
                401,
            )

    def test_20_read_only_integrity(self):
        self.opening()

        with closing(open_database(self.db_path)) as db:
            before = list(db.iterdump())

        for suffix, params in self.endpoints():
            status, result = self.call(suffix, params)

            self.assertEqual(status, 200, result)

        with closing(open_database(self.db_path)) as db:
            after = list(db.iterdump())

            self.assertEqual(before, after)

            self.assertEqual(
                db.execute("PRAGMA user_version").fetchone()[0],
                14,
            )

            self.assertEqual(
                db.execute("PRAGMA integrity_check").fetchone()[0],
                "ok",
            )

            self.assertEqual(
                db.execute("PRAGMA foreign_key_check").fetchall(),
                [],
            )