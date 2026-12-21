"""AGRI-04C secure feed HTTP acceptance tests."""

import unittest
from contextlib import closing
from uuid import uuid4

import test_security_http as harness

from agri_api.feed_routes import FEED_READ_ROUTES, FEED_WRITE_ROUTES
from agri_api.security import READ_ROUTES, WRITE_ROUTES, create_secure_app
from agri_core.adjustment import AdjustmentRegistry
from agri_core.database import open_database


class FeedHttpTests(unittest.TestCase):
    setUpClass = classmethod(
        harness.SecurityHttpTests.setUpClass.__func__
    )

    stop_server = classmethod(
        harness.SecurityHttpTests.stop_server.__func__
    )

    request = harness.SecurityHttpTests.request

    def route(self, suffix, farm=None):
        return f"/api/v1/farms/{farm or self.farm}/feed{suffix}"

    def call(self, suffix, data=None, token=None, farm=None):
        return self.request(
            self.route(suffix, farm),
            self.owner if token is None else token,
            data,
        )

    def item(self, token=None):
        status, result = self.call(
            "/items",
            {
                "code": str(uuid4()),
                "name": "Synthetic feed",
                "low_stock_grams": 10,
            },
            token,
        )

        self.assertEqual(status, 201, result)
        return result["id"]

    def receive(self, item, quantity=100, cost=200):
        return self.call(
            f"/items/{item}/receipts",
            {
                "received_date": "2026-01-01",
                "quantity_grams": quantity,
                "total_ugx": cost,
                "source": "opening",
            },
        )

    def stock(self, item):
        status, result = self.call(f"/items/{item}/stock")
        self.assertEqual(status, 200, result)
        return result

    def test_01_route_contract(self):
        app = create_secure_app(self.db_path, self.store)

        actual = {
            (method, route.path)
            for route in app.routes
            if "/feed/" in route.path
            and "/feed/analytics/" not in route.path
            for method in route.methods
        }

        expected = {
            ("GET", path) for path in FEED_READ_ROUTES
        } | {
            ("POST", path) for path in FEED_WRITE_ROUTES
        }

        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), 15)
        self.assertTrue(FEED_READ_ROUTES <= READ_ROUTES)
        self.assertTrue(FEED_WRITE_ROUTES <= WRITE_ROUTES)

    def test_02_items(self):
        item = self.item()
        status, result = self.call("/items", token=self.viewer)

        self.assertEqual(status, 200)
        self.assertIn(item, [x["id"] for x in result["items"]])
        self.assertTrue(self.stock(item)["low_stock"])

    def test_03_worker(self):
        self.item(self.worker)

    def test_04_supplier_purchase(self):
        item = self.item()

        status, result = self.call(
            "/suppliers", {"name": str(uuid4())}
        )
        self.assertEqual(status, 201, result)
        supplier = result["id"]

        status, result = self.call("/suppliers")
        self.assertEqual(status, 200)
        self.assertIn(supplier, [x["id"] for x in result["items"]])

        status, result = self.call(
            f"/items/{item}/receipts",
            {
                "received_date": "2026-01-01",
                "quantity_grams": 100,
                "total_ugx": 300,
                "supplier_id": supplier,
            },
        )

        self.assertEqual(status, 201, result)
        self.assertEqual(self.stock(item)["value_ugx"], 300)

    def test_05_fifo(self):
        item = self.item()
        self.assertEqual(self.receive(item, 100, 200)[0], 201)
        self.assertEqual(self.receive(item, 100, 400)[0], 201)

        status, result = self.call(
            f"/items/{item}/issues",
            {
                "issue_date": "2026-01-02",
                "quantity_grams": 150,
            },
        )

        self.assertEqual(status, 201, result)
        self.assertEqual(result["cost_ugx"], 400)
        self.assertEqual(self.stock(item)["quantity_grams"], 50)
        self.assertEqual(self.stock(item)["value_ugx"], 200)

        status, result = self.call(f"/items/{item}/receipts")
        self.assertEqual(status, 200)
        self.assertEqual(len(result["items"]), 2)

        status, result = self.call(f"/items/{item}/issues")
        self.assertEqual(status, 200)
        self.assertEqual(len(result["items"]), 1)

    def test_06_mixing(self):
        ingredient = self.item()
        output = self.item()
        self.assertEqual(self.receive(ingredient)[0], 201)

        status, result = self.call(
            "/recipes",
            {
                "name": str(uuid4()),
                "output_item_id": output,
                "ingredients": {ingredient: 50},
            },
        )

        self.assertEqual(status, 201, result)
        recipe = result["id"]

        status, result = self.call("/recipes")
        self.assertEqual(status, 200)

        record = next(
            row for row in result["items"] if row["id"] == recipe
        )
        self.assertEqual(record["ingredients"], {ingredient: 50})

        data = {
            "recipe_id": recipe,
            "code": str(uuid4()),
            "mix_date": "2026-01-02",
            "output_grams": 45,
        }

        status, result = self.call("/batches", data)

        self.assertEqual(status, 201, result)
        self.assertEqual(result["loss_grams"], 5)
        self.assertEqual(result["cost_ugx"], 100)
        self.assertEqual(self.stock(output)["value_ugx"], 100)
        self.assertEqual(self.stock(ingredient)["value_ugx"], 100)

        status, result = self.call("/batches")
        self.assertEqual(status, 200)
        self.assertTrue(
            any(row["code"] == data["code"] for row in result["items"])
        )

        before = self.stock(ingredient)
        self.assertEqual(self.call("/batches", data)[0], 409)
        self.assertEqual(self.stock(ingredient), before)

    def test_07_corrections(self):
        item = self.item()
        self.assertEqual(self.receive(item)[0], 201)

        path = f"/items/{item}/corrections"

        data = {
            "code": str(uuid4()),
            "counted_date": "2026-01-02",
            "expected_grams": 100,
            "observed_grams": 70,
            "reason": "Synthetic shortage",
        }

        status, result = self.call(path, data)
        self.assertEqual(status, 201, result)
        self.assertEqual(result["delta_grams"], -30)
        self.assertEqual(result["cost_ugx"], 60)

        before = self.stock(item)
        self.assertEqual(self.call(path, data)[0], 409)
        self.assertEqual(self.stock(item), before)

        data.update(
            code=str(uuid4()),
            expected_grams=70,
            observed_grams=80,
            gain_value_ugx=25,
        )

        self.assertEqual(self.call(path, data)[0], 201)
        self.assertEqual(self.stock(item)["quantity_grams"], 80)
        self.assertEqual(self.stock(item)["value_ugx"], 165)

        status, result = self.call(path)
        self.assertEqual(status, 200)
        self.assertEqual(len(result["items"]), 2)

    def test_08_read_permissions(self):
        item = self.item()

        for route in FEED_READ_ROUTES:
            path = route.replace("{farm_id}", self.farm)
            path = path.replace("{item_id}", item)

            with self.subTest(path=path):
                self.assertEqual(self.request(path)[0], 401)
                self.assertEqual(self.request(path, self.viewer)[0], 200)
                self.assertEqual(self.request(path, self.worker)[0], 200)
                self.assertEqual(self.request(path, self.maintainer)[0], 403)

    def test_09_write_permissions(self):
        item = self.item()

        for route in FEED_WRITE_ROUTES:
            path = route.replace("{farm_id}", self.farm)
            path = path.replace("{item_id}", item)

            with self.subTest(path=path):
                self.assertEqual(self.request(path, None, {})[0], 401)
                self.assertEqual(self.request(path, self.viewer, {})[0], 403)
                self.assertEqual(self.request(path, self.maintainer, {})[0], 403)

    def test_10_cross_farm(self):
        self.assertEqual(
            self.call("/items", farm=self.other)[0], 403
        )

        with closing(open_database(self.db_path)) as db:
            registry = AdjustmentRegistry(db)

            foreign_item = registry.register_item(
                self.other, str(uuid4()), "Foreign item"
            )

            foreign_supplier = registry.register_supplier(
                self.other, str(uuid4())
            )

        self.assertEqual(
            self.call(f"/items/{foreign_item}/stock")[0], 404
        )

        local_item = self.item()

        self.assertEqual(
            self.call(
                "/recipes",
                {
                    "name": str(uuid4()),
                    "output_item_id": local_item,
                    "ingredients": {foreign_item: 10},
                },
            )[0],
            404,
        )

        self.assertEqual(
            self.call(
                f"/items/{local_item}/receipts",
                {
                    "received_date": "2026-01-01",
                    "quantity_grams": 100,
                    "total_ugx": 100,
                    "supplier_id": foreign_supplier,
                },
            )[0],
            404,
        )

    def test_11_validation(self):
        item = self.item()
        path = f"/items/{item}/receipts"

        base = {
            "received_date": "2026-01-01",
            "quantity_grams": 100,
            "total_ugx": 200,
            "source": "opening",
        }

        for changes in (
            {"quantity_grams": True},
            {"quantity_grams": "100"},
            {"quantity_grams": 0},
            {"quantity_grams": 2**63},
            {"total_ugx": -1},
            {"received_date": "2026-02-30"},
            {"source": "mix"},
            {"source": "adjustment"},
            {"unexpected": "field"},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(
                    self.call(path, {**base, **changes})[0], 422
                )

        self.assertEqual(self.stock(item)["quantity_grams"], 0)
        self.assertEqual(
            self.call("/items/not-a-uuid/stock")[0], 422
        )

    def test_12_atomicity(self):
        item = self.item()
        self.assertEqual(self.receive(item)[0], 201)

        before = self.stock(item)

        self.assertEqual(
            self.call(
                f"/items/{item}/issues",
                {
                    "issue_date": "2026-01-02",
                    "quantity_grams": 101,
                },
            )[0],
            409,
        )

        self.assertEqual(self.stock(item), before)

    def test_13_session_lifecycle(self):
        self.assertEqual(
            self.call("/items", token="invalid")[0], 401
        )

        token = self.store.issue(
            "feed-revoked", "owner", self.farm
        )
        self.store.revoke(token)
        self.assertEqual(self.call("/items", token=token)[0], 401)

        token = self.store.issue(
            "feed-expired", "owner", self.farm
        )

        with closing(self.store.connect()) as db:
            with db:
                db.execute(
                    "UPDATE sessions SET expires_at=0 WHERE subject_id=?",
                    ("feed-expired",),
                )

        self.assertEqual(self.call("/items", token=token)[0], 401)

    def test_14_reserved_issue_purposes(self):
        item = self.item()
        self.assertEqual(self.receive(item)[0], 201)

        for purpose in ("mix", "adjustment"):
            self.assertEqual(
                self.call(
                    f"/items/{item}/issues",
                    {
                        "issue_date": "2026-01-02",
                        "quantity_grams": 1,
                        "purpose": purpose,
                    },
                )[0],
                422,
            )

        self.assertEqual(self.stock(item)["quantity_grams"], 100)

    def test_15_database_integrity(self):
        with closing(open_database(self.db_path)) as db:
            self.assertEqual(
                db.execute("PRAGMA user_version").fetchone()[0], 13
            )

            self.assertEqual(
                db.execute("PRAGMA integrity_check").fetchone()[0],
                "ok",
            )

            self.assertEqual(
                db.execute("PRAGMA foreign_key_check").fetchall(),
                [],
            )
