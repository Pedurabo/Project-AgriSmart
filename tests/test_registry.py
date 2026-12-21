import sqlite3
import tempfile
import unittest

from pathlib import Path
from uuid import UUID

from agri_core.database import open_database
from agri_core.registry import LivestockRegistry


class RegistryTests(unittest.TestCase):

    def setUp(self):
        self.db = open_database()
        self.registry = LivestockRegistry(self.db)
        self.farm = self.registry.register_farm("Synthetic Farm")
        self.pen = self.registry.register_housing(
            self.farm, "Demo Pen"
        )

    def tearDown(self):
        self.db.close()

    def pig(self, code="P001"):

        return self.registry.register(
            self.farm,
            code,
            "pig",
            sex="female",
            housing_id=self.pen,
        )

    def batch(self, quantity=8):

        return self.registry.register(
            self.farm,
            "B001",
            "pig",
            registration_type="batch",
            quantity=quantity,
            sex="mixed",
        )

    def test_schema_version(self):

        self.assertEqual(
            self.db.execute(
                "PRAGMA user_version"
            ).fetchone()[0],
            13
        )

    def test_uuid_identifiers(self):

        identifier = self.pig()
        self.assertEqual(str(UUID(identifier)), identifier)

    def test_three_species(self):

        self.pig()

        self.registry.register(
            self.farm, "C001", "cattle"
        )

        self.registry.register(
            self.farm, "G001", "goat"
        )

        self.assertEqual(
            self.registry.population(self.farm),
            {
                "pig": 1,
                "cattle": 1,
                "goat": 1,
                "total": 3,
            },
        )

    def test_batch_registration(self):

        self.batch()

        self.assertEqual(
            self.registry.population(self.farm)["pig"], 8
        )

    def test_combined_population(self):

        self.pig()
        self.batch()

        self.assertEqual(
            self.registry.population(self.farm)["pig"], 9
        )

    def test_duplicate_code(self):

        self.pig()

        with self.assertRaises(sqlite3.IntegrityError):
            self.pig()

    def test_invalid_species(self):

        with self.assertRaises(sqlite3.IntegrityError):
            self.registry.register(
                self.farm, "INVALID", "invalid"
            )

    def test_invalid_quantities(self):

        for value in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                self.batch(value)

    def test_individual_quantity_constraint(self):

        with self.assertRaises(sqlite3.IntegrityError):
            self.registry.register(
                self.farm,
                "P100",
                "pig",
                quantity=2,
            )

    def test_sale(self):

        identifier = self.pig()

        self.registry.record_exit(
            self.farm, identifier, 1, "sale"
        )

        self.assertEqual(
            self.registry.population(self.farm)["pig"], 0
        )

    def test_batch_mortality(self):

        identifier = self.batch()

        self.registry.record_exit(
            self.farm, identifier, 3, "death"
        )

        self.assertEqual(
            self.registry.population(self.farm)["pig"], 5
        )

    def test_insufficient_stock(self):

        identifier = self.batch()

        with self.assertRaises(ValueError):
            self.registry.record_exit(
                self.farm, identifier, 9, "sale"
            )

        self.assertEqual(
            self.registry.population(self.farm)["pig"], 8
        )

    def test_duplicate_exit(self):

        identifier = self.pig()

        self.registry.record_exit(
            self.farm, identifier, 1, "sale"
        )

        with self.assertRaises(ValueError):
            self.registry.record_exit(
                self.farm, identifier, 1, "death"
            )

    def test_cross_farm_housing_rejected(self):

        other = self.registry.register_farm("Other Demo Farm")

        with self.assertRaises(sqlite3.IntegrityError):
            self.registry.register(
                other,
                "P002",
                "pig",
                housing_id=self.pen,
            )

    def test_cross_farm_exit_rejected(self):

        identifier = self.pig()

        other = self.registry.register_farm("Other Demo Farm")

        with self.assertRaises(ValueError):
            self.registry.record_exit(
                other, identifier, 1, "sale"
            )

        self.assertEqual(
            self.registry.history(other, identifier), []
        )

    def test_event_history(self):

        identifier = self.batch()

        self.registry.record_exit(
            self.farm, identifier, 2, "sale"
        )

        self.registry.record_exit(
            self.farm, identifier, 1, "death"
        )

        events = self.registry.history(
            self.farm, identifier
        )

        self.assertEqual(
            [event["event_type"] for event in events],
            ["registration", "sale", "death"]
        )

    def test_database_integrity(self):

        self.pig()
        self.batch()

        self.assertEqual(
            self.db.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0],
            "ok",
        )

        self.assertEqual(
            self.db.execute(
                "PRAGMA foreign_key_check"
            ).fetchall(),
            [],
        )

    def test_transaction_rollback(self):

        identifier = self.batch()

        self.db.execute(
            """
            CREATE TRIGGER test_fail_event
            BEFORE INSERT ON livestock_events
            WHEN NEW.event_type = 'sale'
            BEGIN
                SELECT RAISE(ABORT, 'Synthetic failure');
            END
            """
        )

        self.db.commit()

        with self.assertRaises(sqlite3.IntegrityError):
            self.registry.record_exit(
                self.farm, identifier, 1, "sale"
            )

        self.assertEqual(
            self.registry.population(self.farm)["pig"], 8
        )

    def test_persistence_and_reopen(self):

        report_directory = Path("reports")
        report_directory.mkdir(exist_ok=True)

        with tempfile.TemporaryDirectory(
            dir=report_directory
        ) as directory:

            path = Path(directory) / "synthetic.sqlite"

            db = open_database(path)

            try:
                registry = LivestockRegistry(db)

                farm = registry.register_farm("Demo Farm")

                registry.register(
                    farm,
                    "C001",
                    "cattle",
                )

            finally:
                db.close()

            reopened = open_database(path)

            try:
                registry = LivestockRegistry(reopened)

                self.assertEqual(
                    registry.population(farm)["cattle"],
                    1,
                )
            finally:
                reopened.close()


if __name__ == "__main__":
    unittest.main()
