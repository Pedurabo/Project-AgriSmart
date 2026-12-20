"""Authenticated lifecycle and farm analytics HTTP tests."""

import unittest

from contextlib import closing
from uuid import uuid4

import test_security_http as harness

from agri_core.breeding import BreedingRegistry
from agri_core.database import open_database
from agri_core.registry import LivestockRegistry


class GrowthHttpTests(unittest.TestCase):

    setUpClass = classmethod(
        harness.SecurityHttpTests.setUpClass.__func__
    )

    stop_server = classmethod(
        harness.SecurityHttpTests.stop_server.__func__
    )

    request = harness.SecurityHttpTests.request

    def route(self, suffix, farm=None):

        return f"/api/v1/farms/{farm or self.farm}{suffix}"

    def batch(self, farm=None, count=8, known_birth=False):

        farm = farm or self.farm

        with closing(open_database(self.db_path)) as db:

            stock = LivestockRegistry(db)

            if not known_birth:

                return stock.register(
                    farm,
                    str(uuid4()),
                    "pig",
                    registration_type="batch",
                    quantity=count,
                )

            dam = stock.register(
                farm, str(uuid4()), "pig", sex="female"
            )

            breeding = BreedingRegistry(db)

            pregnancy = breeding.register_pregnancy(
                farm, dam, "2026-01-01"
            )

            return breeding.record_birth(
                farm, pregnancy, "2026-04-25",
                count, 0, str(uuid4())
            )["offspring_batch_id"]

    def animal_route(self, animal, suffix, farm=None):

        return self.route(
            f"/livestock/{animal}/{suffix}", farm
        )

    def weight(self, animal, token=None, value=15000):

        return self.request(
            self.animal_route(animal, "weights"),
            token or self.owner,
            {
                "event_date": "2026-06-01",
                "average_weight_grams": value,
                "sample_quantity": 1,
            },
        )

    def transfer(self, animal, code):

        return self.request(
            self.animal_route(animal, "transfers"),
            self.owner,
            {
                "event_date": "2026-06-01",
                "individual_code": code,
            },
        )

    def summary(self):

        status, result = self.request(
            self.route("/analytics/reproduction"),
            self.owner,
        )

        self.assertEqual(status, 200)

        return result

    def test_01_owner_weaning(self):

        animal = self.batch()

        status, _ = self.request(
            self.animal_route(animal, "weaning"),
            self.owner,
            {"event_date": "2026-06-01"},
        )

        self.assertEqual(status, 201)

        status, result = self.request(
            self.animal_route(animal, "weaning"),
            self.viewer,
        )

        self.assertEqual(status, 200)
        self.assertTrue(result["weaned"])

    def test_02_worker_weight(self):

        self.assertEqual(
            self.weight(self.batch(), self.worker)[0], 201
        )

    def test_03_viewer_read(self):

        animal = self.batch()

        status, _ = self.request(
            self.animal_route(animal, "weights"),
            self.viewer,
        )

        self.assertEqual(status, 200)

    def test_04_viewer_write_denied(self):

        self.assertEqual(
            self.weight(self.batch(), self.viewer)[0], 403
        )

    def test_05_missing_authentication(self):

        status, _ = self.request(
            self.route("/analytics/reproduction")
        )

        self.assertEqual(status, 401)

    def test_06_cross_farm_route(self):

        status, _ = self.request(
            self.route("/analytics/reproduction", self.other),
            self.owner,
        )

        self.assertEqual(status, 403)

    def test_07_foreign_animal(self):

        status, _ = self.request(
            self.animal_route(self.batch(self.other), "weights"),
            self.owner,
        )

        self.assertEqual(status, 404)

    def test_08_maintainer_denied(self):

        status, _ = self.request(
            self.route("/analytics/reproduction"),
            self.maintainer,
        )

        self.assertEqual(status, 403)

    def test_09_transfer_population(self):

        animal = self.batch()

        before = self.summary()["population"]

        status, result = self.transfer(animal, str(uuid4()))

        self.assertEqual(status, 201)
        self.assertIn("individual_id", result)

        self.assertEqual(
            self.summary()["population"], before
        )

    def test_10_duplicate_transfer_rollback(self):

        animal = self.batch()
        code = str(uuid4())

        self.assertEqual(self.transfer(animal, code)[0], 201)

        before = self.summary()["population"]

        self.assertEqual(self.transfer(animal, code)[0], 409)

        self.assertEqual(
            self.summary()["population"], before
        )

    def test_11_known_age(self):

        animal = self.batch(known_birth=True)

        status, result = self.request(
            self.animal_route(animal, "age?as_of=2026-05-25"),
            self.viewer,
        )

        self.assertEqual(status, 200)
        self.assertEqual(result["age_days"], 30)

    def test_12_unknown_age(self):

        animal = self.batch()

        status, result = self.request(
            self.animal_route(animal, "age?as_of=2026-06-01"),
            self.owner,
        )

        self.assertEqual(status, 200)
        self.assertIsNone(result["age_days"])

    def test_13_invalid_weight(self):

        self.assertEqual(
            self.weight(self.batch(), value=-1)[0], 422
        )

    def test_14_invalid_date(self):

        status, _ = self.request(
            self.animal_route(self.batch(), "weaning"),
            self.owner,
            {"event_date": "2026-02-30"},
        )

        self.assertEqual(status, 422)

    def test_15_invalid_readiness_type(self):

        status, _ = self.request(
            self.animal_route(self.batch(), "market-readiness"),
            self.owner,
            {
                "event_date": "2026-06-01",
                "ready": "true",
            },
        )

        self.assertEqual(status, 422)

    def test_16_market_status(self):

        animal = self.batch()

        status, _ = self.request(
            self.animal_route(animal, "market-readiness"),
            self.owner,
            {"event_date": "2026-06-01", "ready": True},
        )

        self.assertEqual(status, 201)

        status, result = self.request(
            self.animal_route(animal, "market-readiness"),
            self.viewer,
        )

        self.assertEqual(status, 200)
        self.assertTrue(result["ready"])

    def test_17_transfer_history(self):

        animal = self.batch()

        self.assertEqual(
            self.transfer(animal, str(uuid4()))[0], 201
        )

        status, result = self.request(
            self.animal_route(animal, "transfers"),
            self.viewer,
        )

        self.assertEqual(status, 200)
        self.assertEqual(len(result["items"]), 1)

    def test_18_reproduction_summary(self):

        before = self.summary()["reproduction"]["pig"]["live_births"]

        self.batch(count=6, known_birth=True)

        after = self.summary()["reproduction"]["pig"]["live_births"]

        self.assertEqual(after, before + 6)

    def test_19_no_double_counted_arrivals(self):

        animal = self.batch()

        before = self.summary()["lifecycle"]["pig"]

        self.assertEqual(
            self.transfer(animal, str(uuid4()))[0], 201
        )

        after = self.summary()["lifecycle"]["pig"]

        self.assertEqual(
            before["registered_arrivals"],
            after["registered_arrivals"],
        )

        self.assertEqual(
            before["individual_transfers"] + 1,
            after["individual_transfers"],
        )

    def test_20_revoked_session(self):

        token = self.store.issue(
            "synthetic-revoked-growth",
            "owner",
            self.farm,
        )

        self.store.revoke(token)

        status, _ = self.request(
            self.route("/analytics/reproduction"),
            token,
        )

        self.assertEqual(status, 401)