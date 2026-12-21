import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from agri_core.database import open_database, STATEMENTS
from agri_core.breeding_schema import MIGRATION_V002
from agri_core.growth_schema import MIGRATION_V003
from agri_core.registry import LivestockRegistry
from agri_core.feed import FeedRegistry

class FeedTests(unittest.TestCase):
    def setUp(self):
        self.db=open_database()
        self.addCleanup(self.db.close)
        r=LivestockRegistry(self.db)
        self.f=r.register_farm("Synthetic Farm")
        self.other=r.register_farm("Other Farm")
        self.feed=FeedRegistry(self.db)
        self.item=self.feed.register_item(self.f,"BRAN","Maize bran",100)
        self.supplier=self.feed.register_supplier(self.f,"Synthetic Supplier")
    def receipt(self,q=1000,c=1000):
        return self.feed.receive(self.f,self.item,"2026-12-01",q,c,supplier_id=self.supplier)
    def issue(self,q,purpose="feeding"):
        return self.feed.issue(self.f,self.item,"2026-12-02",q,purpose)
    def stock(self):
        return self.feed.stock(self.f,self.item)
    def test_01_registration(self):
        self.assertEqual(self.feed.list_items(self.f)[0]["id"],self.item)
        self.assertEqual(self.feed.list_suppliers(self.f)[0]["id"],self.supplier)
    def test_02_duplicates(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.feed.register_item(self.f,"BRAN","Duplicate")
        with self.assertRaises(sqlite3.IntegrityError):
            self.feed.register_supplier(self.f,"Synthetic Supplier")
    def test_03_purchase(self):
        self.receipt(2500,1234)
        self.assertEqual(self.stock(),{"quantity_grams":2500,"value_ugx":1234,"low_stock":False})
    def test_04_opening_harvest(self):
        for source in ("opening","harvest"):
            self.feed.receive(self.f,self.item,"2026-12-01",100,0,source)
        self.assertEqual(self.stock()["quantity_grams"],200)
    def test_05_fifo(self):
        a=self.receipt(100,100)
        b=self.receipt(100,300)
        self.assertEqual(self.issue(150)["cost_ugx"],250)
        self.assertEqual(self.stock()["value_ugx"],150)
        self.assertEqual([r["remaining_grams"] for r in self.feed.receipts(self.f,self.item)],[0,50])
    def test_06_cost_remainder(self):
        self.receipt(3,10)
        self.assertEqual([self.issue(1)["cost_ugx"] for _ in range(3)],[3,3,4])
        self.assertEqual(self.stock()["value_ugx"],0)
    def test_07_insufficient(self):
        self.receipt(100,100)
        before=self.stock()
        with self.assertRaises(ValueError): self.issue(101)
        self.assertEqual(self.stock(),before)
        self.assertEqual(self.feed.history(self.f,self.item),[])
    def test_08_low_stock(self):
        self.assertTrue(self.stock()["low_stock"])
        self.receipt(101,1)
        self.assertFalse(self.stock()["low_stock"])
        self.issue(1)
        self.assertTrue(self.stock()["low_stock"])
    def test_09_waste(self):
        self.receipt()
        self.issue(40,"waste")
        self.assertEqual(self.feed.history(self.f,self.item)[0]["purpose"],"waste")
    def test_10_validation(self):
        for q in (True,1.2,0,-1,2**63):
            with self.assertRaises(ValueError): self.receipt(q,1)
        for cost in (True,-1,1.5):
            with self.assertRaises(ValueError): self.receipt(1,cost)
        with self.assertRaises(ValueError): self.feed.receive(self.f,self.item,"bad",1,1,supplier_id=self.supplier)
        with self.assertRaises(ValueError): self.feed.receive(self.f,self.item,"2026-12-01",1,1)
        with self.assertRaises(ValueError): self.issue(1,"invalid")
    def test_11_cross_farm_item(self):
        self.assertEqual(self.feed.list_items(self.other),[])
        with self.assertRaises(ValueError): self.feed.stock(self.other,self.item)
        with self.assertRaises(ValueError): self.feed.issue(self.other,self.item,"2026-12-02",1)
        with self.assertRaises(ValueError): self.feed.receive(self.other,self.item,"2026-12-01",1,1,source="opening")
    def test_12_cross_farm_supplier(self):
        foreign=self.feed.register_supplier(self.other,"Other")
        with self.assertRaises(ValueError): self.feed.receive(self.f,self.item,"2026-12-01",1,1,supplier_id=foreign)
    def test_13_atomic_rollback(self):
        self.receipt()
        self.db.execute("""CREATE TRIGGER synthetic_failure BEFORE INSERT ON feed_allocations
            BEGIN SELECT RAISE(ABORT,'synthetic failure'); END""")
        self.db.commit()
        before=self.stock()
        with self.assertRaises(sqlite3.IntegrityError): self.issue(100)
        self.assertEqual(self.stock(),before)
        self.assertEqual(self.feed.history(self.f,self.item),[])
    def test_14_date_eligibility(self):
        self.feed.receive(self.f,self.item,"2026-12-03",100,100,supplier_id=self.supplier)
        with self.assertRaises(ValueError): self.issue(1)
        self.feed.issue(self.f,self.item,"2026-12-03",1)
        with self.assertRaises(ValueError): self.issue(1)
    def test_15_migration_and_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"synthetic.sqlite"
            with closing(sqlite3.connect(path)) as old:
                old.execute("PRAGMA foreign_keys=ON")
                with old:
                    for s in STATEMENTS+MIGRATION_V002+MIGRATION_V003: old.execute(s)
                    old.execute("PRAGMA user_version=3")
                f=LivestockRegistry(old).register_farm("Legacy")
                LivestockRegistry(old).register(f,"P1","pig")
            with closing(open_database(path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],12)
                self.assertEqual(LivestockRegistry(db).population(f)["pig"],1)
                feed=FeedRegistry(db)
                item=feed.register_item(f,"F","Grass")
                feed.receive(f,item,"2026-12-01",100,0,"harvest")
            with closing(open_database(path)) as db:
                self.assertEqual(FeedRegistry(db).stock(f,item)["quantity_grams"],100)
    def test_16_integrity(self):
        self.receipt()
        self.issue(12)
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(),[])
