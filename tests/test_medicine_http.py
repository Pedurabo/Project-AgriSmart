import unittest
from contextlib import closing
from uuid import uuid4

import test_security_http as harness

from agri_api.medicine_routes import (
    create_medicine_router,
    MEDICINE_READ_ROUTES,
    MEDICINE_WRITE_ROUTES,
)
from agri_api.security import READ_ROUTES, WRITE_ROUTES
from agri_core.database import open_database
from agri_core.registry import LivestockRegistry
from agri_core.medicine import MedicineRegistry


class MedicineHttpTests(unittest.TestCase):
    setUpClass = classmethod(
        harness.SecurityHttpTests.setUpClass.__func__
    )
    stop_server = classmethod(
        harness.SecurityHttpTests.stop_server.__func__
    )
    request = harness.SecurityHttpTests.request

    def setUp(self):
        self.key = uuid4().hex
        self.prefix = self.path(self.farm)

        with closing(open_database(self.db_path)) as db:
            stock = LivestockRegistry(db)
            med = MedicineRegistry(db)

            self.animal = stock.register(
                self.farm, self.key, "goat"
            )

            self.foreign_animal = stock.register(
                self.other, self.key, "goat"
            )

            self.medicine = med.register_medicine(
                self.farm, self.key, "Synthetic medicine",
                "Synthetic strength", "Liquid", "microlitre"
            )

            self.supplier = med.register_supplier(
                self.farm, self.key
            )

            self.foreign_medicine = med.register_medicine(
                self.other, self.key, "Foreign synthetic medicine",
                "Synthetic strength", "Liquid", "microlitre"
            )

            self.foreign_supplier = med.register_supplier(
                self.other, self.key
            )

            self.foreign_receipt = med.receive(
                self.other, self.foreign_medicine,
                self.foreign_supplier, self.key, self.key,
                "2026-01-01", "2026-02-01", 3, 100
            )

    @staticmethod
    def path(farm):
        return f"/api/v1/farms/{farm}/veterinary"

    def get(self, suffix, token=None):
        return self.request(
            self.prefix + suffix,
            self.viewer if token is None else token,
        )

    def post(self, suffix, data, token=None):
        return self.request(
            self.prefix + suffix,
            self.owner if token is None else token,
            data,
        )

    def medicine_data(self, **changes):
        data = {
            "code": uuid4().hex,
            "name": "Synthetic medicine",
            "strength": "Recorded strength",
            "formulation": "Liquid",
            "unit": "microlitre",
        }
        data.update(changes)
        return data

    def receipt_data(self, **changes):
        data = {
            "supplier_id": self.supplier,
            "receipt_code": self.key,
            "batch_number": self.key,
            "received_date": "2026-01-01",
            "expiry_date": "2026-02-01",
            "quantity": 3,
            "total_ugx": 100,
        }
        data.update(changes)
        return data

    def receipt_path(self):
        return f"/medicines/{self.medicine}/receipts"

    def inventory_path(self, day="2026-01-10"):
        return (
            f"/medicines/{self.medicine}/inventory"
            f"?as_of_date={day}"
        )

    def treatment_path(self):
        return f"/livestock/{self.animal}/treatments"

    def treatment_data(self, **changes):
        data = {
            "medicine_id": self.medicine,
            "code": self.key,
            "treatment_date": "2026-01-02",
            "professional": "Synthetic professional",
            "instructions": "Recorded instructions",
            "reason": "Recorded reason",
        }
        data.update(changes)
        return data

    def create_receipt(self, **changes):
        status, body = self.post(
            self.receipt_path(),
            self.receipt_data(**changes),
        )
        self.assertEqual(status, 201, body)
        return body["id"]

    def create_treatment(self, **changes):
        status, body = self.post(
            self.treatment_path(),
            self.treatment_data(**changes),
        )
        self.assertEqual(status, 201, body)
        return body["id"]

    def administration_data(self, receipt, **changes):
        data = {
            "receipt_id": receipt,
            "code": uuid4().hex,
            "administered_date": "2026-01-05",
            "quantity": 1,
            "affected_quantity": 1,
            "administered_by": "Synthetic worker",
            "withdrawal_instructions": "Recorded instructions",
        }
        data.update(changes)
        return data

    @staticmethod
    def administration_path(treatment):
        return f"/treatments/{treatment}/administrations"

    def test_01_exact_route_contract(self):
        router = create_medicine_router(self.db_path)

        actual = {
            (method, route.path)
            for route in router.routes
            for method in route.methods
        }

        expected = (
            {("GET", path) for path in MEDICINE_READ_ROUTES}
            | {("POST", path) for path in MEDICINE_WRITE_ROUTES}
        )

        self.assertEqual(actual, expected)
        self.assertEqual(len(actual), 15)
        self.assertEqual(len(MEDICINE_READ_ROUTES), 10)
        self.assertEqual(len(MEDICINE_WRITE_ROUTES), 5)
        self.assertTrue(MEDICINE_READ_ROUTES <= READ_ROUTES)
        self.assertTrue(MEDICINE_WRITE_ROUTES <= WRITE_ROUTES)

    def test_02_register_medicine(self):
        status, body = self.post(
            "/medicines", self.medicine_data()
        )
        self.assertEqual(status, 201)
        self.assertIn("id", body)

    def test_03_list_medicines(self):
        status, body = self.get("/medicines")
        self.assertEqual(status, 200)

        ids = {row["id"] for row in body["items"]}
        self.assertIn(self.medicine, ids)
        self.assertNotIn(self.foreign_medicine, ids)

    def test_04_register_supplier_worker(self):
        status, body = self.post(
            "/suppliers", {"name": uuid4().hex}, self.worker
        )
        self.assertEqual(status, 201)
        self.assertIn("id", body)

    def test_05_list_suppliers(self):
        status, body = self.get("/suppliers")
        self.assertEqual(status, 200)

        ids = {row["id"] for row in body["items"]}
        self.assertIn(self.supplier, ids)
        self.assertNotIn(self.foreign_supplier, ids)

    def test_06_receive_medication(self):
        self.create_receipt()

    def test_07_receipt_history(self):
        receipt = self.create_receipt()
        status, body = self.get(self.receipt_path())

        self.assertEqual(status, 200)
        self.assertEqual(len(body["items"]), 1)
        self.assertEqual(body["items"][0]["id"], receipt)

    def test_08_inventory(self):
        self.create_receipt()
        status, body = self.get(self.inventory_path())

        self.assertEqual(status, 200)
        self.assertEqual(body["remaining_quantity"], 3)
        self.assertEqual(body["remaining_value_ugx"], 100)

    def test_09_expiry_report(self):
        receipt = self.create_receipt(
            expiry_date="2026-01-10"
        )

        status, body = self.get(
            "/expiry?as_of_date=2026-01-10&horizon_days=0"
        )

        self.assertEqual(status, 200)

        row = next(
            row for row in body["items"]
            if row["id"] == receipt
        )

        self.assertEqual(row["expiry_status"], "expired")

    def test_10_register_treatment(self):
        self.create_treatment()

    def test_11_treatment_history(self):
        treatment = self.create_treatment()

        status, body = self.get(self.treatment_path())

        self.assertEqual(status, 200)
        self.assertEqual(len(body["items"]), 1)
        self.assertEqual(body["items"][0]["id"], treatment)

    def test_12_administration_cost_conservation(self):
        receipt = self.create_receipt()
        treatment = self.create_treatment()
        path = self.administration_path(treatment)

        costs = []

        for _ in range(3):
            status, body = self.post(
                path, self.administration_data(receipt),
                self.worker,
            )
            self.assertEqual(status, 201, body)
            costs.append(body["cost_ugx"])

        self.assertEqual(costs, [33, 33, 34])

        status, body = self.get(self.inventory_path())

        self.assertEqual(status, 200)
        self.assertEqual(body["remaining_quantity"], 0)
        self.assertEqual(body["remaining_value_ugx"], 0)

    def test_13_administration_history(self):
        receipt = self.create_receipt()
        treatment = self.create_treatment()
        path = self.administration_path(treatment)

        status, created = self.post(
            path, self.administration_data(receipt)
        )
        self.assertEqual(status, 201)

        status, body = self.get(path)
        self.assertEqual(status, 200)
        self.assertEqual(body["items"][0]["id"], created["id"])

    def test_14_withdrawal_records(self):
        receipt = self.create_receipt()
        treatment = self.create_treatment()

        status, _ = self.post(
            self.administration_path(treatment),
            self.administration_data(
                receipt,
                meat_withdrawal_until="2026-01-12"
            ),
        )
        self.assertEqual(status, 201)

        status, body = self.get(
            f"/livestock/{self.animal}/withdrawals"
        )

        self.assertEqual(status, 200)
        self.assertFalse(body["food_safety_clearance"])
        self.assertFalse(body["product_applicability_verified"])
        row = body["items"][0]
        self.assertEqual(
            row["meat_withdrawal_until"], "2026-01-12"
        )
        self.assertIsNone(row["milk_withdrawal_until"])

    def test_15_purchase_expenditure(self):
        self.create_receipt()

        status, body = self.get(
            "/expenditure?start_date=2026-01-01"
            "&end_date=2026-01-31"
        )

        self.assertEqual(status, 200)

        item = next(
            row for row in body["items"]
            if row["medicine_id"] == self.medicine
        )

        self.assertEqual(item["purchase_expenditure_ugx"], 100)

    def test_16_consumption_expenditure(self):
        receipt = self.create_receipt()
        treatment = self.create_treatment()

        status, _ = self.post(
            self.administration_path(treatment),
            self.administration_data(receipt),
        )
        self.assertEqual(status, 201)

        status, body = self.get(
            "/treatment-expenditure?start_date=2026-01-01"
            "&end_date=2026-01-31"
        )

        self.assertEqual(status, 200)

        item = next(
            row for row in body["items"]
            if row["medicine_id"] == self.medicine
        )

        self.assertEqual(
            item["medication_consumption_cost_ugx"], 33
        )

    def test_17_missing_and_invalid_session(self):
        for token in (None, "invalid"):
            status, _ = self.request(
                self.prefix + "/medicines", token
            )
            self.assertEqual(status, 401)

    def test_18_viewer_writes_denied(self):
        operations = (
            ("/medicines", self.medicine_data()),
            ("/suppliers", {"name": self.key}),
            (self.receipt_path(), self.receipt_data()),
            (self.treatment_path(), self.treatment_data()),
            (
                self.administration_path(uuid4()),
                self.administration_data(uuid4().hex),
            ),
        )

        for path, data in operations:
            with self.subTest(path=path):
                status, _ = self.post(path, data, self.viewer)
                self.assertEqual(status, 403)

    def test_19_cross_farm_denied(self):
        path = self.path(self.other) + "/medicines"

        status, _ = self.request(path, self.owner)
        self.assertEqual(status, 403)

        status, _ = self.request(
            path, self.owner, self.medicine_data()
        )
        self.assertEqual(status, 403)

    def test_20_foreign_medicine_hidden(self):
        status, _ = self.get(
            f"/medicines/{self.foreign_medicine}/receipts"
        )
        self.assertEqual(status, 404)

    def test_21_foreign_supplier_hidden(self):
        status, _ = self.post(
            self.receipt_path(),
            self.receipt_data(
                supplier_id=self.foreign_supplier
            ),
        )
        self.assertEqual(status, 404)

    def test_22_foreign_animal_hidden(self):
        status, _ = self.post(
            f"/livestock/{self.foreign_animal}/treatments",
            self.treatment_data(),
        )
        self.assertEqual(status, 404)

    def test_23_foreign_receipt_hidden(self):
        treatment = self.create_treatment()

        status, _ = self.post(
            self.administration_path(treatment),
            self.administration_data(self.foreign_receipt),
        )
        self.assertEqual(status, 404)

    def test_24_strict_input_validation(self):
        for value in (True, "3", 1.5, 0, -1):
            with self.subTest(value=value):
                status, _ = self.post(
                    self.receipt_path(),
                    self.receipt_data(quantity=value),
                )
                self.assertEqual(status, 422)

        status, _ = self.post(
            "/medicines",
            self.medicine_data(unit="unknown")
        )
        self.assertEqual(status, 422)

        status, _ = self.post(
            "/medicines",
            self.medicine_data(farm_id=self.other)
        )
        self.assertEqual(status, 422)

    def test_25_invalid_dates_and_queries(self):
        status, _ = self.post(
            self.receipt_path(),
            self.receipt_data(received_date="2026-02-30"),
        )
        self.assertEqual(status, 422)

        for path in (
            self.inventory_path("2026-1-1"),
            "/expiry?as_of_date=2026-01-10&horizon_days=366",
            "/expenditure?start_date=2026-02-01"
            "&end_date=2026-01-01",
        ):
            with self.subTest(path=path):
                status, _ = self.get(path)
                self.assertEqual(status, 422)

    def test_26_insufficient_stock_atomic(self):
        receipt = self.create_receipt()
        treatment = self.create_treatment()

        status, body = self.post(
            self.administration_path(treatment),
            self.administration_data(receipt, quantity=4),
        )

        self.assertEqual(status, 409)
        self.assertEqual(
            body["detail"], "Veterinary operation rejected"
        )

        status, body = self.get(self.inventory_path())
        self.assertEqual(status, 200)
        self.assertEqual(body["remaining_quantity"], 3)

    def test_27_expired_medication_rejected(self):
        receipt = self.create_receipt(
            expiry_date="2026-01-05"
        )
        treatment = self.create_treatment()

        status, _ = self.post(
            self.administration_path(treatment),
            self.administration_data(receipt),
        )

        self.assertEqual(status, 409)

    def test_28_duplicate_receipt_rejected(self):
        self.create_receipt()

        status, body = self.post(
            self.receipt_path(), self.receipt_data()
        )

        self.assertEqual(status, 409)
        self.assertEqual(
            body["detail"], "Veterinary operation rejected"
        )

    def test_29_session_lifecycle_and_maintainer(self):
        status, _ = self.get("/medicines", self.maintainer)
        self.assertEqual(status, 403)

        token = self.store.issue(
            uuid4().hex, "owner", self.farm
        )
        self.store.revoke(token)

        status, _ = self.get("/medicines", token)
        self.assertEqual(status, 401)

        subject = uuid4().hex
        token = self.store.issue(subject, "owner", self.farm)

        with closing(self.store.connect()) as db:
            with db:
                db.execute(
                    "UPDATE sessions SET expires_at=0 WHERE subject_id=?",
                    (subject,),
                )

        status, _ = self.get("/medicines", token)
        self.assertEqual(status, 401)

    def test_30_database_integrity(self):
        with closing(open_database(self.db_path)) as db:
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


if __name__ == "__main__":
    unittest.main()
