"""Synthetic double-entry accounting acceptance."""

import sqlite3
import tempfile
import unittest

from pathlib import Path

from agri_core import database as d
from agri_core.registry import LivestockRegistry
from agri_core.accounting import Ledger, CHART


D = "2026-01-01"
E = "2026-01-02"

ROWS = [
    ("1000", 100),
    ("3000", -100),
]

Error = sqlite3.IntegrityError


class Accounting(unittest.TestCase):

    def setUp(self):

        self.db = d.open_database()

        self.addCleanup(self.db.close)

        self.f = LivestockRegistry(
            self.db
        ).register_farm("Test")

        self.l = Ledger(
            self.db,
            self.f,
            "fixture",
            "owner",
        )

    def post(self):

        return self.l.post(
            D,
            "capital:1",
            "Test",
            ROWS,
        )

    def test_01_trial_balance(self):

        self.post()

        self.assertEqual(len(CHART), 30)

        self.assertEqual(
            self.l.trial(D)["credit_ugx"],
            100,
        )

        self.assertEqual(
            self.l.trial(D)["balances"]["1000"],
            100,
        )

    def test_02_split_journal(self):

        self.l.post(
            D,
            "split",
            "Test",
            [
                ("1000", 40),
                ("1010", 60),
                ("3000", -100),
            ],
        )

        self.assertEqual(
            self.l.trial(D)["debit_ugx"],
            100,
        )

    def test_03_invalid_amounts(self):

        for value in (True, 0, 1.0, 2**63):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    self.l.post(
                        D,
                        "bad",
                        "Test",
                        [
                            ("1000", value),
                            ("3000", -value),
                        ],
                    )

        for rows in (
            [],
            ROWS[:1],
            ROWS * 2,
            [("1000", 1), ("3000", -2)],
            [("bad", 1), ("3000", -1)],
        ):

            with self.subTest(rows=rows):

                with self.assertRaises(ValueError):

                    self.l.post(
                        D,
                        "bad",
                        "Test",
                        rows,
                    )

        self.assertEqual(
            self.l.trial(D)["debit_ugx"],
            0,
        )

    def test_04_duplicate_source_rollback(self):

        self.post()

        with self.assertRaises(Error):
            self.post()

        self.assertEqual(
            self.db.execute(
                "SELECT COUNT(*) FROM journal_lines"
            ).fetchone()[0],
            2,
        )

        self.assertFalse(self.db.in_transaction)

    def test_05_reversal_and_history(self):

        key = self.post()

        self.l.reverse(
            key,
            E,
            "rev:1",
            "Correction",
        )

        self.assertEqual(
            self.l.trial(D)["debit_ugx"],
            100,
        )

        self.assertEqual(
            self.l.trial(E)["debit_ugx"],
            0,
        )

        with self.assertRaises(Error):

            self.l.reverse(
                key,
                E,
                "rev:2",
                "Again",
            )

    def test_06_role_restrictions(self):

        for role in (
            "worker",
            "viewer",
            "maintainer",
            None,
        ):

            with self.subTest(role=role):

                with self.assertRaises(PermissionError):

                    Ledger(
                        self.db,
                        self.f,
                        "fixture",
                        role,
                    )

    def test_07_farm_isolation(self):

        key = self.post()

        farm = LivestockRegistry(
            self.db
        ).register_farm("Other")

        other = Ledger(
            self.db,
            farm,
            "other",
            "owner",
        )

        with self.assertRaises(ValueError):

            other.reverse(
                key,
                E,
                "rev",
                "Other",
            )

        self.assertEqual(
            other.trial(D)["debit_ugx"],
            0,
        )

        other.post(
            D,
            "capital:1",
            "Test",
            ROWS,
        )

    def test_08_immutable_records(self):

        key = self.post()

        statements = (
            "DELETE FROM journal_lines",
            "DELETE FROM journal_entries",
            "UPDATE journal_lines SET amount=2",
            "UPDATE journal_entries SET memo='x'",
            (
                "INSERT OR REPLACE INTO journal_entries "
                "SELECT * FROM journal_entries"
            ),
        )

        for sql in statements:

            with self.subTest(sql=sql):

                with self.assertRaises(Error), self.db:

                    self.db.execute(sql)

        with self.assertRaises(Error), self.db:

            self.db.execute(
                "INSERT INTO journal_lines VALUES(?,?,?,?)",
                (self.f, key, "1010", 2),
            )

    def test_09_database_balance_enforcement(self):

        self.post()

        with self.assertRaises(Error), self.db:

            self.db.execute(
                "INSERT INTO journal_lines VALUES(?,?,?,?)",
                (self.f, "bad", "1000", 2),
            )

            self.db.execute(
                """
                INSERT INTO journal_entries
                VALUES(?,?,?,?,?,?,NULL)
                """,
                (
                    self.f,
                    "bad",
                    D,
                    "bad",
                    "x",
                    "x",
                ),
            )

        self.assertFalse(self.db.in_transaction)

    def test_10_v010_migration_and_persistence(self):

        with tempfile.TemporaryDirectory() as tmp:

            path = Path(tmp) / "legacy.sqlite"

            db = sqlite3.connect(path)

            try:

                for statement in d.STATEMENTS:
                    db.execute(statement)

                for version in range(2, 11):

                    migration = getattr(
                        d,
                        "MIGRATION_V%03d" % version,
                    )

                    for statement in migration:
                        db.execute(statement)

                db.execute("PRAGMA user_version=10")

                db.commit()

                farm = LivestockRegistry(
                    db
                ).register_farm("Legacy")

            finally:

                db.close()

            db = d.open_database(path)

            try:

                self.assertEqual(
                    db.execute(
                        "PRAGMA user_version"
                    ).fetchone()[0],
                    12,
                )

                Ledger(
                    db,
                    farm,
                    "fixture",
                    "owner",
                ).post(
                    D,
                    "seed",
                    "Test",
                    ROWS,
                )

            finally:

                db.close()

            db = d.open_database(path)

            try:

                self.assertEqual(
                    Ledger(
                        db,
                        farm,
                        "fixture",
                        "owner",
                    ).trial(D)["credit_ugx"],
                    100,
                )

                self.assertFalse(
                    db.execute(
                        "PRAGMA foreign_key_check"
                    ).fetchall()
                )

                self.assertEqual(
                    db.execute(
                        "PRAGMA integrity_check"
                    ).fetchone()[0],
                    "ok",
                )

            finally:

                db.close()
