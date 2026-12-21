"""Financial year schema and integrity acceptance."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from agri_core.accounting import Ledger
from agri_core.financial_years import FinancialYears

from agri_core.database import open_database



def register_test_farm(db, farm):
    """Insert a synthetic farm into an isolated test database."""
    columns = db.execute("PRAGMA table_info(farms)").fetchall()
    names = []
    values = []

    for column in columns:
        name = column["name"]
        kind = (column["type"] or "").upper()

        if column["pk"]:
            value = farm
        elif column["dflt_value"] is not None:
            continue
        elif not column["notnull"]:
            continue
        elif "INT" in kind:
            value = 1
        elif any(t in kind for t in ("REAL", "FLOAT", "DOUBLE")):
            value = 1.0
        elif "date" in name.lower():
            value = "2026-01-01"
        elif "time" in name.lower():
            value = "2026-01-01T00:00:00Z"
        else:
            value = f"{farm}-{name}"

        names.append('"' + name.replace('"', '""') + '"')
        values.append(value)

    sql = (
        "INSERT INTO farms ("
        + ", ".join(names)
        + ") VALUES ("
        + ", ".join("?" for _ in values)
        + ")"
    )

    with db:
        db.execute(sql, values)


class FinancialYearSchema(unittest.TestCase):
    def setUp(self):
        self.db = open_database(":memory:")
        self.addCleanup(self.db.close)
        register_test_farm(self.db, "synthetic-farm")
        register_test_farm(self.db, "another-synthetic-farm")

    def insert(
        self,
        identifier="year-1",
        start="2026-01-01",
        end="2026-12-31",
        farm="synthetic-farm",
    ):
        with self.db:
            self.db.execute(
                """
                INSERT INTO financial_years (
                    farm, id, starts_on, ends_on, actor
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (farm, identifier, start, end, "synthetic-owner"),
            )

    def test_01_schema_version(self):
        self.assertEqual(
            self.db.execute("PRAGMA user_version").fetchone()[0],
            14,
        )

    def test_02_no_automatic_years(self):
        self.assertEqual(
            self.db.execute(
                "SELECT COUNT(*) FROM financial_years"
            ).fetchone()[0],
            0,
        )

    def test_03_create_year(self):
        self.insert()
        row = self.db.execute(
            "SELECT * FROM financial_years"
        ).fetchone()
        self.assertEqual(row["starts_on"], "2026-01-01")
        self.assertEqual(row["ends_on"], "2026-12-31")

    def test_04_overlap_rejected(self):
        self.insert()
        with self.assertRaises(sqlite3.IntegrityError):
            self.insert(
                "year-2",
                "2026-06-01",
                "2027-05-31",
            )

    def test_05_shared_boundary_rejected(self):
        self.insert()
        with self.assertRaises(sqlite3.IntegrityError):
            self.insert(
                "year-2",
                "2026-12-31",
                "2027-12-30",
            )

    def test_06_adjacent_year_allowed(self):
        self.insert()
        self.insert("year-2", "2027-01-01", "2027-12-31")

    def test_07_farm_isolation(self):
        self.insert()
        self.insert(farm="another-synthetic-farm")

    def test_08_invalid_date_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.insert(start="2026-02-30")

    def test_09_reversed_dates_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.insert(
                start="2026-12-31",
                end="2026-01-01",
            )

    def test_10_update_rejected(self):
        self.insert()
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db:
                self.db.execute(
                    """
                    UPDATE financial_years
                    SET ends_on = '2027-12-31'
                    """
                )

    def test_11_delete_rejected(self):
        self.insert()
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db:
                self.db.execute("DELETE FROM financial_years")

    def test_12_replace_rejected(self):
        self.insert()
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db:
                self.db.execute(
                    """
                    INSERT OR REPLACE INTO financial_years (
                        farm, id, starts_on, ends_on, actor
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        "synthetic-farm",
                        "year-1",
                        "2027-01-01",
                        "2027-12-31",
                        "replacement",
                    ),
                )

    def test_13_integrity(self):
        self.insert()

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


class FinancialYearDomain(unittest.TestCase):
    def setUp(self):
        self.db = open_database(":memory:")
        self.addCleanup(self.db.close)

        self.farm = "domain-farm"
        self.other = "other-domain-farm"

        register_test_farm(self.db, self.farm)
        register_test_farm(self.db, self.other)

        self.years = FinancialYears(
            self.db, self.farm, "verified-owner", "owner"
        )

    def create(self):
        return self.years.create(
            "2026-01-01", "2026-12-31"
        )

    def test_01_create_and_retrieve(self):
        identifier = self.create()
        year = self.years.get(identifier)

        self.assertEqual(year["id"], identifier)
        self.assertEqual(year["farm"], self.farm)
        self.assertEqual(year["actor"], "verified-owner")
        self.assertEqual(year["starts_on"], "2026-01-01")
        self.assertEqual(year["ends_on"], "2026-12-31")

    def test_02_owner_authorization(self):
        for role in ("worker", "viewer", "maintainer"):
            with self.subTest(role=role):
                with self.assertRaises(PermissionError):
                    FinancialYears(
                        self.db, self.farm, "actor", role
                    )

    def test_03_unknown_farm(self):
        with self.assertRaises((ValueError, PermissionError)):
            FinancialYears(
                self.db, "missing-farm", "owner", "owner"
            )

    def test_04_direct_sql_unknown_farm(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db:
                self.db.execute(
                    """
                    INSERT INTO financial_years (
                        farm, id, starts_on, ends_on, actor
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        "missing-farm",
                        "orphan-year",
                        "2026-01-01",
                        "2026-12-31",
                        "owner",
                    ),
                )

        self.assertEqual(self.years.list(), [])

    def test_05_cross_farm_lookup(self):
        identifier = self.create()

        other = FinancialYears(
            self.db, self.other, "other-owner", "owner"
        )

        with self.assertRaises(ValueError):
            other.get(identifier)

        self.assertEqual(other.list(), [])
        self.assertIsNone(other.containing("2026-06-01"))

    def test_06_date_validation(self):
        for start, end in (
            ("2026-02-30", "2026-12-31"),
            ("2026-12-31", "2026-01-01"),
            ("2026-1-1", "2026-12-31"),
            (None, "2026-12-31"),
        ):
            with self.subTest(start=start, end=end):
                with self.assertRaises(ValueError):
                    self.years.create(start, end)

        self.assertEqual(self.years.list(), [])

    def test_07_pagination_and_order(self):
        first = self.create()

        second = self.years.create(
            "2027-01-01", "2027-12-31"
        )

        self.assertEqual(
            [row["id"] for row in self.years.list()],
            [second, first],
        )

        self.assertEqual(
            self.years.list(limit=1)[0]["id"],
            second,
        )

        self.assertEqual(
            self.years.list(limit=1, offset=1)[0]["id"],
            first,
        )

        self.assertEqual(
            self.years.list(limit=1, offset=2),
            [],
        )

    def test_08_invalid_pagination(self):
        for limit, offset in (
            (0, 0),
            (201, 0),
            (True, 0),
            (1, -1),
            (1, 2147483648),
            (1, False),
        ):
            with self.subTest(limit=limit, offset=offset):
                with self.assertRaises(ValueError):
                    self.years.list(limit, offset)

    def test_09_inclusive_date_boundaries(self):
        identifier = self.create()

        for when in (
            "2026-01-01",
            "2026-06-15",
            "2026-12-31",
        ):
            self.assertEqual(
                self.years.containing(when)["id"],
                identifier,
            )

        self.assertIsNone(
            self.years.containing("2025-12-31")
        )

        self.assertIsNone(
            self.years.containing("2027-01-01")
        )

    def test_10_overlap_atomicity(self):
        identifier = self.create()
        before = self.years.list()

        with self.assertRaises(sqlite3.IntegrityError):
            self.years.create(
                "2026-05-01", "2027-04-30"
            )

        self.assertEqual(self.years.list(), before)
        self.assertEqual(self.years.get(identifier), before[0])
        self.assertFalse(self.db.in_transaction)

    def test_11_existing_transaction_preserved(self):
        self.db.execute("BEGIN IMMEDIATE")

        try:
            with self.assertRaises(RuntimeError):
                self.create()

            self.assertTrue(self.db.in_transaction)
        finally:
            self.db.rollback()

        self.assertEqual(self.years.list(), [])

    def test_12_foreign_keys_required(self):
        self.db.execute("PRAGMA foreign_keys = OFF")

        try:
            with self.assertRaises(RuntimeError):
                self.create()
        finally:
            self.db.execute("PRAGMA foreign_keys = ON")

        self.assertEqual(self.years.list(), [])

    def test_13_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "financial-years.sqlite"

            db = open_database(path)

            try:
                register_test_farm(db, "persistent-farm")

                service = FinancialYears(
                    db, "persistent-farm", "owner", "owner"
                )

                identifier = service.create(
                    "2026-01-01", "2026-12-31"
                )

                expected = service.get(identifier)
            finally:
                db.close()

            db = open_database(path)

            try:
                service = FinancialYears(
                    db, "persistent-farm", "owner", "owner"
                )

                self.assertEqual(
                    service.get(identifier), expected
                )
            finally:
                db.close()

    def test_14_v013_migration_preservation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "migration.sqlite"
            db = open_database(path)

            try:
                farm = "migration-farm"
                register_test_farm(db, farm)

                ledger = Ledger(
                    db, farm, "migration-owner", "owner"
                )

                ledger.post(
                    "2025-12-31",
                    "legacy-financial-year-migration",
                    "Existing historical journal",
                    [("1000", 75000), ("3000", -75000)],
                )

                preserved_tables = (
                    "farms",
                    "financial_accounts",
                    "journal_entries",
                    "journal_lines",
                    "journal_provenance",
                    "accounting_periods",
                    "accounting_period_closures",
                )

                def snapshot(connection):
                    return {
                        table: sorted(
                            [
                                tuple(row)
                                for row in connection.execute(
                                    "SELECT * FROM " + table
                                )
                            ],
                            key=repr,
                        )
                        for table in preserved_tables
                    }

                before = snapshot(db)

                with db:
                    db.execute("DROP TABLE financial_years")
                    db.execute("PRAGMA user_version = 13")

            finally:
                db.close()

            db = open_database(path)

            try:
                self.assertEqual(
                    db.execute(
                        "PRAGMA user_version"
                    ).fetchone()[0],
                    14,
                )

                self.assertEqual(snapshot(db), before)

                self.assertEqual(
                    db.execute(
                        "SELECT COUNT(*) FROM financial_years"
                    ).fetchone()[0],
                    0,
                )

                self.assertEqual(
                    db.execute(
                        "PRAGMA foreign_key_check"
                    ).fetchall(),
                    [],
                )
            finally:
                db.close()

    def test_15_database_referential_integrity(self):
        self.create()

        foreign_keys = self.db.execute(
            "PRAGMA foreign_key_list(financial_years)"
        ).fetchall()

        self.assertTrue(
            any(
                row["table"] == "farms"
                and row["from"] == "farm"
                for row in foreign_keys
            )
        )

        self.assertEqual(
            self.db.execute(
                "PRAGMA foreign_key_check"
            ).fetchall(),
            [],
        )

        self.assertEqual(
            self.db.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0],
            "ok",
        )

