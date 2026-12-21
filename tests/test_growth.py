"""V003 growth and lifecycle acceptance."""

import sqlite3
import tempfile
import unittest

from contextlib import closing
from pathlib import Path
from uuid import uuid4

from agri_core.database import open_database, STATEMENTS
from agri_core.breeding_schema import MIGRATION_V002
from agri_core.breeding import BreedingRegistry
from agri_core.registry import LivestockRegistry
from agri_core.growth import GrowthRegistry


class GrowthTests(unittest.TestCase):

    def setUp(self):

        self.db = open_database()
        self.addCleanup(self.db.close)

        self.stock = LivestockRegistry(self.db)
        self.growth = GrowthRegistry(self.db)
        self.breeding = BreedingRegistry(self.db)

        self.farm = self.stock.register_farm("Synthetic Farm")
        self.other = self.stock.register_farm("Other Farm")

    def batch(self, count=8):

        dam = self.stock.register(
            self.farm, str(uuid4()), "pig", sex="female"
        )

        pregnancy = self.breeding.register_pregnancy(
            self.farm, dam, "2026-01-01"
        )

        return self.breeding.record_birth(
            self.farm, pregnancy, "2026-04-25",
            count, 0, str(uuid4())
        )["offspring_batch_id"]

    def test_01_weaning(self):

        batch = self.batch()

        self.growth.record_weaning(
            self.farm, batch, "2026-06-01"
        )

        self.assertTrue(
            self.growth.weaning_status(self.farm, batch)["weaned"]
        )

    def test_02_duplicate_weaning(self):

        batch = self.batch()

        self.growth.record_weaning(
            self.farm, batch, "2026-06-01"
        )

        with self.assertRaises(ValueError):

            self.growth.record_weaning(
                self.farm, batch, "2026-06-02"
            )

    def test_03_cross_farm_weight(self):

        batch = self.batch()

        with self.assertRaises(ValueError):

            self.growth.record_weight(
                self.other, batch, "2026-06-01", 15000
            )

    def test_04_weight_history(self):

        batch = self.batch()

        self.growth.record_weight(
            self.farm, batch, "2026-06-01", 15000, 3
        )

        self.growth.record_weight(
            self.farm, batch, "2026-07-01", 22000, 3
        )

        rows = self.growth.weight_history(self.farm, batch)

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[-1]["average_weight_grams"], 22000)

    def test_05_invalid_weight(self):

        batch = self.batch()

        for weight, sample in ((0, 1), (-1, 1), (1000, 9), (True, 1)):

            with self.assertRaises(ValueError):

                self.growth.record_weight(
                    self.farm, batch, "2026-06-01", weight, sample
                )

    def test_06_population_conservation(self):

        batch = self.batch()
        before = self.stock.population(self.farm)

        individual = self.growth.transfer_one(
            self.farm, batch, "IND-1", "2026-06-01", "female"
        )

        self.assertEqual(self.stock.population(self.farm), before)

        row = self.db.execute(
            "SELECT * FROM livestock WHERE id = ?", (individual,)
        ).fetchone()

        self.assertEqual(row["registration_type"], "individual")
        self.assertEqual(row["remaining_quantity"], 1)

    def test_07_transfer_rollback(self):

        batch = self.batch()

        self.stock.register(self.farm, "DUPLICATE", "pig")

        before = self.stock.population(self.farm)

        with self.assertRaises(sqlite3.IntegrityError):

            self.growth.transfer_one(
                self.farm, batch, "DUPLICATE", "2026-06-01"
            )

        self.assertEqual(self.stock.population(self.farm), before)
        self.assertEqual(self.growth.transfer_history(self.farm, batch), [])

    def test_08_depleted_batch(self):

        batch = self.batch(1)

        self.growth.transfer_one(
            self.farm, batch, "FIRST", "2026-06-01"
        )

        with self.assertRaises(ValueError):

            self.growth.transfer_one(
                self.farm, batch, "SECOND", "2026-06-01"
            )

    def test_09_cross_farm_transfer(self):

        batch = self.batch()

        with self.assertRaises(ValueError):

            self.growth.transfer_one(
                self.other, batch, "FOREIGN", "2026-06-01"
            )

    def test_10_age(self):

        batch = self.batch()

        self.assertEqual(
            self.growth.age_days(self.farm, batch, "2026-05-25"),
            30,
        )

        unknown = self.stock.register(self.farm, "UNKNOWN", "goat")

        self.assertIsNone(
            self.growth.age_days(self.farm, unknown, "2026-06-01")
        )

    def test_11_inherited_weaning(self):

        batch = self.batch()

        self.growth.record_weaning(
            self.farm, batch, "2026-06-01"
        )

        individual = self.growth.transfer_one(
            self.farm, batch, "WEANED", "2026-06-02"
        )

        self.assertTrue(
            self.growth.weaning_status(self.farm, individual)["inherited"]
        )

        self.assertEqual(
            self.growth.age_days(self.farm, individual, "2026-06-02"),
            self.growth.age_days(self.farm, batch, "2026-06-02"),
        )

    def test_12_market_readiness(self):

        batch = self.batch()

        self.assertFalse(
            self.growth.market_status(self.farm, batch)["ready"]
        )

        self.growth.record_market_readiness(
            self.farm, batch, "2026-10-01", True
        )

        self.assertTrue(
            self.growth.market_status(self.farm, batch)["ready"]
        )

        self.growth.record_market_readiness(
            self.farm, batch, "2026-10-02", False
        )

        self.assertFalse(
            self.growth.market_status(self.farm, batch)["ready"]
        )

    def test_13_prebirth_date(self):

        batch = self.batch()

        with self.assertRaises(ValueError):

            self.growth.record_weight(
                self.farm, batch, "2026-04-24", 1000
            )

    def test_14_v002_migration(self):

        reports = Path("reports")
        reports.mkdir(exist_ok=True)

        with tempfile.TemporaryDirectory(dir=reports) as temp:

            path = Path(temp) / "v002.sqlite"

            with closing(sqlite3.connect(path)) as old:

                old.row_factory = sqlite3.Row

                old.execute("PRAGMA foreign_keys = ON")

                with old:

                    for statement in STATEMENTS + MIGRATION_V002:
                        old.execute(statement)

                    old.execute("PRAGMA user_version = 2")

                stock = LivestockRegistry(old)

                farm = stock.register_farm("Legacy Farm")

                dam = stock.register(
                    farm, "LEGACY-DAM", "pig", sex="female"
                )

                breeding = BreedingRegistry(old)

                pregnancy = breeding.register_pregnancy(
                    farm, dam, "2026-01-01"
                )

                breeding.record_birth(
                    farm, pregnancy, "2026-04-25", 6, 0, "LEGACY-BATCH"
                )

            with closing(open_database(path)) as migrated:

                self.assertEqual(
                    migrated.execute("PRAGMA user_version").fetchone()[0],
                    14,
                )

                self.assertEqual(
                    LivestockRegistry(migrated).population(farm)["pig"], 7
                )

                self.assertEqual(
                    len(BreedingRegistry(migrated).list_births(farm)), 1
                )

                self.assertEqual(
                    migrated.execute("PRAGMA integrity_check").fetchone()[0],
                    "ok",
                )

                self.assertEqual(
                    migrated.execute("PRAGMA foreign_key_check").fetchall(), []
                )

    def test_15_transfer_audit(self):

        batch = self.batch()

        individual = self.growth.transfer_one(
            self.farm, batch, "AUDITED", "2026-06-01"
        )

        history = self.growth.transfer_history(self.farm, batch)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["individual_id"], individual)
        self.assertEqual(history[0]["quantity"], 1)

        self.assertFalse(
            any(
                row["event_type"] in ("sale", "death")
                for row in self.stock.history(self.farm, batch)
            )
        )