import sqlite3
import tempfile
import unittest

from contextlib import closing
from datetime import date
from pathlib import Path

from agri_core.database import (
    open_database, STATEMENTS,
    MIGRATION_V002, MIGRATION_V003,
    MIGRATION_V004, MIGRATION_V005,
    MIGRATION_V006,
)
from agri_core.registry import LivestockRegistry
from agri_core.breeding import BreedingRegistry
from agri_core.health import HealthRegistry


class HealthTests(unittest.TestCase):

    def setUp(self):
        self.db = open_database()
        self.addCleanup(self.db.close)
        self.stock = LivestockRegistry(self.db)
        self.health = HealthRegistry(self.db)
        self.farm = self.stock.register_farm("Synthetic Farm")
        self.other = self.stock.register_farm("Other Farm")
        self.animal = self.stock.register(
            self.farm, "P001", "pig", sex="female"
        )
        self.batch = self.stock.register(
            self.farm, "B001", "pig",
            registration_type="batch", quantity=5
        )
        self.today = date.today().isoformat()

    def visit(self, cost=50000):
        return self.health.record_visit(
            self.farm, self.animal, self.today,
            "Synthetic professional", "Recorded examination",
            cost,
        )

    def death(self, livestock_id=None, quantity=1):
        livestock_id = livestock_id or self.animal
        self.stock.record_exit(
            self.farm, livestock_id, quantity, "death"
        )
        return self.stock.history(
            self.farm, livestock_id
        )[-1]["id"]

    def document(self, event, status="suspected", vet=None):
        return self.health.document_mortality(
            self.farm, self.animal, event, self.today,
            "Recorded cause", status, "Synthetic worker", vet
        )

    def test_01_schema(self):
        self.assertEqual(
            self.db.execute("PRAGMA user_version").fetchone()[0],
            12,
        )

    def test_02_visit(self):
        identifier = self.visit()
        row = self.health.visits(
            self.farm, self.animal
        )[0]
        self.assertEqual(row["id"], identifier)
        self.assertEqual(row["cost_ugx"], 50000)

    def test_03_invalid_cost(self):
        for value in (-1, True, 1.5, 2**63):
            with self.assertRaises(ValueError):
                self.visit(value)
        self.assertEqual(
            self.health.visits(self.farm, self.animal), []
        )

    def test_04_observation(self):
        self.health.record_observation(
            self.farm, self.batch, self.today,
            "Reduced appetite", "Worker", 3
        )
        self.assertEqual(
            self.health.observations(
                self.farm, self.batch
            )[0]["affected_quantity"], 3
        )

    def test_05_quantity_validation(self):
        for value in (0, -1, True, 6, 1.5):
            with self.assertRaises(ValueError):
                self.health.record_observation(
                    self.farm, self.batch, self.today,
                    "Observation", "Worker", value
                )

    def test_06_cross_farm(self):
        with self.assertRaises(ValueError):
            self.health.record_visit(
                self.other, self.animal, self.today,
                "Vet", "Observation"
            )
        with self.assertRaises(ValueError):
            self.health.visits(self.other, self.animal)

    def test_07_invalid_date(self):
        for value in ("2026-02-30", "20260101", None):
            with self.assertRaises(ValueError):
                self.health.record_visit(
                    self.farm, self.animal, value,
                    "Vet", "Observation"
                )

    def test_08_blank_text(self):
        with self.assertRaises(ValueError):
            self.health.record_visit(
                self.farm, self.animal, self.today,
                " ", "Observation"
            )

    def test_09_isolation_lifecycle(self):
        self.assertFalse(
            self.health.isolation_status(
                self.farm, self.animal
            )["isolated"]
        )
        for action in ("isolate", "release"):
            self.health.record_isolation(
                self.farm, self.animal, self.today,
                action, "Recorded decision"
            )
            self.assertEqual(
                self.health.isolation_status(
                    self.farm, self.animal
                )["isolated"], action == "isolate"
            )
        self.assertEqual(
            len(self.health.isolation_history(
                self.farm, self.animal
            )), 2
        )

    def test_10_invalid_transition(self):
        with self.assertRaises(ValueError):
            self.health.record_isolation(
                self.farm, self.animal, self.today,
                "release", "Invalid"
            )
        self.health.record_isolation(
            self.farm, self.animal, self.today,
            "isolate", "Recorded decision"
        )
        with self.assertRaises(ValueError):
            self.health.record_isolation(
                self.farm, self.animal, self.today,
                "isolate", "Duplicate"
            )

    def test_11_isolation_chronology(self):
        self.health.record_isolation(
            self.farm, self.animal, "2026-02-02",
            "isolate", "Recorded decision"
        )
        with self.assertRaises(ValueError):
            self.health.record_isolation(
                self.farm, self.animal, "2026-02-01",
                "release", "Backdated"
            )

    def test_12_exit_status(self):
        self.health.record_isolation(
            self.farm, self.animal, self.today,
            "isolate", "Recorded decision"
        )
        self.death()
        self.assertFalse(
            self.health.isolation_status(
                self.farm, self.animal
            )["isolated"]
        )
        with self.assertRaises(ValueError):
            self.visit()

    def test_13_mortality_no_double_count(self):
        event = self.death()
        before = self.stock.population(self.farm)
        self.document(event)
        self.assertEqual(
            self.stock.population(self.farm), before
        )
        self.assertEqual(
            len(self.stock.history(self.farm, self.animal)), 2
        )

    def test_14_duplicate_mortality(self):
        event = self.death()
        self.document(event)
        with self.assertRaises(sqlite3.IntegrityError):
            self.document(event)
        self.assertEqual(
            len(self.health.mortality_history(
                self.farm, self.animal
            )), 1
        )

    def test_15_confirmation_required(self):
        event = self.death()
        with self.assertRaises(ValueError):
            self.document(event, "confirmed")
        self.document(event, "confirmed", "Synthetic vet")

    def test_16_non_death_rejected(self):
        event = self.stock.history(
            self.farm, self.animal
        )[0]["id"]
        with self.assertRaises(ValueError):
            self.document(event)

    def test_17_wrong_animal_death(self):
        event = self.death(self.batch)
        with self.assertRaises(ValueError):
            self.document(event)

    def test_18_immutable_history(self):
        identifier = self.visit()
        for sql in (
            "UPDATE veterinary_visits SET cost_ugx=0 WHERE id=?",
            "DELETE FROM veterinary_visits WHERE id=?",
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                with self.db:
                    self.db.execute(sql, (identifier,))

    def test_19_database_farm_constraint(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db:
                self.db.execute(
                    """INSERT INTO veterinary_visits(
                        id, farm_id, livestock_id, visit_date,
                        professional, observations, cost_ugx
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    ("synthetic", self.other, self.animal,
                     self.today, "Vet", "Observation", 0),
                )

    def test_20_atomic_failure(self):
        self.db.execute(
            """CREATE TRIGGER synthetic_failure
               BEFORE INSERT ON veterinary_visits
               BEGIN SELECT RAISE(ABORT, 'synthetic'); END"""
        )
        self.db.commit()

        with self.assertRaises(sqlite3.IntegrityError):
            self.visit()

        self.assertFalse(self.db.in_transaction)
        self.assertEqual(
            self.health.visits(self.farm, self.animal), []
        )

    def test_21_known_birth_date(self):
        breeding = BreedingRegistry(self.db)
        pregnancy = breeding.register_pregnancy(
            self.farm, self.animal, "2026-01-01"
        )
        birth = breeding.record_birth(
            self.farm, pregnancy, "2026-05-01",
            3, batch_code="OFFSPRING"
        )
        with self.assertRaises(ValueError):
            self.health.record_visit(
                self.farm, birth["offspring_batch_id"],
                "2026-04-30", "Vet", "Observation"
            )

    def test_22_v006_migration(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic-v006.sqlite"

            with closing(sqlite3.connect(path)) as old:
                old.row_factory = sqlite3.Row
                old.execute("PRAGMA foreign_keys=ON")
                with old:
                    old.execute("BEGIN IMMEDIATE")
                    for statement in (
                        STATEMENTS + MIGRATION_V002
                        + MIGRATION_V003 + MIGRATION_V004
                        + MIGRATION_V005 + MIGRATION_V006
                    ):
                        old.execute(statement)
                    old.execute("PRAGMA user_version=6")

                registry = LivestockRegistry(old)
                farm = registry.register_farm("Legacy synthetic")
                animal = registry.register(farm, "OLD", "goat")

            with closing(open_database(path)) as migrated:
                self.assertEqual(
                    migrated.execute(
                        "PRAGMA user_version"
                    ).fetchone()[0], 12
                )
                self.assertEqual(
                    LivestockRegistry(migrated).population(
                        farm
                    )["goat"], 1
                )
                HealthRegistry(migrated).record_visit(
                    farm, animal, self.today,
                    "Vet", "Migrated animal"
                )
                self.assertEqual(
                    migrated.execute(
                        "PRAGMA foreign_key_check"
                    ).fetchall(), []
                )

            with closing(open_database(path)) as reopened:
                self.assertEqual(
                    len(HealthRegistry(reopened).visits(
                        farm, animal
                    )), 1
                )

    def test_23_integrity(self):
        self.visit()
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
