"""Loopback tests using isolated synthetic records."""

import unittest

from contextlib import closing
from uuid import uuid4

import test_security_http as harness

from agri_api.security import READ_ROUTES, WRITE_ROUTES
from agri_core.database import open_database
from agri_core.registry import LivestockRegistry


BASE = "/api/v1/farms/{farm_id}/veterinary/preventive"


class PreventiveHttpTests(unittest.TestCase):

    setUpClass = classmethod(
        harness.SecurityHttpTests.setUpClass.__func__
    )

    stop_server = classmethod(
        harness.SecurityHttpTests.stop_server.__func__
    )

    request = harness.SecurityHttpTests.request

    def setUp(self):

        self.base_path = BASE.format(
            farm_id=self.farm
        )

        self.plans = self.base_path + "/plans"

        self.report = (
            self.base_path
            + "/reminders?as_of_date=2026-01-10"
        )

        self.body = dict(
            code=str(uuid4()),
            category="health_check",
            title="Synthetic",
            professional="Recorded professional",
            instructions="Synthetic record",
            planned_date="2026-01-01",
            due_date="2026-01-10",
        )

        self.event = dict(
            code=str(uuid4()),
            event_date="2026-01-10",
            recorded_by="Fixture",
        )

    def create(self, **changes):

        status, data = self.request(
            self.plans,
            self.owner,
            dict(self.body, **changes),
        )

        self.assertEqual(status, 201, data)

        return self.plans + "/" + data["id"]

    def read(self, path):

        status, data = self.request(
            path,
            self.viewer,
        )

        self.assertEqual(status, 200, data)

        return data

    def test_01_policy(self):

        plans = BASE + "/plans"
        one = plans + "/{plan_id}"

        self.assertEqual(
            {
                path for path in READ_ROUTES
                if path.startswith(BASE)
            },
            {
                plans,
                one,
                one + "/history",
                BASE + "/reminders",
            },
        )

        self.assertEqual(
            {
                path for path in WRITE_ROUTES
                if path.startswith(BASE)
            },
            {
                plans,
                one + "/reschedule",
                one + "/cancel",
                one + "/complete",
            },
        )

    def test_02_missing_session(self):

        self.assertEqual(
            self.request(self.report)[0],
            401,
        )

    def test_03_maintainer_denied(self):

        self.assertEqual(
            self.request(
                self.plans,
                self.maintainer,
            )[0],
            403,
        )

    def test_04_cross_farm(self):

        path = self.report.replace(
            self.farm,
            self.other,
        )

        self.assertEqual(
            self.request(path, self.owner)[0],
            403,
        )

    def test_05_foreign_plan(self):

        token = self.store.issue(
            "other-preventive",
            "owner",
            self.other,
        )

        path = self.create().replace(
            self.farm,
            self.other,
        )

        self.assertEqual(
            self.request(path, token)[0],
            404,
        )

        self.assertEqual(
            self.request(
                path + "/cancel",
                token,
                dict(self.event, reason="Test"),
            )[0],
            404,
        )

    def test_06_viewer_denied(self):

        plan = self.create()

        operations = [
            (
                self.plans,
                self.body,
            ),
            (
                plan + "/complete",
                dict(self.event, notes="Test"),
            ),
            (
                plan + "/cancel",
                dict(self.event, reason="Test"),
            ),
            (
                plan + "/reschedule",
                dict(
                    self.event,
                    reason="Test",
                    professional="A",
                    new_due_date="2026-01-11",
                ),
            ),
        ]

        for path, body in operations:

            with self.subTest(path=path):

                self.assertEqual(
                    self.request(
                        path,
                        self.viewer,
                        body,
                    )[0],
                    403,
                )

        self.assertEqual(
            self.read(plan + "/history"),
            [],
        )

    def test_07_worker_write(self):

        self.assertEqual(
            self.request(
                self.plans,
                self.worker,
                self.body,
            )[0],
            201,
        )

    def test_08_duplicate_plan(self):

        self.create()

        self.assertEqual(
            self.request(
                self.plans,
                self.owner,
                self.body,
            )[0],
            409,
        )

    def test_09_reschedule(self):

        path = self.create()

        body = dict(
            self.event,
            reason="Change",
            professional="Fixture",
            new_due_date="2026-01-12",
        )

        self.assertEqual(
            self.request(
                path + "/reschedule",
                self.worker,
                body,
            )[0],
            201,
        )

        self.assertEqual(
            self.read(path)["current_due_date"],
            "2026-01-12",
        )

        self.assertEqual(
            self.read(path + "/history")[0]["action"],
            "reschedule",
        )

    def test_10_complete(self):

        path = self.create()

        self.assertEqual(
            self.request(
                path + "/complete",
                self.owner,
                dict(self.event, notes="Done"),
            )[0],
            201,
        )

        self.assertEqual(
            self.read(path)["status"],
            "completed",
        )

        self.assertNotIn(
            path.split("/")[-1],
            [
                alert["source_id"]
                for alert in self.read(self.report)["alerts"]
            ],
        )

    def test_11_cancel_terminal(self):

        path = self.create()

        self.assertEqual(
            self.request(
                path + "/cancel",
                self.owner,
                dict(self.event, reason="Test"),
            )[0],
            201,
        )

        self.assertEqual(
            self.read(path)["status"],
            "cancelled",
        )

        body = dict(
            self.event,
            code=str(uuid4()),
            notes="Rejected",
        )

        self.assertEqual(
            self.request(
                path + "/complete",
                self.owner,
                body,
            )[0],
            409,
        )

        self.assertEqual(
            len(self.read(path + "/history")),
            1,
        )

    def test_12_livestock_filter_and_evidence(self):

        with closing(open_database(self.db_path)) as db:

            animal = LivestockRegistry(db).register(
                self.farm,
                str(uuid4()),
                "goat",
            )

        path = self.create(
            category="vaccination",
            livestock_id=animal,
        )

        self.assertEqual(
            self.read(
                self.plans + "?livestock_id=" + animal
            ),
            [self.read(path)],
        )

        self.assertEqual(
            self.request(
                path + "/complete",
                self.owner,
                dict(self.event, notes="Test"),
            )[0],
            409,
        )

        self.assertEqual(
            self.read(path + "/history"),
            [],
        )

    def test_13_bad_input(self):

        changes = [
            dict(title=" "),
            dict(planned_date="2026-02-30"),
            dict(category="other"),
            dict(farm_id=self.other),
            dict(livestock_id="bad"),
        ]

        for change in changes:

            with self.subTest(change=change):

                self.assertEqual(
                    self.request(
                        self.plans,
                        self.owner,
                        dict(self.body, **change),
                    )[0],
                    422,
                )

    def test_14_invalid_report(self):

        paths = [
            self.report + "&horizon_days=366",
            self.report + "&observation_days=-1",
            self.report.replace("01-10", "02-30"),
        ]

        for path in paths:

            with self.subTest(path=path):

                self.assertEqual(
                    self.request(
                        path,
                        self.viewer,
                    )[0],
                    422,
                )

    def test_15_reminder_boundaries(self):

        key = self.create().split("/")[-1]

        cases = [
            ("09", "upcoming"),
            ("10", "due"),
            ("11", "overdue"),
        ]

        for day, expected in cases:

            with self.subTest(day=day):

                data = self.read(
                    self.report.replace(
                        "01-10",
                        "01-" + day,
                    )
                )

                self.assertEqual(
                    [
                        alert["status"]
                        for alert in data["alerts"]
                        if alert["source_id"] == key
                    ],
                    [expected],
                )

                for flag in (
                    "clinical_assessment",
                    "food_safety_clearance",
                    "notification_delivery",
                ):
                    self.assertIs(data[flag], False)
