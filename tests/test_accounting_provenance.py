"""Synthetic V013 financial provenance acceptance."""

import sqlite3
import tempfile
import unittest

from pathlib import Path
from uuid import uuid4

from agri_core.database import open_database
from agri_core.accounting import Ledger
from agri_core.accounting_periods import AccountingPeriods
from agri_core.accounting_provenance import AccountingProvenance
from agri_core.registry import LivestockRegistry

import test_accounting_http as http_fixture


DAY = "2026-01-15"
ROWS = [("1000", 100), ("4000", -100)]
Error = sqlite3.IntegrityError


def sale(db, farm):
    registry = LivestockRegistry(db)
    stock = registry.register(
        farm_id=farm,
        code=str(uuid4()),
        species="pig",
        registration_type="individual",
        quantity=1,
        sex="male",
    )
    registry.record_exit(farm, stock, 1, "sale")
    return db.execute(
        """
        SELECT id FROM livestock_events
        WHERE livestock_id=? AND event_type='sale'
        """,
        (stock,),
    ).fetchone()[0]


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.db = open_database()
        self.addCleanup(self.db.close)
        registry = LivestockRegistry(self.db)
        self.farm = registry.register_farm("Synthetic farm")
        self.other = registry.register_farm("Other farm")
        self.ledger = Ledger(
            self.db,self.farm,"owner-test","owner"
        )
        self.service = AccountingProvenance(
            self.db,self.farm,"owner-test","owner"
        )
        self.source = sale(self.db,self.farm)

    def post(self, source=None, reference=None):
        return self.ledger.post(
            DAY,
            reference or str(uuid4()),
            "Synthetic financial entry",
            ROWS,
            provenance=(
                "livestock_sale",
                source or self.source,
            ),
        )

    def count(self, table):
        return self.db.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]

    def test_01_schema(self):
        self.assertEqual(
            self.db.execute(
                "PRAGMA user_version"
            ).fetchone()[0], 14
        )

    def test_02_valid_source(self):
        key = self.post()
        result = self.service.get(key)
        self.assertEqual(result["source_id"],self.source)
        self.assertEqual(result["recorded_by"],"owner-test")
        self.assertEqual(self.service.list()["total"],1)

    def test_03_duplicate_source(self):
        self.post()
        with self.assertRaises(Error):
            self.post()
        self.assertEqual(self.count("journal_entries"),1)
        self.assertEqual(self.count("journal_provenance"),1)

    def test_04_unknown_source(self):
        with self.assertRaises(Error):
            self.post(str(uuid4()))
        self.assertEqual(self.count("journal_entries"),0)
        self.assertEqual(self.count("journal_lines"),0)
        self.assertEqual(self.count("journal_provenance"),0)

    def test_05_foreign_source(self):
        foreign = sale(self.db,self.other)
        with self.assertRaises(Error):
            self.post(foreign)
        self.assertEqual(self.count("journal_entries"),0)

    def test_06_manual_compatibility(self):
        key = self.ledger.post(DAY,"manual","Manual",ROWS)
        self.assertIsNone(self.service.get(key))
        self.assertEqual(self.service.list()["total"],0)

    def test_07_reversal_traceability(self):
        key = self.post()
        reversal = self.ledger.reverse(
            key,"2026-02-01","reverse","Correction"
        )
        result = self.service.get(reversal)
        self.assertEqual(result["journal_id"],key)
        self.assertTrue(result["inherited_from_reversal"])
        self.assertEqual(
            self.service.list()["items"][0]["reversal_journal_id"],
            reversal,
        )
        self.assertEqual(self.count("journal_provenance"),1)
        self.assertEqual(
            self.ledger.trial("2026-02-01")["debit_ugx"],0
        )

    def test_08_immutable(self):
        self.post()
        for sql in (
            "DELETE FROM journal_provenance",
            "UPDATE journal_provenance SET recorded_by='changed'",
            "INSERT OR REPLACE INTO journal_provenance "
            "SELECT * FROM journal_provenance",
        ):
            with self.assertRaises(Error):
                with self.db:
                    self.db.execute(sql)

    def test_09_closed_period_atomicity(self):
        periods = AccountingPeriods(
            self.db,self.farm,"owner-test","owner"
        )
        period = periods.create("2026-01-01","2026-01-31")
        periods.close(period,"Reviewed")
        with self.assertRaises(Error):
            self.post()
        self.assertEqual(self.count("journal_provenance"),0)
        self.assertEqual(self.count("journal_entries"),0)
        self.assertEqual(self.count("journal_lines"),0)

    def test_10_duplicate_journal_reference(self):
        self.ledger.post(DAY,"duplicate","Manual",ROWS)
        with self.assertRaises(Error):
            self.post(reference="duplicate")
        self.assertEqual(self.count("journal_provenance"),0)
        self.assertEqual(self.count("journal_entries"),1)

    def test_11_owner_only(self):
        with self.assertRaises(PermissionError):
            AccountingProvenance(
                self.db,self.farm,"worker-test","worker"
            )

    def test_12_no_retroactive_link(self):
        key = self.ledger.post(DAY,"manual","Manual",ROWS)
        with self.assertRaises(Error):
            with self.db:
                self.db.execute(
                    """
                    INSERT INTO journal_provenance(
                        farm,journal_id,source_type,
                        source_id,recorded_by
                    ) VALUES (?,?,?,?,?)
                    """,
                    (
                        self.farm,key,"livestock_sale",
                        self.source,"owner-test",
                    ),
                )

    def test_13_no_orphan_link(self):
        with self.assertRaises(Error):
            with self.db:
                self.db.execute(
                    """
                    INSERT INTO journal_provenance(
                        farm,journal_id,source_type,
                        source_id,recorded_by
                    ) VALUES (?,?,?,?,?)
                    """,
                    (
                        self.farm,str(uuid4()),"livestock_sale",
                        self.source,"owner-test",
                    ),
                )
        self.assertEqual(self.count("journal_provenance"),0)

    def test_14_invalid_source_type(self):
        with self.assertRaises(ValueError):
            self.ledger.post(
                DAY,"invalid","Invalid",ROWS,
                provenance=("unknown",self.source),
            )

    def test_15_farm_scoped_reads(self):
        key = self.post()
        other = AccountingProvenance(
            self.db,self.other,"other-owner","owner"
        )
        self.assertEqual(other.list()["total"],0)
        with self.assertRaises(ValueError):
            other.get(key)

    def test_16_database_integrity(self):
        self.post()
        self.assertEqual(
            self.db.execute(
                "PRAGMA foreign_key_check"
            ).fetchall(),[]
        )
        self.assertEqual(
            self.db.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0],"ok"
        )

    def test_17_v012_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "migration.sqlite"
            db = open_database(path)
            try:
                farm = LivestockRegistry(db).register_farm("Legacy")
                ledger = Ledger(db,farm,"legacy-owner","owner")
                key = ledger.post(DAY,"legacy","Legacy",ROWS)
                before = ledger.trial(DAY)

                with db:
                    db.execute(
                        "DROP TRIGGER provenance_validate_journal"
                    )
                    db.execute("DROP TABLE journal_provenance")
                    db.execute("DROP TABLE IF EXISTS financial_years")
                    db.execute("PRAGMA user_version=12")
            finally:
                db.close()

            db = open_database(path)
            try:
                self.assertEqual(
                    db.execute(
                        "PRAGMA user_version"
                    ).fetchone()[0],14
                )
                self.assertEqual(
                    Ledger(db,farm,"legacy-owner","owner").trial(DAY),
                    before,
                )
                service = AccountingProvenance(
                    db,farm,"legacy-owner","owner"
                )
                self.assertIsNone(service.get(key))
                self.assertEqual(service.list()["total"],0)
            finally:
                db.close()


