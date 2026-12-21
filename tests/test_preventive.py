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
    MIGRATION_V008, MIGRATION_V009,
)
from agri_core.registry import LivestockRegistry
from agri_core.medicine import MedicineRegistry
from agri_core.treatment import TreatmentRegistry
from agri_core.preventive import PreventiveRegistry


class PreventiveTests(unittest.TestCase):

    def setUp(self):
        self.db = open_database()
        self.addCleanup(self.db.close)

        self.stock = LivestockRegistry(self.db)
        self.farm = self.stock.register_farm("Synthetic farm")
        self.other = self.stock.register_farm("Other farm")

        self.animal = self.stock.register(
            self.farm, "ANIMAL", "goat"
        )

        self.other_animal = self.stock.register(
            self.other, "OTHER", "goat"
        )

        self.care = PreventiveRegistry(self.db)
        self.med = MedicineRegistry(self.db)
        self.tx = TreatmentRegistry(self.db)

    def plan(self, **changes):
        values = {
            "farm_id": self.farm,
            "livestock_id": self.animal,
            "code": "P001",
            "category": "health_check",
            "title": "Synthetic preventive activity",
            "planned_date": "2026-01-01",
            "due_date": "2026-01-10",
            "professional": "Synthetic professional",
            "instructions": "Synthetic recorded instructions",
        }

        values.update(changes)
        return self.care.register_plan(**values)

    def administration(self, animal=None):
        animal = animal or self.animal

        item = self.med.register_medicine(
            self.farm, "MED", "Synthetic medicine",
            "Synthetic label", "Liquid", "microlitre"
        )

        supplier = self.med.register_supplier(
            self.farm, "Synthetic supplier"
        )

        receipt = self.med.receive(
            self.farm, item, supplier,
            "R001", "LOT-A",
            "2026-01-01", "2026-06-01",
            3, 100,
        )

        treatment = self.tx.register_treatment(
            self.farm, animal, item,
            "T001", "2026-01-02",
            "Synthetic professional",
            "Synthetic instructions", "Synthetic reason",
        )

        result = self.tx.administer(
            self.farm, treatment, receipt, "A001",
            "2026-01-10", 1, 1,
            "Synthetic worker", "Unknown"
        )

        return result["id"], item

    def complete(self, plan, **changes):
        values = {
            "farm_id": self.farm,
            "plan_id": plan,
            "code": "E001",
            "event_date": "2026-01-10",
            "recorded_by": "Synthetic worker",
            "notes": "Synthetic completion",
        }

        values.update(changes)
        return self.care.complete(**values)

    def reschedule(self, plan, **changes):
        values = {
            "farm_id": self.farm,
            "plan_id": plan,
            "code": "E001",
            "event_date": "2026-01-05",
            "new_due_date": "2026-01-20",
            "professional": "Synthetic professional",
            "recorded_by": "Synthetic worker",
            "reason": "Synthetic rescheduling",
        }

        values.update(changes)
        return self.care.reschedule(**values)

    def test_01_schema(self):
        self.assertEqual(
            self.db.execute(
                "PRAGMA user_version"
            ).fetchone()[0], 12
        )

    def test_02_registration(self):
        plan = self.plan()
        row = self.care.state(self.farm, plan)
        self.assertEqual(row["status"], "scheduled")
        self.assertEqual(row["current_due_date"], "2026-01-10")

    def test_03_categories(self):
        for index, category in enumerate((
            "vaccination", "deworming",
            "veterinary_followup", "health_check",
        )):
            self.plan(code=f"P{index}", category=category)

        self.assertEqual(
            len(self.care.list_plans(self.farm)), 4
        )

    def test_04_invalid_category(self):
        with self.assertRaises(ValueError):
            self.plan(category="automatic_prescription")

    def test_05_invalid_date(self):
        with self.assertRaises(ValueError):
            self.plan(due_date="2026-02-30")

    def test_06_due_before_plan(self):
        with self.assertRaises(ValueError):
            self.plan(due_date="2025-12-31")

    def test_07_professional_required(self):
        with self.assertRaises(ValueError):
            self.plan(professional=" ")

    def test_08_instructions_required(self):
        with self.assertRaises(ValueError):
            self.plan(instructions=" ")

    def test_09_duplicate_plan(self):
        self.plan()

        with self.assertRaises(sqlite3.IntegrityError):
            self.plan(code="p001")

    def test_10_farm_level_plan(self):
        plan = self.plan(livestock_id=None)
        row = self.care.state(self.farm, plan)
        self.assertIsNone(row["livestock_id"])

    def test_11_medication_requires_livestock(self):
        with self.assertRaises(ValueError):
            self.plan(
                livestock_id=None,
                category="vaccination"
            )

    def test_12_cross_farm_livestock(self):
        with self.assertRaises(ValueError):
            self.plan(livestock_id=self.other_animal)

    def test_13_cross_farm_plan(self):
        plan = self.plan()

        with self.assertRaises(ValueError):
            self.care.state(self.other, plan)

        with self.assertRaises(ValueError):
            self.complete(plan, farm_id=self.other)

    def test_14_rescheduling(self):
        plan = self.plan()
        self.reschedule(plan)

        row = self.care.state(self.farm, plan)

        self.assertEqual(row["original_due_date"], "2026-01-10")
        self.assertEqual(row["current_due_date"], "2026-01-20")
        self.assertEqual(row["status"], "scheduled")
        self.assertEqual(
            len(self.care.history(self.farm, plan)), 1
        )

    def test_15_invalid_rescheduling(self):
        plan = self.plan()

        with self.assertRaises(ValueError):
            self.reschedule(
                plan, new_due_date="2026-01-04"
            )

    def test_16_completion(self):
        plan = self.plan()
        self.complete(plan)

        row = self.care.state(self.farm, plan)

        self.assertEqual(row["status"], "completed")
        self.assertEqual(row["completed_date"], "2026-01-10")

    def test_17_cancellation(self):
        plan = self.plan()

        self.care.cancel(
            self.farm, plan, "E001",
            "2026-01-05", "Synthetic worker",
            "Synthetic cancellation"
        )

        self.assertEqual(
            self.care.state(self.farm, plan)["status"],
            "cancelled"
        )

    def test_18_terminal_state(self):
        plan = self.plan()
        self.complete(plan)

        with self.assertRaises(ValueError):
            self.reschedule(
                plan, code="E002",
                event_date="2026-01-11"
            )

        with self.assertRaises(ValueError):
            self.complete(plan, code="E003")

    def test_19_event_chronology(self):
        plan = self.plan()
        self.reschedule(plan)

        with self.assertRaises(ValueError):
            self.complete(
                plan, code="E002",
                event_date="2026-01-04"
            )

    def test_20_duplicate_event_code(self):
        first = self.plan()
        second = self.plan(code="P002")

        self.complete(first)

        with self.assertRaises(sqlite3.IntegrityError):
            self.complete(second)

    def test_21_medication_completion_requires_reference(self):
        plan = self.plan(category="vaccination")

        with self.assertRaises(ValueError):
            self.complete(plan)

    def test_22_administration_link(self):
        plan = self.plan(category="vaccination")
        identifier, item = self.administration()

        self.complete(plan, administration_id=identifier)

        event = self.care.history(self.farm, plan)[0]

        self.assertEqual(event["administration_id"], identifier)
        self.assertEqual(
            self.care.state(self.farm, plan)["status"],
            "completed"
        )

    def test_23_no_duplicate_stock_deduction(self):
        plan = self.plan(category="deworming")
        identifier, item = self.administration()

        before = self.med.inventory(
            self.farm, item, "2026-01-10"
        )

        self.complete(plan, administration_id=identifier)

        after = self.med.inventory(
            self.farm, item, "2026-01-10"
        )

        self.assertEqual(before, after)
        self.assertEqual(after["remaining_quantity"], 2)
        self.assertEqual(after["administered_cost_ugx"], 33)

    def test_24_administration_reuse(self):
        first = self.plan(category="vaccination")
        second = self.plan(
            code="P002", category="vaccination"
        )

        identifier, item = self.administration()

        self.complete(first, administration_id=identifier)

        with self.assertRaises(sqlite3.IntegrityError):
            self.complete(
                second, code="E002",
                administration_id=identifier
            )

    def test_25_administration_date_mismatch(self):
        plan = self.plan(category="deworming")
        identifier, item = self.administration()

        with self.assertRaises(ValueError):
            self.complete(
                plan, event_date="2026-01-11",
                administration_id=identifier
            )

    def test_26_administration_livestock_mismatch(self):
        plan = self.plan(category="vaccination")

        another = self.stock.register(
            self.farm, "SECOND", "goat"
        )

        identifier, item = self.administration(another)

        with self.assertRaises(ValueError):
            self.complete(
                plan, administration_id=identifier
            )

    def test_27_inactive_livestock(self):
        plan = self.plan()

        self.stock.record_exit(
            self.farm, self.animal, 1, "sale"
        )

        self.assertEqual(
            self.care.state(self.farm, plan)["status"],
            "inactive_livestock"
        )

        with self.assertRaises(ValueError):
            self.complete(plan)

        self.care.cancel(
            self.farm, plan, "E001",
            "2026-01-10", "Synthetic worker",
            "Livestock exited"
        )

        self.assertEqual(
            self.care.state(self.farm, plan)["status"],
            "cancelled"
        )

    def test_28_immutable_records(self):
        plan = self.plan()
        event = self.complete(plan)

        for sql, identifier in (
            (
                "UPDATE preventive_plans SET title='Changed' WHERE id=?",
                plan
            ),
            (
                "DELETE FROM preventive_plans WHERE id=?",
                plan
            ),
            (
                "UPDATE preventive_events SET notes='Changed' WHERE id=?",
                event
            ),
            (
                "DELETE FROM preventive_events WHERE id=?",
                event
            ),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                with self.db:
                    self.db.execute(sql, (identifier,))

    def test_29_atomic_failure(self):
        plan = self.plan()

        self.db.execute(
            """CREATE TRIGGER synthetic_failure
               BEFORE INSERT ON preventive_events
               BEGIN
                   SELECT RAISE(ABORT, 'synthetic');
               END"""
        )

        self.db.commit()

        with self.assertRaises(sqlite3.IntegrityError):
            self.complete(plan)

        self.assertFalse(self.db.in_transaction)
        self.assertEqual(self.care.history(self.farm, plan), [])
        self.assertEqual(
            self.care.state(self.farm, plan)["status"],
            "scheduled"
        )

    def test_30_farm_listing(self):
        self.plan()

        self.assertEqual(
            len(self.care.list_plans(self.farm)), 1
        )

        self.assertEqual(
            self.care.list_plans(self.other), []
        )

    def test_31_v009_migration(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic-v009.sqlite"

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
                        + MIGRATION_V009
                    ):
                        old.execute(statement)

                    old.execute("PRAGMA user_version=9")

                stock = LivestockRegistry(old)
                farm = stock.register_farm("Legacy synthetic")
                animal = stock.register(farm, "OLD", "goat")

                med = MedicineRegistry(old)

                item = med.register_medicine(
                    farm, "MED", "Synthetic medicine",
                    "Label", "Liquid", "microlitre"
                )

                supplier = med.register_supplier(
                    farm, "Synthetic supplier"
                )

                receipt = med.receive(
                    farm, item, supplier,
                    "R001", "LOT-A",
                    "2026-01-01", "2026-06-01", 3, 100
                )

                tx = TreatmentRegistry(old)

                treatment = tx.register_treatment(
                    farm, animal, item, "T001",
                    "2026-01-02", "Synthetic professional",
                    "Synthetic instructions", "Synthetic reason"
                )

                administration = tx.administer(
                    farm, treatment, receipt, "A001",
                    "2026-01-10", 1, 1,
                    "Synthetic worker", "Unknown"
                )["id"]

            with closing(open_database(path)) as migrated:
                self.assertEqual(
                    migrated.execute(
                        "PRAGMA user_version"
                    ).fetchone()[0], 12
                )

                care = PreventiveRegistry(migrated)

                plan = care.register_plan(
                    farm, "P001", "vaccination",
                    "Synthetic preventive activity",
                    "2026-01-01", "2026-01-10",
                    "Synthetic professional",
                    "Synthetic instructions", animal
                )

                care.complete(
                    farm, plan, "E001",
                    "2026-01-10", "Synthetic worker",
                    "Synthetic completion", administration
                )

                self.assertEqual(
                    migrated.execute(
                        "PRAGMA foreign_key_check"
                    ).fetchall(), []
                )

            with closing(open_database(path)) as reopened:
                care = PreventiveRegistry(reopened)

                self.assertEqual(
                    care.state(farm, plan)["status"],
                    "completed"
                )

                row = MedicineRegistry(reopened).inventory(
                    farm, item, "2026-01-10"
                )

                self.assertEqual(row["remaining_quantity"], 2)
                self.assertEqual(row["remaining_value_ugx"], 67)

    def test_32_integrity(self):
        plan = self.plan()
        self.complete(plan)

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
