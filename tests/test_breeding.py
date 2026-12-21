"""Breeding domain and migration acceptance tests."""

import sqlite3
import tempfile
import unittest

from contextlib import closing
from pathlib import Path
from uuid import uuid4

from agri_core.database import open_database, STATEMENTS
from agri_core.registry import LivestockRegistry
from agri_core.breeding import BreedingRegistry


class BreedingTests(unittest.TestCase):

    def setUp(self):

        self.db = open_database()
        self.addCleanup(self.db.close)

        self.stock = LivestockRegistry(self.db)
        self.breeding = BreedingRegistry(self.db)

        self.farm = self.stock.register_farm("Synthetic Farm")
        self.other = self.stock.register_farm("Other Farm")

    def animal(self, farm=None, species="pig", sex="female"):

        return self.stock.register(
            farm_id=farm or self.farm,
            code=str(uuid4()),
            species=species,
            sex=sex,
        )

    def pregnancy(self, dam=None, sire=None):

        return self.breeding.register_pregnancy(
            farm_id=self.farm,
            dam_id=dam or self.animal(),
            sire_id=sire,
            breeding_date="2026-01-01",
            expected_date="2026-04-25",
        )

    def test_01_three_species(self):

        for species in ("pig", "cattle", "goat"):

            dam = self.animal(species=species)

            sire = self.animal(
                species=species,
                sex="male",
            )

            self.pregnancy(dam, sire)

        self.assertEqual(
            len(self.breeding.list_pregnancies(self.farm)),
            3,
        )

    def test_02_duplicate_pregnancy(self):

        dam = self.animal()

        self.pregnancy(dam)

        with self.assertRaises(ValueError):
            self.pregnancy(dam)

    def test_03_invalid_dam(self):

        with self.assertRaises(ValueError):
            self.pregnancy(self.animal(sex="male"))

    def test_04_cross_farm_animal(self):

        with self.assertRaises(ValueError):
            self.pregnancy(self.animal(farm=self.other))

    def test_05_incompatible_sire(self):

        dam = self.animal()

        sire = self.animal(
            species="goat",
            sex="male",
        )

        with self.assertRaises(ValueError):
            self.pregnancy(dam, sire)

    def test_06_invalid_dates(self):

        dam = self.animal()

        for breeding, expected in (
            ("2026-02-30", None),
            ("2026-03-01", "2026-02-01"),
            ("20260101", None),
        ):

            with self.assertRaises(ValueError):

                self.breeding.register_pregnancy(
                    self.farm,
                    dam,
                    breeding,
                    expected,
                )

    def test_07_live_birth_population(self):

        pregnancy = self.pregnancy()

        result = self.breeding.record_birth(
            self.farm,
            pregnancy,
            "2026-04-25",
            8,
            2,
            "B001",
        )

        self.assertEqual(
            self.stock.population(self.farm)["pig"],
            9,
        )

        self.assertEqual(result["live_quantity"], 8)

        self.assertEqual(
            len(
                self.stock.history(
                    self.farm,
                    result["offspring_batch_id"],
                )
            ),
            1,
        )

    def test_08_stillbirth_only(self):

        pregnancy = self.pregnancy()

        result = self.breeding.record_birth(
            self.farm,
            pregnancy,
            "2026-04-25",
            0,
            2,
        )

        self.assertIsNone(result["offspring_batch_id"])

        self.assertEqual(
            self.stock.population(self.farm)["pig"],
            1,
        )

    def test_09_duplicate_birth(self):

        pregnancy = self.pregnancy()

        self.breeding.record_birth(
            self.farm,
            pregnancy,
            "2026-04-25",
            5,
            0,
            "FIRST",
        )

        with self.assertRaises(ValueError):

            self.breeding.record_birth(
                self.farm,
                pregnancy,
                "2026-04-25",
                5,
                0,
                "SECOND",
            )

        self.assertEqual(
            self.stock.population(self.farm)["pig"],
            6,
        )

    def test_10_atomic_rollback(self):

        pregnancy = self.pregnancy()

        self.db.execute(
            """
            CREATE TRIGGER test_birth_failure
            BEFORE INSERT ON births
            BEGIN
                SELECT RAISE(ABORT, 'Synthetic failure');
            END
            """
        )

        with self.assertRaises(sqlite3.IntegrityError):

            self.breeding.record_birth(
                self.farm,
                pregnancy,
                "2026-04-25",
                8,
                0,
                "ROLLBACK",
            )

        self.assertEqual(
            self.stock.population(self.farm)["pig"],
            1,
        )

        self.assertEqual(
            self.breeding.list_births(self.farm),
            [],
        )

        self.assertEqual(
            self.breeding.list_pregnancies(
                self.farm
            )[0]["status"],
            "active",
        )

    def test_11_manual_closure_and_isolation(self):

        pregnancy = self.pregnancy()

        with self.assertRaises(ValueError):

            self.breeding.end_pregnancy(
                self.other,
                pregnancy,
                "2026-03-01",
            )

        self.assertEqual(
            self.breeding.list_pregnancies(self.other),
            [],
        )

        self.breeding.end_pregnancy(
            self.farm,
            pregnancy,
            "2026-03-01",
        )

        self.assertEqual(
            self.breeding.list_pregnancies(
                self.farm
            )[0]["status"],
            "ended",
        )

    def test_12_dam_exit_closes_pregnancy(self):

        for event in ("sale", "death"):

            dam = self.animal()

            pregnancy = self.pregnancy(dam)

            self.stock.record_exit(
                self.farm,
                dam,
                1,
                event,
            )

            row = self.db.execute(
                "SELECT * FROM pregnancies WHERE id = ?",
                (pregnancy,),
            ).fetchone()

            self.assertEqual(row["status"], "ended")

            self.assertEqual(
                row["closure_reason"],
                "dam_exit",
            )

    def test_13_v001_migration_preserves_stock(self):

        reports = Path("reports")
        reports.mkdir(exist_ok=True)

        with tempfile.TemporaryDirectory(dir=reports) as temp:

            path = Path(temp) / "legacy.sqlite"

            with closing(sqlite3.connect(path)) as legacy:

                legacy.execute("PRAGMA foreign_keys = ON")

                with legacy:

                    for statement in STATEMENTS:
                        legacy.execute(statement)

                    legacy.execute("PRAGMA user_version = 1")

                registry = LivestockRegistry(legacy)

                farm = registry.register_farm("Legacy Farm")

                registry.register(
                    farm,
                    "LEGACY-PIGS",
                    "pig",
                    registration_type="batch",
                    quantity=7,
                )

            with closing(open_database(path)) as migrated:

                self.assertEqual(
                    migrated.execute(
                        "PRAGMA user_version"
                    ).fetchone()[0],
                    12,
                )

                self.assertEqual(
                    LivestockRegistry(migrated)
                        .population(farm)["pig"],
                    7,
                )

                self.assertEqual(
                    BreedingRegistry(migrated)
                        .list_pregnancies(farm),
                    [],
                )

                self.assertEqual(
                    migrated.execute(
                        "PRAGMA integrity_check"
                    ).fetchone()[0],
                    "ok",
                )

                self.assertEqual(
                    migrated.execute(
                        "PRAGMA foreign_key_check"
                    ).fetchall(),
                    [],
                )


if __name__ == "__main__":
    unittest.main()