import sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
from agri_core.database import open_database,STATEMENTS
from agri_core.breeding_schema import MIGRATION_V002
from agri_core.growth_schema import MIGRATION_V003
from agri_core.feed_schema import MIGRATION_V004
from agri_core.recipe_schema import MIGRATION_V005
from agri_core.registry import LivestockRegistry
from agri_core.adjustment import AdjustmentRegistry
class AdjustmentTests(unittest.TestCase):
    def setUp(self):
        self.db=open_database();self.addCleanup(self.db.close)
        r=LivestockRegistry(self.db)
        self.f=r.register_farm("Synthetic")
        self.other=r.register_farm("Other")
        self.a=AdjustmentRegistry(self.db)
        self.i=self.a.register_item(self.f,"I","Ingredient")
        self.a.receive(self.f,self.i,"2026-01-01",100,100,"opening")
    def correct(self,n,value=None,code="C",expected=100,date="2026-01-02",reason="Counted"):
        return self.a.correct_count(self.f,self.i,code,date,expected,n,reason,value)
    def test_01_gain(self):
        r=self.correct(120,40)
        self.assertEqual(r["delta_grams"],20)
        self.assertEqual(self.a.stock(self.f,self.i)["value_ugx"],140)
        self.assertEqual(self.a.receipts(self.f,self.i)[-1]["source"],"adjustment")
    def test_02_loss_fifo(self):
        r=self.correct(70)
        self.assertEqual(r["cost_ugx"],30)
        self.assertEqual(self.a.history(self.f,self.i)[-1]["purpose"],"adjustment")
        self.assertEqual(self.a.stock(self.f,self.i)["value_ugx"],70)
    def test_03_reconcile_multiple_lots(self):
        self.a.receive(self.f,self.i,"2026-01-01",100,300,"opening")
        r=self.correct(50,expected=200)
        self.assertEqual(r["cost_ugx"],250)
        self.assertEqual(self.a.stock(self.f,self.i)["value_ugx"],150)
    def test_04_stale_duplicate(self):
        self.correct(90)
        with self.assertRaises(ValueError): self.correct(80)
        with self.assertRaises(ValueError): self.correct(80,expected=90)
        self.assertEqual(len(self.a.corrections(self.f,self.i)),1)
    def test_05_validation(self):
        for args in [(101,None),(99,10),(100,None),(True,None)]:
            with self.assertRaises(ValueError): self.correct(*args)
        with self.assertRaises(ValueError): self.correct(99,reason=" ")
        with self.assertRaises(ValueError): self.correct(99,date="2025-01-01")
    def test_06_farm_isolation(self):
        with self.assertRaises(ValueError):
            self.a.correct_count(self.other,self.i,"X","2026-01-02",100,99,"Count")
    def test_07_immutable(self):
        r=self.correct(90)
        for q in ("UPDATE feed_stock_corrections SET reason='changed' WHERE id=?","DELETE FROM feed_stock_corrections WHERE id=?"):
            with self.assertRaises(sqlite3.IntegrityError):
                with self.db:self.db.execute(q,(r["id"],))
    def test_08_atomic_failure(self):
        self.db.execute("""CREATE TRIGGER synthetic_failure BEFORE INSERT ON feed_stock_corrections
        BEGIN SELECT RAISE(ABORT,'synthetic'); END""");self.db.commit()
        with self.assertRaises(sqlite3.IntegrityError): self.correct(90)
        self.assertEqual(self.a.stock(self.f,self.i)["quantity_grams"],100)
        self.assertEqual(self.a.history(self.f,self.i),[])
        with self.assertRaises(sqlite3.IntegrityError): self.correct(110,20)
        self.assertEqual(len(self.a.receipts(self.f,self.i)),1)
    def test_09_migration_mixed_records(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"v005.sqlite"
            with closing(sqlite3.connect(p)) as db:
                db.row_factory=sqlite3.Row;db.execute("PRAGMA foreign_keys=ON")
                with db:
                    for s in STATEMENTS+MIGRATION_V002+MIGRATION_V003+MIGRATION_V004+MIGRATION_V005:db.execute(s)
                    db.execute("PRAGMA user_version=5")
                f=LivestockRegistry(db).register_farm("Old")
                a=AdjustmentRegistry(db);i=a.register_item(f,"I","I");o=a.register_item(f,"O","O")
                a.receive(f,i,"2026-01-01",100,100,"opening")
                r=a.register_recipe(f,"R",o,{i:50});a.mix(f,r,"M","2026-01-02",40)
            with closing(open_database(p)) as db:
                a=AdjustmentRegistry(db)
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],14)
                self.assertEqual(a.stock(f,o)["value_ugx"],50)
                self.assertEqual(a.batches(f)[0]["code"],"M")
                self.assertEqual(db.execute("SELECT COUNT(*) FROM feed_mix_inputs").fetchone()[0],1)
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(),[])
    def test_10_integrity(self):
        self.correct(0)
        self.assertEqual(self.a.stock(self.f,self.i)["value_ugx"],0)
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(),[])
