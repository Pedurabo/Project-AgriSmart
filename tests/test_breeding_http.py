"""Authenticated loopback breeding acceptance tests."""

import unittest

from contextlib import closing
from uuid import uuid4

import test_security_http as harness

from agri_core.database import open_database
from agri_core.registry import LivestockRegistry


class BreedingHttpTests(unittest.TestCase):

    setUpClass = classmethod(
        harness.SecurityHttpTests.setUpClass.__func__
    )

    stop_server = classmethod(
        harness.SecurityHttpTests.stop_server.__func__
    )

    request = harness.SecurityHttpTests.request

    def route(self, suffix, farm=None):
        return f"/api/v1/farms/{farm or self.farm}{suffix}"

    def animal(self, farm=None):

        with closing(open_database(self.db_path)) as db:

            return LivestockRegistry(db).register(
                farm_id=farm or self.farm,
                code=str(uuid4()),
                species="pig",
                sex="female",
            )

    def pregnancy(self, token=None):

        status, result = self.request(
            self.route("/pregnancies"),
            token or self.owner,
            {
                "dam_id": self.animal(),
                "breeding_date": "2026-01-01",
                "expected_date": "2026-04-25",
            },
        )

        self.assertEqual(status, 201)

        return result["id"]

    def birth(self, pregnancy):

        return self.request(
            self.route(f"/pregnancies/{pregnancy}/birth"),
            self.owner,
            {
                "birth_date": "2026-04-25",
                "live_quantity": 8,
                "stillborn_quantity": 1,
                "batch_code": str(uuid4()),
            },
        )

    def population_count(self):

        status, result = self.request(
            self.route("/population"), self.owner
        )

        self.assertEqual(status, 200)

        return result["pig"]

    def test_01_owner_registration(self):
        self.pregnancy()

    def test_02_worker_registration(self):
        self.pregnancy(self.worker)

    def test_03_missing_session(self):

        status, _ = self.request(
            self.route("/pregnancies")
        )

        self.assertEqual(status, 401)

    def test_04_viewer_read(self):

        status, result = self.request(
            self.route("/pregnancies"), self.viewer
        )

        self.assertEqual(status, 200)
        self.assertIn("items", result)

    def test_05_viewer_write_denied(self):

        status, _ = self.request(
            self.route("/pregnancies"),
            self.viewer,
            {
                "dam_id": self.animal(),
                "breeding_date": "2026-01-01",
            },
        )

        self.assertEqual(status, 403)

    def test_06_cross_farm_denied(self):

        status, _ = self.request(
            self.route("/pregnancies", self.other),
            self.owner,
        )

        self.assertEqual(status, 403)

    def test_07_foreign_animal(self):

        status, _ = self.request(
            self.route("/pregnancies"),
            self.owner,
            {
                "dam_id": self.animal(self.other),
                "breeding_date": "2026-01-01",
            },
        )

        self.assertEqual(status, 404)

    def test_08_maintainer_denied(self):

        status, _ = self.request(
            self.route("/births"),
            self.maintainer,
        )

        self.assertEqual(status, 403)

    def test_09_birth_population(self):

        pregnancy = self.pregnancy()

        before = self.population_count()

        status, result = self.birth(pregnancy)

        self.assertEqual(status, 201)
        self.assertEqual(result["live_quantity"], 8)
        self.assertEqual(self.population_count(), before + 8)

    def test_10_duplicate_birth(self):

        pregnancy = self.pregnancy()

        self.assertEqual(self.birth(pregnancy)[0], 201)

        before = self.population_count()

        self.assertEqual(self.birth(pregnancy)[0], 409)
        self.assertEqual(self.population_count(), before)

    def test_11_invalid_date(self):

        status, _ = self.request(
            self.route("/pregnancies"),
            self.owner,
            {
                "dam_id": self.animal(),
                "breeding_date": "2026-02-30",
            },
        )

        self.assertEqual(status, 422)

    def test_12_invalid_quantity(self):

        pregnancy = self.pregnancy()

        status, _ = self.request(
            self.route(f"/pregnancies/{pregnancy}/birth"),
            self.owner,
            {
                "birth_date": "2026-04-25",
                "live_quantity": -1,
            },
        )

        self.assertEqual(status, 422)

    def test_13_closure(self):

        pregnancy = self.pregnancy()

        status, _ = self.request(
            self.route(f"/pregnancies/{pregnancy}/end"),
            self.owner,
            {"closure_date": "2026-02-01"},
        )

        self.assertEqual(status, 200)
        self.assertEqual(self.birth(pregnancy)[0], 409)

    def test_14_foreign_pregnancy(self):

        pregnancy = self.pregnancy()

        other_owner = self.store.issue(
            "synthetic-other",
            "owner",
            self.other,
        )

        status, _ = self.request(
            self.route(
                f"/pregnancies/{pregnancy}/end",
                self.other,
            ),
            other_owner,
            {"closure_date": "2026-02-01"},
        )

        self.assertEqual(status, 404)

    def test_15_birth_history(self):

        pregnancy = self.pregnancy()

        self.assertEqual(self.birth(pregnancy)[0], 201)

        status, result = self.request(
            self.route("/births"),
            self.viewer,
        )

        self.assertEqual(status, 200)

        self.assertTrue(
            any(
                row["pregnancy_id"] == pregnancy
                for row in result["items"]
            )
        )