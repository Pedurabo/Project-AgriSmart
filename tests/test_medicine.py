import sqlite3
import tempfile
import unittest

from contextlib import closing
from pathlib import Path

from agri_core.database import (
    open_database, STATEMENTS,
    MIGRATION_V002, MIGRATION_V003,
    MIGRATION_V004, MIGRATION_V005,
    MIGRATION_V006, MIGRATION_V007,
)
from agri_core.registry import LivestockRegistry
from agri_core.health import HealthRegistry
from agri_core.medicine import MedicineRegistry


class MedicineTests(unittest.TestCase):

    def setUp(self):
        self.db = open_database()
        self.addCleanup(self.db.close)
        self.stock = LivestockRegistry(self.db)
        self.farm = self.stock.register_farm("Synthetic farm")
        self.other = self.stock.register_farm("Other farm")
        self.med = MedicineRegistry(self.db)

        self.item = self.med.register_medicine(
            self.farm, "MED-01", "Synthetic medicine",
            "Synthetic label strength", "Liquid",
            "microlitre",
        )

        self.supplier = self.med.register_supplier(
            self.farm, "Synthetic supplier"
        )

    def receive(self, **changes):
        values = {
            "farm_id": self.farm,
            "medicine_id": self.item,
            "supplier_id": self.supplier,
            "receipt_code": "R001",
            "batch_number": "LOT-A",
            "received_date": "2026-01-01",
            "expiry_date": "2026-06-01",
            "quantity": 100000,
            "total_ugx": 50000,
        }
        values.update(changes)
        return self.med.receive(**values)

    def test_01_schema(self):
        self.assertEqual(
            self.db.execute(
                "PRAGMA user_version"
            ).fetchone()[0], 13
        )

    def test_02_registration(self):
        row = self.med.list_medicines(self.farm)[0]
        self.assertEqual(row["id"], self.item)
        self.assertEqual(row["unit"], "microlitre")

    def test_03_duplicate_code(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.med.register_medicine(
                self.farm, "med-01", "Duplicate",
                "Label", "Liquid", "microlitre"
            )

    def test_04_invalid_unit(self):
        with self.assertRaises(ValueError):
            self.med.register_medicine(
                self.farm, "INVALID", "Synthetic",
                "Label", "Liquid", "unknown"
            )

    def test_05_blank_name(self):
        with self.assertRaises(ValueError):
            self.med.register_medicine(
                self.farm, "INVALID", " ",
                "Label", "Liquid", "microlitre"
            )

    def test_06_supplier(self):
        self.assertEqual(
            self.med.list_suppliers(self.farm)[0]["id"],
            self.supplier,
        )

    def test_07_receipt(self):
        identifier = self.receive()
        row = self.med.receipts(
            self.farm, self.item
        )[0]
        self.assertEqual(row["id"], identifier)
        self.assertEqual(row["quantity"], 100000)
        self.assertEqual(row["total_ugx"], 50000)

    def test_08_duplicate_receipt(self):
        self.receive()
        with self.assertRaises(sqlite3.IntegrityError):
            self.receive()

    def test_09_invalid_quantity(self):
        for value in (0, -1, True, 1.5, 2**63):
            with self.assertRaises(ValueError):
                self.receive(quantity=value)

    def test_10_invalid_cost(self):
        for value in (-1, True, 1.5, 2**63):
            with self.assertRaises(ValueError):
                self.receive(total_ugx=value)

    def test_11_invalid_date(self):
        for value in (
            "2026-02-30", "20260101", None
        ):
            with self.assertRaises(ValueError):
                self.receive(received_date=value)

    def test_12_expired_receipt(self):
        with self.assertRaises(ValueError):
            self.receive(expiry_date="2025-12-31")

    def test_13_batch_conflict(self):
        self.receive()
        with self.assertRaises(ValueError):
            self.receive(
                receipt_code="R002",
                expiry_date="2026-07-01"
            )

    def test_14_inventory_conservation(self):
        self.receive()
        self.receive(
            receipt_code="R002",
            batch_number="LOT-B",
            expiry_date="2027-01-01",
            quantity=50000,
            total_ugx=25000,
        )

        row = self.med.inventory(
            self.farm, self.item, "2026-06-01"
        )

        self.assertEqual(row["received_quantity"], 150000)
        self.assertEqual(row["expired_quantity"], 100000)
        self.assertEqual(row["unexpired_quantity"], 50000)
        self.assertEqual(row["received_value_ugx"], 75000)
        self.assertEqual(
            row["expired_value_ugx"]
            + row["unexpired_value_ugx"], 75000
        )

    def test_15_historical_inventory(self):
        self.receive()
        row = self.med.inventory(
            self.farm, self.item, "2025-12-31"
        )
        self.assertEqual(row["received_quantity"], 0)

    def test_16_expiry_report(self):
        self.receive()
        self.receive(
            receipt_code="R002",
            batch_number="LOT-B",
            expiry_date="2026-06-20",
        )

        rows = self.med.expiry_report(
            self.farm, "2026-06-01", 30
        )

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["expiry_status"], "expired")
        self.assertEqual(rows[1]["expiry_status"], "expiring")

    def test_17_expiry_horizon(self):
        for value in (-1, 366, True):
            with self.assertRaises(ValueError):
                self.med.expiry_report(
                    self.farm, "2026-06-01", value
                )

    def test_18_expenditure(self):
        self.receive()
        self.receive(
            receipt_code="R002",
            received_date="2026-02-01",
            total_ugx=25000,
        )

        result = self.med.expenditure(
            self.farm, "2026-01-01", "2026-01-31"
        )

        self.assertEqual(
            result["purchase_expenditure_ugx"], 50000
        )

    def test_19_cross_farm_medicine(self):
        with self.assertRaises(ValueError):
            self.receive(farm_id=self.other)

        with self.assertRaises(ValueError):
            self.med.inventory(
                self.other, self.item, "2026-01-01"
            )

    def test_20_cross_farm_supplier(self):
        supplier = self.med.register_supplier(
            self.other, "Other supplier"
        )
        with self.assertRaises(ValueError):
            self.receive(supplier_id=supplier)

    def test_21_farm_reports(self):
        self.receive()
        self.assertEqual(
            self.med.expiry_report(
                self.other, "2026-06-01"
            ), []
        )
        self.assertEqual(
            self.med.expenditure(
                self.other, "2026-01-01", "2026-12-31"
            )["purchase_expenditure_ugx"], 0
        )

    def test_22_immutable_receipt(self):
        identifier = self.receive()

        for sql in (
            "UPDATE medicine_receipts SET quantity=1 WHERE id=?",
            "DELETE FROM medicine_receipts WHERE id=?",
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                with self.db:
                    self.db.execute(sql, (identifier,))

    def test_23_atomic_failure(self):
        self.db.execute(
            """CREATE TRIGGER synthetic_failure
               BEFORE INSERT ON medicine_receipts
               BEGIN SELECT RAISE(ABORT, 'synthetic'); END"""
        )
        self.db.commit()

        with self.assertRaises(sqlite3.IntegrityError):
            self.receive()

        self.assertFalse(self.db.in_transaction)
        self.assertEqual(
            self.med.receipts(self.farm, self.item), []
        )

    def test_24_v007_migration(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic-v007.sqlite"

            with closing(sqlite3.connect(path)) as old:
                old.row_factory = sqlite3.Row
                old.execute("PRAGMA foreign_keys=ON")

                with old:
                    old.execute("BEGIN IMMEDIATE")
                    for statement in (
                        STATEMENTS + MIGRATION_V002
                        + MIGRATION_V003 + MIGRATION_V004
                        + MIGRATION_V005 + MIGRATION_V006
                        + MIGRATION_V007
                    ):
                        old.execute(statement)

                    old.execute("PRAGMA user_version=7")

                registry = LivestockRegistry(old)
                farm = registry.register_farm("Legacy synthetic")
                animal = registry.register(
                    farm, "OLD", "goat"
                )

                HealthRegistry(old).record_visit(
                    farm, animal, "2026-01-01",
                    "Synthetic vet", "Recorded observation", 5000
                )

            with closing(open_database(path)) as migrated:
                self.assertEqual(
                    migrated.execute(
                        "PRAGMA user_version"
                    ).fetchone()[0], 13
                )

                visits = HealthRegistry(migrated).visits(
                    farm, animal
                )

                self.assertEqual(len(visits), 1)
                self.assertEqual(visits[0]["cost_ugx"], 5000)

                MedicineRegistry(migrated).register_medicine(
                    farm, "NEW", "Synthetic medicine",
                    "Label", "Liquid", "microlitre"
                )

                self.assertEqual(
                    migrated.execute(
                        "PRAGMA foreign_key_check"
                    ).fetchall(), []
                )

            with closing(open_database(path)) as reopened:
                self.assertEqual(
                    len(MedicineRegistry(
                        reopened
                    ).list_medicines(farm)), 1
                )

    def test_25_integrity(self):
        self.receive()
        self.assertEqual(
            self.db.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0], "ok"
        )
        self.assertEqual(
            self.db.execute(
                "PRAGMA foreign_key_check"
            ).fetchall(), []
        )
