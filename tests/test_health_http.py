import unittest

from contextlib import closing
from uuid import uuid4

import test_security_http as harness

from agri_api.health_routes import (
    HEALTH_READ_ROUTES, HEALTH_WRITE_ROUTES,
)
from agri_api.security import READ_ROUTES, WRITE_ROUTES
from agri_core.database import open_database
from agri_core.registry import LivestockRegistry


class HealthHttpTests(unittest.TestCase):
    setUpClass = classmethod(
        harness.SecurityHttpTests.setUpClass.__func__
    )
    stop_server = classmethod(
        harness.SecurityHttpTests.stop_server.__func__
    )
    request = harness.SecurityHttpTests.request

    def setUp(self):
        with closing(open_database(self.db_path)) as db:
            stock = LivestockRegistry(db)
            self.animal = stock.register(
                self.farm, str(uuid4()), "goat"
            )
            self.foreign = stock.register(
                self.other, str(uuid4()), "goat"
            )

        self.prefix = self.path(self.farm, self.animal)

    def path(self, farm, animal):
        return (
            f"/api/v1/farms/{farm}/livestock/"
            f"{animal}/health"
        )

    def visit(self, **changes):
        data = {
            "visit_date": "2026-01-10",
            "professional": "Synthetic professional",
            "observations": "Recorded examination",
            "cost_ugx": 25000,
        }
        data.update(changes)
        return data

    def observation(self, **changes):
        data = {
            "observed_date": "2026-01-10",
            "symptoms": "Recorded reduced appetite",
            "recorded_by": "Synthetic worker",
            "affected_quantity": 1,
        }
        data.update(changes)
        return data

    def isolation(self, **changes):
        data = {
            "event_date": "2026-01-10",
            "action": "isolate",
            "reason": "Recorded professional instruction",
        }
        data.update(changes)
        return data

    def death(self, animal=None, farm=None, kind="death"):
        animal = animal or self.animal
        farm = farm or self.farm

        with closing(open_database(self.db_path)) as db:
            LivestockRegistry(db).record_exit(
                farm, animal, 1, kind
            )
            event = db.execute(
                """SELECT * FROM livestock_events
                   WHERE livestock_id=? AND event_type=?
                   ORDER BY rowid DESC LIMIT 1""",
                (animal, kind),
            ).fetchone()

            return {
                "death_event_id": event["id"],
                "recorded_date": event["created_at"][:10],
                "cause": "Cause not established",
                "confirmation_status": "unknown",
                "recorded_by": "Synthetic worker",
            }

    def test_01_route_contract(self):
        self.assertEqual(len(HEALTH_READ_ROUTES), 5)
        self.assertEqual(len(HEALTH_WRITE_ROUTES), 4)
        self.assertTrue(HEALTH_READ_ROUTES <= READ_ROUTES)
        self.assertTrue(HEALTH_WRITE_ROUTES <= WRITE_ROUTES)

    def test_02_owner_visit(self):
        status, body = self.request(
            self.prefix + "/visits", self.owner, self.visit()
        )
        self.assertEqual(status, 201)
        self.assertIn("id", body)

    def test_03_visit_history(self):
        status, created = self.request(
            self.prefix + "/visits", self.owner, self.visit()
        )
        self.assertEqual(status, 201)

        status, body = self.request(
            self.prefix + "/visits", self.viewer
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(body["items"]), 1)
        self.assertEqual(body["items"][0]["id"], created["id"])
        self.assertEqual(body["items"][0]["cost_ugx"], 25000)

    def test_04_worker_observation(self):
        status, _ = self.request(
            self.prefix + "/observations",
            self.worker, self.observation()
        )
        self.assertEqual(status, 201)

    def test_05_observation_history(self):
        status, created = self.request(
            self.prefix + "/observations",
            self.worker, self.observation()
        )
        self.assertEqual(status, 201)

        status, body = self.request(
            self.prefix + "/observations", self.viewer
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["items"][0]["id"], created["id"])

    def test_06_isolation_lifecycle(self):
        status, _ = self.request(
            self.prefix + "/isolation",
            self.owner, self.isolation()
        )
        self.assertEqual(status, 201)

        status, body = self.request(
            self.prefix + "/isolation/status", self.viewer
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["isolated"])

        status, _ = self.request(
            self.prefix + "/isolation", self.worker,
            self.isolation(
                action="release", event_date="2026-01-11"
            ),
        )
        self.assertEqual(status, 201)

        status, body = self.request(
            self.prefix + "/isolation/status", self.viewer
        )
        self.assertEqual(status, 200)
        self.assertFalse(body["isolated"])

    def test_07_isolation_history(self):
        status, _ = self.request(
            self.prefix + "/isolation",
            self.owner, self.isolation()
        )
        self.assertEqual(status, 201)

        status, body = self.request(
            self.prefix + "/isolation", self.viewer
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(body["items"]), 1)

    def test_08_invalid_isolation_transition(self):
        status, body = self.request(
            self.prefix + "/isolation", self.owner,
            self.isolation(action="release")
        )
        self.assertEqual(status, 409)
        self.assertEqual(body["detail"], "Health operation rejected")

    def test_09_mortality_record(self):
        data = self.death()

        status, created = self.request(
            self.prefix + "/mortality", self.owner, data
        )
        self.assertEqual(status, 201)

        status, body = self.request(
            self.prefix + "/mortality", self.viewer
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["items"][0]["id"], created["id"])

        with closing(open_database(self.db_path)) as db:
            row = db.execute(
                "SELECT remaining_quantity FROM livestock WHERE id=?",
                (self.animal,),
            ).fetchone()
            self.assertEqual(row[0], 0)

            count = db.execute(
                """SELECT COUNT(*) FROM livestock_events
                   WHERE livestock_id=? AND event_type='death'""",
                (self.animal,),
            ).fetchone()[0]
            self.assertEqual(count, 1)

    def test_10_duplicate_mortality(self):
        data = self.death()

        status, _ = self.request(
            self.prefix + "/mortality", self.owner, data
        )
        self.assertEqual(status, 201)

        status, body = self.request(
            self.prefix + "/mortality", self.owner, data
        )
        self.assertEqual(status, 409)
        self.assertEqual(body["detail"], "Health operation rejected")

    def test_11_confirmed_requires_professional(self):
        data = self.death()
        data["confirmation_status"] = "confirmed"

        status, _ = self.request(
            self.prefix + "/mortality", self.owner, data
        )
        self.assertEqual(status, 409)

    def test_12_sale_not_death(self):
        status, _ = self.request(
            self.prefix + "/mortality", self.owner,
            self.death(kind="sale")
        )
        self.assertEqual(status, 404)

    def test_13_foreign_death_reference(self):
        status, _ = self.request(
            self.prefix + "/mortality", self.owner,
            self.death(self.foreign, self.other)
        )
        self.assertEqual(status, 404)

    def test_14_missing_session(self):
        for suffix in (
            "/visits", "/observations", "/isolation",
            "/isolation/status", "/mortality",
        ):
            with self.subTest(suffix=suffix):
                status, _ = self.request(self.prefix + suffix)
                self.assertEqual(status, 401)

    def test_15_invalid_session(self):
        status, _ = self.request(
            self.prefix + "/visits", "invalid"
        )
        self.assertEqual(status, 401)

    def test_16_viewer_write_denied(self):
        for suffix, data in (
            ("/visits", self.visit()),
            ("/observations", self.observation()),
            ("/isolation", self.isolation()),
            ("/mortality", {
                "death_event_id": str(uuid4()),
                "recorded_date": "2026-01-10",
                "cause": "Unknown",
                "confirmation_status": "unknown",
                "recorded_by": "Synthetic worker",
            }),
        ):
            with self.subTest(suffix=suffix):
                status, _ = self.request(
                    self.prefix + suffix, self.viewer, data
                )
                self.assertEqual(status, 403)

    def test_17_cross_farm_denied(self):
        path = self.path(self.other, self.foreign) + "/visits"

        status, _ = self.request(path, self.owner)
        self.assertEqual(status, 403)

        status, _ = self.request(
            path, self.owner, self.visit()
        )
        self.assertEqual(status, 403)

    def test_18_foreign_animal_hidden(self):
        path = self.path(self.farm, self.foreign) + "/visits"

        status, _ = self.request(path, self.owner)
        self.assertEqual(status, 404)

        status, _ = self.request(
            path, self.owner, self.visit()
        )
        self.assertEqual(status, 404)

    def test_19_maintainer_denied(self):
        status, _ = self.request(
            self.prefix + "/visits", self.maintainer
        )
        self.assertEqual(status, 403)

    def test_20_revoked_session(self):
        token = self.store.issue(
            str(uuid4()), "owner", self.farm
        )
        self.store.revoke(token)

        status, _ = self.request(
            self.prefix + "/visits", token
        )
        self.assertEqual(status, 401)

    def test_21_expired_session(self):
        subject = str(uuid4())
        token = self.store.issue(subject, "owner", self.farm)

        with closing(self.store.connect()) as db:
            with db:
                db.execute(
                    "UPDATE sessions SET expires_at=0 WHERE subject_id=?",
                    (subject,),
                )

        status, _ = self.request(
            self.prefix + "/visits", token
        )
        self.assertEqual(status, 401)

    def test_22_invalid_date(self):
        status, _ = self.request(
            self.prefix + "/visits", self.owner,
            self.visit(visit_date="2026-02-30")
        )
        self.assertEqual(status, 422)

    def test_23_strict_integer(self):
        for value in (True, "100", 1.5, -1):
            with self.subTest(value=value):
                status, _ = self.request(
                    self.prefix + "/visits", self.owner,
                    self.visit(cost_ugx=value)
                )
                self.assertEqual(status, 422)

    def test_24_extra_field_rejected(self):
        status, _ = self.request(
            self.prefix + "/visits", self.owner,
            self.visit(farm_id=self.other)
        )
        self.assertEqual(status, 422)

    def test_25_blank_professional(self):
        status, _ = self.request(
            self.prefix + "/visits", self.owner,
            self.visit(professional="   ")
        )
        self.assertEqual(status, 422)

    def test_26_population_bound(self):
        status, body = self.request(
            self.prefix + "/observations", self.owner,
            self.observation(affected_quantity=2)
        )
        self.assertEqual(status, 409)
        self.assertEqual(body["detail"], "Health operation rejected")

    def test_27_inactive_animal(self):
        self.death()

        status, _ = self.request(
            self.prefix + "/visits", self.owner, self.visit()
        )
        self.assertEqual(status, 409)

        status, body = self.request(
            self.prefix + "/visits", self.viewer
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["items"], [])

    def test_28_invalid_uuid(self):
        status, _ = self.request(
            self.path(self.farm, "invalid") + "/visits",
            self.owner,
        )
        self.assertEqual(status, 422)

    def test_29_failed_write_is_atomic(self):
        status, _ = self.request(
            self.prefix + "/observations", self.owner,
            self.observation(affected_quantity=2)
        )
        self.assertEqual(status, 409)

        status, body = self.request(
            self.prefix + "/observations", self.viewer
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["items"], [])

    def test_30_database_integrity(self):
        with closing(open_database(self.db_path)) as db:
            self.assertEqual(
                db.execute("PRAGMA user_version").fetchone()[0],
                13,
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
