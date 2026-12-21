import unittest

from agri_core.database import open_database
from agri_core.registry import LivestockRegistry
from agri_core.health import HealthRegistry
from agri_core.medicine import MedicineRegistry
from agri_core.treatment import TreatmentRegistry
from agri_core.preventive import PreventiveRegistry
from agri_core.health_reminders import HealthReminderEngine


class HealthReminderTests(unittest.TestCase):

    TODAY = "2026-01-10"

    def setUp(self):
        self.db = open_database()
        self.addCleanup(self.db.close)

        self.stock = LivestockRegistry(self.db)
        self.farm = self.stock.register_farm("Synthetic farm")
        self.other = self.stock.register_farm("Other farm")

        self.animal = self.stock.register(
            self.farm, "A001", "goat"
        )

        self.health = HealthRegistry(self.db)
        self.med = MedicineRegistry(self.db)
        self.tx = TreatmentRegistry(self.db)
        self.care = PreventiveRegistry(self.db)
        self.engine = HealthReminderEngine(self.db)

    def report(self, **changes):
        values = {
            "farm_id": self.farm,
            "as_of_date": self.TODAY,
        }
        values.update(changes)
        return self.engine.report(**values)

    def alerts(self, category=None, **changes):
        rows = self.report(**changes)["alerts"]

        if category is None:
            return rows

        return [
            row for row in rows
            if row["category"] == category
        ]

    def plan(self, **changes):
        values = {
            "farm_id": self.farm,
            "livestock_id": self.animal,
            "code": "P001",
            "category": "health_check",
            "title": "Recorded health check",
            "planned_date": "2026-01-01",
            "due_date": self.TODAY,
            "professional": "Synthetic professional",
            "instructions": "Recorded instructions",
        }

        values.update(changes)
        return self.care.register_plan(**values)

    def receipt(self, expiry="2026-01-20", quantity=3):
        item = self.med.register_medicine(
            self.farm, "M001", "Synthetic medicine",
            "Synthetic strength", "Liquid", "microlitre"
        )

        supplier = self.med.register_supplier(
            self.farm, "Synthetic supplier"
        )

        receipt = self.med.receive(
            self.farm, item, supplier,
            "R001", "LOT-A", "2026-01-01",
            expiry, quantity, 100
        )

        return item, receipt

    def administration(
        self, quantity=1, administered_date="2026-01-05",
        **changes
    ):
        item, receipt = self.receipt()

        treatment = self.tx.register_treatment(
            self.farm, self.animal, item,
            "T001", "2026-01-02",
            "Synthetic professional",
            "Recorded instructions",
            "Synthetic reason"
        )

        values = {
            "farm_id": self.farm,
            "treatment_id": treatment,
            "receipt_id": receipt,
            "code": "A001",
            "administered_date": administered_date,
            "quantity": quantity,
            "affected_quantity": 1,
            "administered_by": "Synthetic worker",
            "withdrawal_instructions": "Professional review required",
        }

        values.update(changes)
        return self.tx.administer(**values)

    def test_01_schema_retained(self):
        self.assertEqual(
            self.db.execute("PRAGMA user_version").fetchone()[0],
            13
        )

    def test_02_empty_report(self):
        result = self.report()
        self.assertEqual(result["total_alerts"], 0)
        self.assertEqual(result["status_counts"], {})

    def test_03_invalid_farm(self):
        with self.assertRaises(ValueError):
            self.report(farm_id="missing")

    def test_04_invalid_date(self):
        with self.assertRaises(ValueError):
            self.report(as_of_date="2026-1-10")

    def test_05_invalid_horizon(self):
        for value in (-1, 366, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.report(horizon_days=value)

    def test_06_invalid_observation_window(self):
        with self.assertRaises(ValueError):
            self.report(observation_days=366)

    def test_07_date_overflow(self):
        with self.assertRaises(ValueError):
            self.report(as_of_date="9999-12-31")

    def test_08_due_today(self):
        self.plan()
        row = self.alerts("preventive")[0]
        self.assertEqual(row["status"], "due")
        self.assertEqual(row["days_until_due"], 0)

    def test_09_overdue(self):
        self.plan(due_date="2026-01-09")
        row = self.alerts("preventive")[0]
        self.assertEqual(row["status"], "overdue")
        self.assertEqual(row["days_until_due"], -1)

    def test_10_upcoming(self):
        self.plan(due_date="2026-01-11")
        self.assertEqual(
            self.alerts("preventive")[0]["status"],
            "upcoming"
        )

    def test_11_outside_horizon(self):
        self.plan(due_date="2026-02-01")
        self.assertEqual(
            self.alerts("preventive", horizon_days=5), []
        )

    def test_12_horizon_boundary(self):
        self.plan(due_date="2026-01-15")
        self.assertEqual(
            len(self.alerts("preventive", horizon_days=5)), 1
        )

    def test_13_future_plan_excluded(self):
        self.plan(
            planned_date="2026-01-11",
            due_date="2026-01-15"
        )
        self.assertEqual(self.alerts("preventive"), [])

    def test_14_rescheduled_plan(self):
        plan = self.plan()

        self.care.reschedule(
            self.farm, plan, "E001", "2026-01-09",
            "2026-01-15", "Updated professional",
            "Synthetic worker", "Recorded reason"
        )

        row = self.alerts("preventive")[0]
        self.assertEqual(row["event_date"], "2026-01-15")
        self.assertEqual(row["professional"], "Updated professional")

    def test_15_future_reschedule_ignored(self):
        plan = self.plan()

        self.care.reschedule(
            self.farm, plan, "E001", "2026-01-11",
            "2026-01-15", "Updated professional",
            "Synthetic worker", "Recorded reason"
        )

        self.assertEqual(
            self.alerts("preventive")[0]["status"], "due"
        )

    def test_16_completed_excluded(self):
        plan = self.plan()

        self.care.complete(
            self.farm, plan, "E001", self.TODAY,
            "Synthetic worker", "Recorded completion"
        )

        self.assertEqual(self.alerts("preventive"), [])

    def test_17_cancelled_excluded(self):
        plan = self.plan()

        self.care.cancel(
            self.farm, plan, "E001", self.TODAY,
            "Synthetic worker", "Recorded cancellation"
        )

        self.assertEqual(self.alerts("preventive"), [])

    def test_18_future_completion_ignored(self):
        plan = self.plan()

        self.care.complete(
            self.farm, plan, "E001", "2026-01-11",
            "Synthetic worker", "Recorded completion"
        )

        self.assertEqual(
            self.alerts("preventive")[0]["status"], "due"
        )

    def test_19_inactive_livestock(self):
        self.plan()

        self.stock.record_exit(
            self.farm, self.animal, 1, "sale"
        )

        self.assertEqual(self.alerts("preventive"), [])

    def test_20_farm_level_plan(self):
        self.plan(
            livestock_id=None,
            category="veterinary_followup"
        )

        row = self.alerts("preventive")[0]
        self.assertIsNone(row["livestock_id"])
        self.assertEqual(
            row["care_category"], "veterinary_followup"
        )

    def test_21_cross_farm_isolation(self):
        self.plan()
        self.receipt()

        self.health.record_observation(
            self.farm, self.animal, self.TODAY,
            "Recorded observation", "Synthetic worker"
        )

        self.assertEqual(
            self.report(farm_id=self.other)["alerts"], []
        )

    def test_22_expiry_boundary(self):
        self.receipt(expiry=self.TODAY)
        row = self.alerts("medication_expiry")[0]
        self.assertEqual(row["status"], "expired")
        self.assertEqual(row["remaining_quantity"], 3)

    def test_23_expiring_remaining_stock(self):
        self.administration()

        row = self.alerts("medication_expiry")[0]

        self.assertEqual(row["status"], "expiring")
        self.assertEqual(row["remaining_quantity"], 2)
        self.assertEqual(row["remaining_value_ugx"], 67)

    def test_24_exhausted_receipt_excluded(self):
        self.administration(quantity=3)

        self.assertEqual(
            self.alerts("medication_expiry"), []
        )

    def test_25_withdrawal_unknown(self):
        self.administration()

        rows = self.alerts("withdrawal")
        self.assertEqual(len(rows), 3)

        for row in rows:
            self.assertEqual(
                row["status"], "withdrawal_unknown"
            )
            self.assertFalse(row["food_safety_clearance"])
            self.assertFalse(row["applicability_verified"])

    def test_26_withdrawal_recorded_active(self):
        self.administration(
            meat_withdrawal_until=self.TODAY
        )

        row = next(
            row for row in self.alerts("withdrawal")
            if row["product"] == "meat"
        )

        self.assertEqual(
            row["status"], "withdrawal_recorded_active"
        )
        self.assertFalse(row["food_safety_clearance"])

    def test_27_elapsed_withdrawal_not_clearance(self):
        self.administration(
            meat_withdrawal_until="2026-01-09"
        )

        self.stock.record_exit(
            self.farm, self.animal, 1, "sale"
        )

        row = next(
            row for row in self.alerts("withdrawal")
            if row["product"] == "meat"
        )

        self.assertEqual(
            row["status"], "withdrawal_date_elapsed_review"
        )
        self.assertFalse(row["food_safety_clearance"])
        self.assertEqual(row["current_population"], 0)

    def test_28_isolation_date_cutoff(self):
        self.health.record_isolation(
            self.farm, self.animal, "2026-01-09",
            "isolate", "Recorded reason"
        )

        self.health.record_isolation(
            self.farm, self.animal, "2026-01-11",
            "release", "Recorded release"
        )

        self.assertEqual(len(self.alerts("isolation")), 1)

        self.assertEqual(
            self.alerts("isolation", as_of_date="2026-01-11"),
            []
        )

    def test_29_observation_window(self):
        for day in (
            "2026-01-02", "2026-01-03",
            "2026-01-10", "2026-01-11",
        ):
            self.health.record_observation(
                self.farm, self.animal, day,
                "Recorded symptom", "Synthetic worker"
            )

        rows = self.alerts(
            "health_observation", observation_days=7
        )

        self.assertEqual(
            [row["event_date"] for row in rows],
            ["2026-01-03", "2026-01-10"]
        )

        for row in rows:
            self.assertIsNone(row["diagnosis"])
            self.assertFalse(row["resolution_known"])

    def test_30_read_only_deterministic_report(self):
        self.plan()
        self.administration()

        self.health.record_isolation(
            self.farm, self.animal, self.TODAY,
            "isolate", "Recorded reason"
        )

        before = self.db.total_changes
        snapshot = list(self.db.iterdump())

        self.db.execute("PRAGMA query_only=ON")

        first = self.report()
        second = self.report()

        self.assertEqual(first, second)
        self.assertEqual(self.db.total_changes, before)
        self.assertEqual(list(self.db.iterdump()), snapshot)
        self.assertFalse(self.db.in_transaction)

        identifiers = [
            row["alert_id"] for row in first["alerts"]
        ]

        self.assertEqual(
            len(identifiers), len(set(identifiers))
        )

        self.assertFalse(first["clinical_assessment"])
        self.assertFalse(first["food_safety_clearance"])
        self.assertFalse(first["notification_delivery"])
        self.assertFalse(
            first["historical_population_reconstructed"]
        )

        self.assertEqual(
            sum(first["status_counts"].values()),
            first["total_alerts"]
        )

        self.assertEqual(
            self.db.execute("PRAGMA integrity_check").fetchone()[0],
            "ok"
        )

        self.assertEqual(
            self.db.execute("PRAGMA foreign_key_check").fetchall(),
            []
        )


if __name__ == "__main__":
    unittest.main()
