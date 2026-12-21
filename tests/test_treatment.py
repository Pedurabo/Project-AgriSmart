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
    MIGRATION_V008,
)
from agri_core.registry import LivestockRegistry
from agri_core.medicine import MedicineRegistry
from agri_core.treatment import TreatmentRegistry


class TreatmentTests(unittest.TestCase):

    def setUp(self):
        self.db = open_database()
        self.addCleanup(self.db.close)

        self.stock = LivestockRegistry(self.db)
        self.farm = self.stock.register_farm("Synthetic farm")
        self.other = self.stock.register_farm("Other farm")

        self.animal = self.stock.register(
            self.farm, "ANIMAL", "goat"
        )

        self.med = MedicineRegistry(self.db)
        self.tx = TreatmentRegistry(self.db)

        self.item = self.med.register_medicine(
            self.farm, "MED", "Synthetic medicine",
            "Synthetic label", "Liquid", "microlitre"
        )

        self.supplier = self.med.register_supplier(
            self.farm, "Synthetic supplier"
        )

        self.receipt = self.med.receive(
            self.farm, self.item, self.supplier,
            "R001", "LOT-A",
            "2026-01-01", "2026-06-01",
            3, 100,
        )

        self.treatment = self.tx.register_treatment(
            self.farm, self.animal, self.item,
            "T001", "2026-01-02",
            "Synthetic professional",
            "Synthetic recorded instructions",
            "Synthetic observation",
        )

    def administer(self, **changes):
        values = {
            "farm_id": self.farm,
            "treatment_id": self.treatment,
            "receipt_id": self.receipt,
            "code": "A001",
            "administered_date": "2026-01-03",
            "quantity": 1,
            "affected_quantity": 1,
            "administered_by": "Synthetic worker",
            "withdrawal_instructions": "Synthetic restriction",
        }

        values.update(changes)
        return self.tx.administer(**values)

    def test_01_schema(self):
        self.assertEqual(
            self.db.execute(
                "PRAGMA user_version"
            ).fetchone()[0], 12
        )

    def test_02_treatment_registration(self):
        rows = self.tx.treatments(self.farm, self.animal)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], self.treatment)

    def test_03_administration(self):
        result = self.administer()
        self.assertEqual(result["quantity"], 1)
        self.assertEqual(result["remaining_quantity"], 2)
        self.assertEqual(result["cost_ugx"], 33)

    def test_04_cost_conservation(self):
        first = self.administer()
        second = self.administer(code="A002")
        third = self.administer(code="A003")

        self.assertEqual(
            [first["cost_ugx"], second["cost_ugx"],
             third["cost_ugx"]],
            [33, 33, 34],
        )

        row = self.med.inventory(
            self.farm, self.item, "2026-01-03"
        )

        self.assertEqual(row["received_value_ugx"], 100)
        self.assertEqual(row["administered_cost_ugx"], 100)
        self.assertEqual(row["remaining_value_ugx"], 0)
        self.assertEqual(row["remaining_quantity"], 0)

    def test_05_insufficient_stock(self):
        with self.assertRaises(ValueError):
            self.administer(quantity=4)

        self.assertEqual(
            self.tx.administrations(
                self.farm, self.treatment
            ), []
        )

    def test_06_expired_stock(self):
        for day in ("2026-06-01", "2026-06-02"):
            with self.assertRaises(ValueError):
                self.administer(administered_date=day)

    def test_07_before_treatment(self):
        with self.assertRaises(ValueError):
            self.administer(administered_date="2026-01-01")

    def test_08_before_receipt(self):
        receipt = self.med.receive(
            self.farm, self.item, self.supplier,
            "R002", "LOT-B",
            "2026-02-01", "2026-07-01", 10, 500
        )

        with self.assertRaises(ValueError):
            self.administer(receipt_id=receipt)

    def test_09_duplicate_administration(self):
        self.administer()

        with self.assertRaises(sqlite3.IntegrityError):
            self.administer()

        self.assertEqual(
            len(self.tx.administrations(
                self.farm, self.treatment
            )), 1
        )

    def test_10_invalid_quantity(self):
        for value in (0, -1, True, 1.5, 2**63):
            with self.assertRaises(ValueError):
                self.administer(quantity=value)

    def test_11_affected_population(self):
        with self.assertRaises(ValueError):
            self.administer(affected_quantity=2)

    def test_12_cross_farm_treatment(self):
        with self.assertRaises(ValueError):
            self.administer(farm_id=self.other)

    def test_13_cross_farm_receipt(self):
        item = self.med.register_medicine(
            self.other, "OTHER", "Synthetic",
            "Label", "Liquid", "microlitre"
        )

        supplier = self.med.register_supplier(
            self.other, "Other supplier"
        )

        receipt = self.med.receive(
            self.other, item, supplier,
            "R001", "LOT-A",
            "2026-01-01", "2026-06-01", 10, 500
        )

        with self.assertRaises(ValueError):
            self.administer(receipt_id=receipt)

    def test_14_wrong_medicine(self):
        item = self.med.register_medicine(
            self.farm, "OTHER", "Synthetic",
            "Label", "Liquid", "microlitre"
        )

        receipt = self.med.receive(
            self.farm, item, self.supplier,
            "R002", "LOT-B",
            "2026-01-01", "2026-06-01", 10, 500
        )

        with self.assertRaises(ValueError):
            self.administer(receipt_id=receipt)

    def test_15_inactive_livestock(self):
        self.stock.record_exit(
            self.farm, self.animal, 1, "sale"
        )

        with self.assertRaises(ValueError):
            self.administer()

    def test_16_withdrawal_records(self):
        self.administer(
            meat_withdrawal_until="2026-01-10",
            milk_withdrawal_until="2026-01-08",
        )

        rows = self.tx.withdrawal_records(
            self.farm, self.animal
        )

        self.assertEqual(
            rows[0]["meat_withdrawal_until"], "2026-01-10"
        )

        self.assertEqual(
            rows[0]["milk_withdrawal_until"], "2026-01-08"
        )

        self.assertIsNone(rows[0]["egg_withdrawal_until"])

    def test_17_invalid_withdrawal(self):
        with self.assertRaises(ValueError):
            self.administer(
                meat_withdrawal_until="2026-01-02"
            )

    def test_18_unknown_withdrawal_not_clearance(self):
        self.administer(
            withdrawal_instructions="Not established"
        )

        row = self.tx.withdrawal_records(
            self.farm, self.animal
        )[0]

        self.assertIsNone(row["meat_withdrawal_until"])
        self.assertEqual(
            row["withdrawal_instructions"], "Not established"
        )

    def test_19_historical_balance(self):
        self.administer(administered_date="2026-01-10")

        earlier = self.med.inventory(
            self.farm, self.item, "2026-01-09"
        )

        later = self.med.inventory(
            self.farm, self.item, "2026-01-10"
        )

        self.assertEqual(earlier["remaining_quantity"], 3)
        self.assertEqual(later["remaining_quantity"], 2)

    def test_20_chronology(self):
        self.administer(administered_date="2026-01-10")

        with self.assertRaises(ValueError):
            self.administer(
                code="A002",
                administered_date="2026-01-09"
            )

    def test_21_expiry_remaining_stock(self):
        self.administer()

        rows = self.med.expiry_report(
            self.farm, "2026-06-01"
        )

        self.assertEqual(rows[0]["remaining_quantity"], 2)
        self.assertEqual(rows[0]["remaining_value_ugx"], 67)

    def test_22_exhausted_expiry_report(self):
        self.administer(quantity=3)

        self.assertEqual(
            self.med.expiry_report(
                self.farm, "2026-06-01"
            ), []
        )

    def test_23_expenditure_separation(self):
        self.administer()

        purchase = self.med.expenditure(
            self.farm, "2026-01-01", "2026-01-31"
        )

        treatment = self.tx.treatment_expenditure(
            self.farm, "2026-01-01", "2026-01-31"
        )

        self.assertEqual(
            purchase["purchase_expenditure_ugx"], 100
        )

        self.assertEqual(
            treatment["medication_consumption_cost_ugx"], 33
        )

    def test_24_immutable_administration(self):
        result = self.administer()

        for sql in (
            "UPDATE medication_administrations SET quantity=2 WHERE id=?",
            "DELETE FROM medication_administrations WHERE id=?",
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                with self.db:
                    self.db.execute(sql, (result["id"],))

    def test_25_atomic_failure(self):
        self.db.execute(
            """CREATE TRIGGER synthetic_failure
               BEFORE INSERT ON medication_administrations
               BEGIN SELECT RAISE(ABORT, 'synthetic'); END"""
        )

        self.db.commit()

        with self.assertRaises(sqlite3.IntegrityError):
            self.administer()

        self.assertFalse(self.db.in_transaction)

        row = self.med.inventory(
            self.farm, self.item, "2026-01-03"
        )

        self.assertEqual(row["remaining_quantity"], 3)
        self.assertEqual(row["remaining_value_ugx"], 100)

    def test_26_database_stock_constraint(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db:
                self.db.execute(
                    """INSERT INTO medication_administrations(
                        id, farm_id, treatment_id, receipt_id,
                        code, administered_date, quantity,
                        affected_quantity, cost_ugx,
                        administered_by, withdrawal_instructions
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        "invalid", self.farm, self.treatment,
                        self.receipt, "INVALID", "2026-01-03",
                        4, 1, 100, "Synthetic", "Synthetic"
                    ),
                )

    def test_27_farm_report_isolation(self):
        self.administer()

        result = self.tx.treatment_expenditure(
            self.other, "2026-01-01", "2026-12-31"
        )

        self.assertEqual(
            result["medication_consumption_cost_ugx"], 0
        )

    def test_28_v008_migration(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic-v008.sqlite"

            with closing(sqlite3.connect(path)) as old:
                old.row_factory = sqlite3.Row
                old.execute("PRAGMA foreign_keys=ON")

                with old:
                    old.execute("BEGIN IMMEDIATE")

                    for statement in (
                        STATEMENTS + MIGRATION_V002
                        + MIGRATION_V003 + MIGRATION_V004
                        + MIGRATION_V005 + MIGRATION_V006
                        + MIGRATION_V007 + MIGRATION_V008
                    ):
                        old.execute(statement)

                    old.execute("PRAGMA user_version=8")

                stock = LivestockRegistry(old)
                farm = stock.register_farm("Legacy synthetic")
                animal = stock.register(farm, "OLD", "goat")

                med = MedicineRegistry(old)

                item = med.register_medicine(
                    farm, "MED", "Synthetic",
                    "Label", "Liquid", "microlitre"
                )

                supplier = med.register_supplier(
                    farm, "Supplier"
                )

                receipt = med.receive(
                    farm, item, supplier,
                    "R001", "LOT-A",
                    "2026-01-01", "2026-06-01",
                    3, 100
                )

            with closing(open_database(path)) as migrated:
                self.assertEqual(
                    migrated.execute(
                        "PRAGMA user_version"
                    ).fetchone()[0], 12
                )

                tx = TreatmentRegistry(migrated)

                treatment = tx.register_treatment(
                    farm, animal, item, "T001",
                    "2026-01-02", "Synthetic vet",
                    "Synthetic instructions", "Synthetic reason"
                )

                tx.administer(
                    farm, treatment, receipt, "A001",
                    "2026-01-03", 1, 1,
                    "Synthetic worker", "Unknown"
                )

                self.assertEqual(
                    migrated.execute(
                        "PRAGMA foreign_key_check"
                    ).fetchall(), []
                )

            with closing(open_database(path)) as reopened:
                row = MedicineRegistry(reopened).inventory(
                    farm, item, "2026-01-03"
                )

                self.assertEqual(row["remaining_quantity"], 2)
                self.assertEqual(row["remaining_value_ugx"], 67)

    def test_29_integrity(self):
        self.administer()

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

    def test_30_no_population_mutation(self):
        before = self.stock.history(
            self.farm, self.animal
        )

        self.administer()

        after = self.stock.history(
            self.farm, self.animal
        )

        self.assertEqual(before, after)
