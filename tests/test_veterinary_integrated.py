"""Integrated veterinary acceptance using synthetic records."""

import sqlite3
import unittest

from uuid import uuid4

import test_security_http as http

from agri_core.database import open_database
from agri_core.registry import LivestockRegistry
from agri_core.health import HealthRegistry
from agri_core.medicine import MedicineRegistry
from agri_core.treatment import TreatmentRegistry
from agri_core.health_reminders import HealthReminderEngine
from agri_core.preventive import PreventiveRegistry


START = "2026-01-01"
DAY = "2026-01-10"


class VeterinaryIntegration(unittest.TestCase):

    setUpClass = classmethod(
        http.SecurityHttpTests.setUpClass.__func__
    )

    stop_server = classmethod(
        http.SecurityHttpTests.stop_server.__func__
    )

    request = http.SecurityHttpTests.request

    def setUp(self):

        self.db = db = open_database(
            self.db_path
        )

        self.addCleanup(db.close)

        stock = LivestockRegistry(db)

        self.f = f = stock.register_farm(
            str(uuid4())
        )

        self.a = stock.register(
            f,
            "A",
            "goat",
        )

        self.writer = self.store.issue(
            "integration",
            "owner",
            f,
        )

        self.reader = self.store.issue(
            "review",
            "viewer",
            f,
        )

        self.basepath = (
            f"/api/v1/farms/{f}/veterinary/preventive"
        )

        self.med = m = MedicineRegistry(db)

        self.tx = TreatmentRegistry(db)

        self.item = m.register_medicine(
            f,
            "M",
            "Fixture",
            "Label",
            "Liquid",
            "microlitre",
        )

        supplier = m.register_supplier(
            f,
            "Fixture",
        )

        self.r = m.receive(
            f,
            self.item,
            supplier,
            "R",
            "LOT",
            START,
            "2026-06-01",
            3,
            100,
        )

        self.t = self.tx.register_treatment(
            f,
            self.a,
            self.item,
            "T",
            START,
            "Vet",
            "Fixture",
            "Test",
        )

    def dose(self, code="A", qty=1):

        return self.tx.administer(
            self.f,
            self.t,
            self.r,
            code,
            DAY,
            qty,
            1,
            "Fixture",
            "Unknown",
        )

    def balance(self):

        return self.med.receipt_balance(
            self.f,
            self.r,
            DAY,
        )

    def plan(self, category="vaccination"):

        body = dict(
            code="P",
            category=category,
            livestock_id=self.a,
            title="Fixture",
            planned_date=START,
            due_date=DAY,
            professional="Vet",
            instructions="Test",
        )

        status, data = self.request(
            self.basepath + "/plans",
            self.writer,
            body,
        )

        self.assertEqual(
            status,
            201,
            data,
        )

        return data["id"]

    def report(self):

        path = (
            self.basepath
            + "/reminders?as_of_date="
            + DAY
        )

        status, data = self.request(
            path,
            self.reader,
        )

        self.assertEqual(
            status,
            200,
            data,
        )

        domain_report = HealthReminderEngine(
            self.db
        ).report(
            self.f,
            DAY,
        )

        self.assertEqual(
            data,
            domain_report,
        )

        return data

    def test_01_visit_observation(self):

        health = HealthRegistry(
            self.db
        )

        visit = health.record_visit(
            self.f,
            self.a,
            DAY,
            "Vet",
            "Fixture",
            500,
        )

        observation = health.record_observation(
            self.f,
            self.a,
            DAY,
            "Fixture",
            "Keeper",
        )

        self.assertEqual(
            health.visits(
                self.f,
                self.a,
            )[0]["id"],
            visit,
        )

        self.assertIn(
            observation,
            [
                alert["source_id"]
                for alert in self.report()["alerts"]
            ],
        )

        purchases = self.med.expenditure(
            self.f,
            START,
            DAY,
        )

        self.assertEqual(
            purchases["purchase_expenditure_ugx"],
            100,
        )

    def test_02_conservation(self):

        first = self.dose()

        balance = self.balance()

        self.assertEqual(
            balance["remaining_quantity"],
            2,
        )

        self.assertEqual(
            balance["remaining_value_ugx"]
            + first["cost_ugx"],
            100,
        )

        second = self.dose(
            "B",
            2,
        )

        self.assertEqual(
            first["cost_ugx"]
            + second["cost_ugx"],
            100,
        )

        self.assertEqual(
            self.balance()["remaining_quantity"],
            0,
        )

        self.assertEqual(
            self.balance()["remaining_value_ugx"],
            0,
        )

        consumption = self.tx.treatment_expenditure(
            self.f,
            START,
            DAY,
        )

        self.assertEqual(
            consumption["medication_consumption_cost_ugx"],
            100,
        )

        purchases = self.med.expenditure(
            self.f,
            START,
            DAY,
        )

        self.assertEqual(
            purchases["purchase_expenditure_ugx"],
            100,
        )

    def lifecycle(self, category):

        plan = self.plan(category)

        path = (
            self.basepath
            + "/plans/"
            + plan
        )

        self.assertIn(
            plan,
            [
                alert["source_id"]
                for alert in self.report()["alerts"]
            ],
        )

        evidence = self.dose()["id"]

        before = self.balance()

        body = dict(
            code="C",
            event_date=DAY,
            recorded_by="Fixture",
            notes="Test",
            administration_id=evidence,
        )

        status, result = self.request(
            path + "/complete",
            self.writer,
            body,
        )

        self.assertEqual(
            status,
            201,
            result,
        )

        self.assertEqual(
            self.balance(),
            before,
        )

        self.assertNotIn(
            plan,
            [
                alert["source_id"]
                for alert in self.report()["alerts"]
            ],
        )

        status, state = self.request(
            path,
            self.reader,
        )

        self.assertEqual(
            status,
            200,
        )

        self.assertEqual(
            state["status"],
            "completed",
        )

        domain_state = PreventiveRegistry(
            self.db
        ).state(
            self.f,
            plan,
        )

        self.assertEqual(
            state,
            domain_state,
        )

        with open_database(self.db_path) as reopened:

            self.addCleanup(
                reopened.close
            )

            events = PreventiveRegistry(
                reopened
            ).history(
                self.f,
                plan,
            )

            self.assertEqual(
                [
                    event["administration_id"]
                    for event in events
                ],
                [evidence],
            )

            self.assertEqual(
                reopened.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0],
                "ok",
            )

            self.assertFalse(
                reopened.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()
            )

    def test_03_vaccination(self):

        self.lifecycle(
            "vaccination"
        )

    def test_04_deworming(self):

        self.lifecycle(
            "deworming"
        )

    def test_05_withdrawal(self):

        key = self.dose()["id"]

        report = self.report()

        alerts = [
            alert
            for alert in report["alerts"]
            if alert["source_id"] == key
        ]

        self.assertEqual(
            {
                alert["product"]
                for alert in alerts
            },
            {
                "meat",
                "milk",
                "egg",
            },
        )

        self.assertEqual(
            {
                alert["status"]
                for alert in alerts
            },
            {
                "withdrawal_unknown",
            },
        )

        self.assertIs(
            report["food_safety_clearance"],
            False,
        )

    def test_06_isolation(self):

        plan = self.plan()

        path = (
            self.basepath
            + "/plans/"
            + plan
        )

        self.assertEqual(
            self.request(
                path,
                self.owner,
            )[0],
            403,
        )

        foreign = path.replace(
            self.f,
            self.farm,
        )

        self.assertEqual(
            self.request(
                foreign,
                self.owner,
            )[0],
            404,
        )

        body = dict(
            code="X",
            event_date=DAY,
            recorded_by="Fixture",
            reason="Test",
        )

        self.assertEqual(
            self.request(
                path + "/cancel",
                self.reader,
                body,
            )[0],
            403,
        )

        self.assertEqual(
            PreventiveRegistry(
                self.db
            ).history(
                self.f,
                plan,
            ),
            [],
        )

        with self.assertRaises(ValueError):

            self.med.receipt_balance(
                self.farm,
                self.r,
                DAY,
            )

    def test_07_rollback(self):

        before = self.balance()

        self.db.execute(
            """
            CREATE TEMP TRIGGER fail_record
            AFTER INSERT ON medication_administrations
            BEGIN
                SELECT RAISE(ABORT,'fixture');
            END
            """
        )

        with self.assertRaises(
            sqlite3.IntegrityError
        ):
            self.dose()

        self.assertFalse(
            self.db.in_transaction
        )

        self.assertEqual(
            self.balance(),
            before,
        )

        self.assertEqual(
            self.tx.administrations(
                self.f,
                self.t,
            ),
            [],
        )

        self.db.execute(
            "DROP TRIGGER temp.fail_record"
        )

        self.dose()

        self.assertEqual(
            self.balance()["remaining_quantity"],
            2,
        )