class ProvenanceHTTP(unittest.TestCase):
    setUp = http_fixture.AccountingHTTP.setUp
    start = http_fixture.AccountingHTTP.start
    request = http_fixture.AccountingHTTP.request
    payload = http_fixture.AccountingHTTP.payload

    def test_18_authenticated_post_and_read(self):
        db = open_database(self.path)
        try:
            source = sale(db,self.farm)
        finally:
            db.close()

        data = {
            "day": DAY,
            "source": "http-provenance",
            "memo": "Synthetic sale",
            "lines": [
                {"code": "1000","amount_ugx": 100},
                {"code": "4000","amount_ugx": -100},
            ],
            "provenance": {
                "source_type": "livestock_sale",
                "source_id": source,
            },
        }

        status,result = self.request("/journals",data)
        self.assertEqual(status,201,result)

        status,result = self.request(
            "/journals/" + result["id"] + "/provenance"
        )
        self.assertEqual(status,200,result)
        self.assertEqual(
            result["provenance"]["source_id"],source
        )

        data["source"] = "http-duplicate"
        self.assertEqual(
            self.request("/journals",data)[0],409
        )

    def test_19_authorization(self):
        self.assertEqual(
            self.request("/provenance",token=None)[0],401
        )
        for token in (
            self.worker,self.viewer,
            self.foreign,self.maintainer,
        ):
            self.assertEqual(
                self.request("/provenance",token=token)[0],403
            )

    def test_20_unknown_journal(self):
        self.assertEqual(
            self.request(
                "/journals/" + str(uuid4()) + "/provenance"
            )[0],404
        )


if __name__ == "__main__":
    unittest.main()
