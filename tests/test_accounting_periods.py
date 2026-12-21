"""Synthetic V012 domain and live HTTP acceptance."""

import sqlite3
import tempfile
import unittest

from pathlib import Path
from uuid import uuid4

import test_accounting_http as http_fixture

from agri_core.accounting import Ledger
from agri_core.accounting_periods import AccountingPeriods
from agri_core.database import open_database
from agri_core.registry import LivestockRegistry


class PeriodDomain(unittest.TestCase):
    def setUp(self):
        self.db = open_database()
        self.addCleanup(self.db.close)

        registry = LivestockRegistry(self.db)
        self.farm = registry.register_farm("Period farm")
        self.other = registry.register_farm("Other farm")

        self.service = AccountingPeriods(
            self.db, self.farm, "owner-one", "owner"
        )
        self.ledger = Ledger(
            self.db, self.farm, "owner-one", "owner"
        )

    def period(self):
        return self.service.create(
            "2026-01-01", "2026-01-31"
        )

    def post(self, when, source):
        return self.ledger.post(
            when, source, "Synthetic",
            [("1000", 50000), ("4000", -50000)],
        )

    def test_01_schema(self):
        self.assertEqual(
            self.db.execute(
                "PRAGMA user_version"
            ).fetchone()[0], 14
        )

    def test_02_create(self):
        key = self.period()
        result = self.service.get(key)
        self.assertEqual(result["status"], "open")
        self.assertEqual(result["created_by"], "owner-one")
        self.assertEqual(self.service.list()["total"], 1)

    def test_03_overlap(self):
        self.period()
        for start, end in (
            ("2026-01-01", "2026-01-31"),
            ("2025-12-01", "2026-01-01"),
            ("2026-01-31", "2026-02-28"),
            ("2026-01-10", "2026-01-15"),
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                self.service.create(start, end)

        self.service.create("2026-02-01", "2026-02-28")
        self.assertEqual(self.service.list()["total"], 2)

    def test_04_invalid_dates(self):
        for start, end in (
            ("2026-02-30", "2026-03-01"),
            ("2026-02-01", "2026-01-01"),
            ("2026-1-1", "2026-01-31"),
        ):
            with self.assertRaises(ValueError):
                self.service.create(start, end)

    def test_05_owner_only(self):
        for role in ("worker", "viewer", "maintainer"):
            with self.assertRaises(PermissionError):
                AccountingPeriods(
                    self.db, self.farm, "other", role
                )

    def test_06_close(self):
        key = self.period()
        result = self.service.close(key, "Reviewed")
        self.assertEqual(result["status"], "closed")
        self.assertEqual(result["closed_by"], "owner-one")
        self.assertEqual(result["closing_reason"], "Reviewed")
        self.assertTrue(result["closed_at"])

        with self.assertRaises(sqlite3.IntegrityError):
            self.service.close(key, "Duplicate")

    def test_07_closed_posting_atomic(self):
        self.service.close(self.period(), "Reviewed")

        for i, when in enumerate(
            ("2026-01-01", "2026-01-15", "2026-01-31")
        ):
            with self.assertRaises(sqlite3.IntegrityError):
                self.post(when, f"blocked-{i}")

        for table in (
            "journal_entries",
            "journal_lines",
            "financial_accounts",
        ):
            self.assertEqual(
                self.db.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0], 0
            )

    def test_08_history_and_reversal(self):
        key = self.period()
        original = self.post("2026-01-15", "original")
        before = self.ledger.trial("2026-01-31")

        self.service.close(key, "Reviewed")

        self.assertEqual(
            before, self.ledger.trial("2026-01-31")
        )

        with self.assertRaises(sqlite3.IntegrityError):
            self.ledger.reverse(
                original, "2026-01-31",
                "blocked", "Correction"
            )

        self.service.create("2026-02-01", "2026-02-28")

        self.ledger.reverse(
            original, "2026-02-01",
            "accepted", "Correction"
        )

        self.assertEqual(
            self.ledger.trial("2026-02-28")["debit_ugx"],
            0,
        )
        self.assertEqual(
            before, self.ledger.trial("2026-01-31")
        )

    def test_09_unconfigured_dates(self):
        self.service.close(self.period(), "Reviewed")
        self.post("2026-02-01", "outside")

    def test_10_farm_isolation(self):
        key = self.period()
        self.service.close(key, "Reviewed")

        other = AccountingPeriods(
            self.db, self.other, "owner-two", "owner"
        )
        self.assertIsNone(other.get(key))
        self.assertEqual(other.list()["total"], 0)

        with self.assertRaises(ValueError):
            other.close(key, "Unauthorized")

        other.create("2026-01-01", "2026-01-31")

        Ledger(
            self.db, self.other, "owner-two", "owner"
        ).post(
            "2026-01-15", "other", "Synthetic",
            [("1000", 100), ("4000", -100)],
        )

    def test_11_direct_sql_posting(self):
        self.post("2025-12-31", "initial")
        self.service.close(self.period(), "Reviewed")
        key = str(uuid4())

        with self.assertRaises(sqlite3.IntegrityError):
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                self.db.executemany(
                    "INSERT INTO journal_lines VALUES (?,?,?,?)",
                    [
                        (self.farm, key, "1000", 100),
                        (self.farm, key, "4000", -100),
                    ],
                )
                self.db.execute(
                    "INSERT INTO journal_entries VALUES (?,?,?,?,?,?,?)",
                    (
                        self.farm, key, "2026-01-15",
                        "direct", "Direct SQL", "actor", None,
                    ),
                )

        self.assertEqual(
            self.db.execute(
                "SELECT COUNT(*) FROM journal_entries"
            ).fetchone()[0], 1
        )

    def test_12_immutability(self):
        key = self.period()
        self.service.close(key, "Reviewed")

        statements = (
            (
                "UPDATE accounting_periods SET ends_on=? WHERE id=?",
                ("2026-02-28", key),
            ),
            (
                "DELETE FROM accounting_periods WHERE id=?",
                (key,),
            ),
            (
                "UPDATE accounting_period_closures SET reason=? WHERE period=?",
                ("Changed", key),
            ),
            (
                "DELETE FROM accounting_period_closures WHERE period=?",
                (key,),
            ),
            (
                """INSERT OR REPLACE INTO accounting_periods
                (farm,id,starts_on,ends_on,created_by)
                VALUES (?,?,?,?,?)""",
                (
                    self.farm, key, "2026-03-01",
                    "2026-03-31", "attacker",
                ),
            ),
            (
                """INSERT OR REPLACE INTO accounting_period_closures
                (farm,period,closed_by,reason)
                VALUES (?,?,?,?)""",
                (self.farm, key, "attacker", "Changed"),
            ),
        )

        for sql, params in statements:
            with self.assertRaises(sqlite3.IntegrityError):
                with self.db:
                    self.db.execute(sql, params)

        self.assertEqual(
            self.service.get(key)["closing_reason"],
            "Reviewed",
        )

    def test_13_v011_migration(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "migration.sqlite"
            db = open_database(path)

            try:
                farm = LivestockRegistry(db).register_farm(
                    "Migration farm"
                )
                ledger = Ledger(db, farm, "owner", "owner")
                ledger.post(
                    "2026-01-15", "legacy", "Legacy",
                    [("1000", 75000), ("4000", -75000)],
                )

                before = ledger.trial("2026-12-31")
                tables = (
                    "financial_accounts",
                    "journal_entries",
                    "journal_lines",
                )

                def snapshot(connection):
                    return {
                        table: [
                            tuple(row)
                            for row in connection.execute(
                                f"SELECT * FROM {table} ORDER BY 1,2"
                            )
                        ]
                        for table in tables
                    }

                original = snapshot(db)

                with db:
                    # Remove V013 objects before simulating V011.
                    db.execute(
                        "DROP TRIGGER provenance_validate_journal"
                    )
                    db.execute("DROP TABLE journal_provenance")
                    db.execute(
                        "DROP TRIGGER accounting_period_closed_posting"
                    )
                    db.execute(
                        "DROP TABLE accounting_period_closures"
                    )
                    db.execute(
                        "DROP TABLE accounting_periods"
                    )
                    db.execute("DROP TABLE IF EXISTS financial_years")
                    db.execute("PRAGMA user_version=11")
            finally:
                db.close()

            db = open_database(path)
            try:
                self.assertEqual(
                    db.execute(
                        "PRAGMA user_version"
                    ).fetchone()[0], 14
                )
                self.assertEqual(original, snapshot(db))
                self.assertEqual(
                    before,
                    Ledger(
                        db, farm, "owner", "owner"
                    ).trial("2026-12-31"),
                )
                self.assertEqual(
                    db.execute(
                        "SELECT COUNT(*) FROM accounting_periods"
                    ).fetchone()[0], 0
                )
                self.assertEqual(
                    db.execute(
                        "PRAGMA foreign_key_check"
                    ).fetchall(), []
                )
            finally:
                db.close()


class PeriodHTTP(unittest.TestCase):
    # Reuse the accepted live HTTP fixture methods without
    # inheriting or rediscovering its original 14 tests.
    setUp = http_fixture.AccountingHTTP.setUp
    start = http_fixture.AccountingHTTP.start
    request = http_fixture.AccountingHTTP.request
    payload = http_fixture.AccountingHTTP.payload

    def create(self):
        status, result = self.request(
            "/periods",
            {
                "starts_on": "2026-01-01",
                "ends_on": "2026-01-31",
            },
        )
        self.assertEqual(status, 201, result)
        return result["id"]

    def test_14_lifecycle(self):
        key = self.create()
        status, result = self.request("/periods")
        self.assertEqual(status, 200, result)
        self.assertEqual(result["total"], 1)

        path = "/periods/" + key
        status, result = self.request(path)
        self.assertEqual(status, 200, result)
        self.assertEqual(result["status"], "open")

        status, result = self.request(
            path + "/close", {"reason": "Reviewed"}
        )
        self.assertEqual(status, 200, result)
        self.assertEqual(result["status"], "closed")
        self.assertEqual(
            result["closed_by"], "verified-owner"
        )

        self.assertEqual(
            self.request(
                path + "/close", {"reason": "Again"}
            )[0], 409
        )

    def test_15_authorization(self):
        key = self.create()
        path = "/periods/" + key

        self.assertEqual(
            self.request(path, token=None)[0], 401
        )

        for token in (
            self.worker, self.viewer,
            self.maintainer, self.foreign,
        ):
            self.assertEqual(
                self.request(path, token=token)[0], 403
            )
            self.assertEqual(
                self.request(
                    path + "/close",
                    {"reason": "Denied"},
                    token=token,
                )[0], 403
            )
            self.assertEqual(
                self.request(
                    "/periods",
                    {
                        "starts_on": "2026-02-01",
                        "ends_on": "2026-02-28",
                    },
                    token=token,
                )[0], 403
            )

    def test_16_validation(self):
        self.create()
        self.assertEqual(
            self.request(
                "/periods",
                {
                    "starts_on": "2026-01-01",
                    "ends_on": "2026-01-31",
                },
            )[0], 409
        )
        self.assertEqual(
            self.request(
                "/periods",
                {
                    "starts_on": "2026-02-30",
                    "ends_on": "2026-03-31",
                },
            )[0], 422
        )

    def test_17_closed_posting(self):
        key = self.create()

        self.assertEqual(
            self.request(
                "/periods/" + key + "/close",
                {"reason": "Reviewed"},
            )[0], 200
        )

        journal = {
            "day": "2026-01-15",
            "source": "blocked-http",
            "memo": "Synthetic",
            "lines": [
                {"code": "1000", "amount_ugx": 100},
                {"code": "4000", "amount_ugx": -100},
            ],
        }

        self.assertEqual(
            self.request("/journals", journal)[0], 409
        )

        journal["day"] = "2026-02-01"

        self.assertEqual(
            self.request("/journals", journal)[0], 201
        )

    def test_18_unknown_and_foreign_period(self):
        key = self.create()
        foreign_prefix = (
            f"/api/v1/farms/{self.other}/accounting"
        )

        self.assertEqual(
            self.request(
                "/periods/" + key,
                token=self.foreign,
                prefix=foreign_prefix,
            )[0], 404
        )

        path = "/periods/" + str(uuid4())
        self.assertEqual(self.request(path)[0], 404)

        self.assertEqual(
            self.request(
                path + "/close",
                {"reason": "Unknown"},
            )[0], 404
        )


if __name__ == "__main__":
    unittest.main()
