import sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
from agri_core.database import open_database,STATEMENTS
from agri_core.breeding_schema import MIGRATION_V002
from agri_core.growth_schema import MIGRATION_V003
from agri_core.feed_schema import MIGRATION_V004
from agri_core.registry import LivestockRegistry
from agri_core.recipe import RecipeRegistry

class RecipeTests(unittest.TestCase):
    def setUp(self):
        self.db=open_database(); self.addCleanup(self.db.close)
        r=LivestockRegistry(self.db)
        self.f=r.register_farm("Synthetic")
        self.other=r.register_farm("Other")
        self.m=RecipeRegistry(self.db)
        self.a=self.m.register_item(self.f,"A","A")
        self.b=self.m.register_item(self.f,"B","B")
        self.out=self.m.register_item(self.f,"OUT","Mixed")
        self.recipe=self.m.register_recipe(self.f,"R",self.out,{self.a:100,self.b:200})
        self.m.receive(self.f,self.a,"2026-01-01",200,200,"opening")
        self.m.receive(self.f,self.b,"2026-01-01",400,800,"opening")
    def mix(self,code="M",out=280,multiplier=1):
        return self.m.mix(self.f,self.recipe,code,"2026-01-02",out,multiplier)
    def test_01_cost_conservation(self):
        result=self.mix()
        self.assertEqual(result["cost_ugx"],500)
        self.assertEqual(self.m.stock(self.f,self.out)["value_ugx"],500)
        self.assertEqual(sum(self.m.stock(self.f,i)["value_ugx"] for i in (self.a,self.b,self.out)),1000)
    def test_02_quantity_and_loss(self):
        self.assertEqual(self.mix()["loss_grams"],20)
        self.assertEqual(self.m.stock(self.f,self.a)["quantity_grams"],100)
        self.assertEqual(self.m.stock(self.f,self.b)["quantity_grams"],200)
        self.assertEqual(self.m.stock(self.f,self.out)["quantity_grams"],280)
    def test_03_provenance(self):
        result=self.mix()
        self.assertEqual(self.m.receipts(self.f,self.out)[0]["source"],"mix")
        self.assertEqual(self.m.history(self.f,self.a)[0]["purpose"],"mix")
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM feed_mix_inputs WHERE batch_id=?",(result["id"],)).fetchone()[0],2)
    def test_04_output_issue(self):
        self.mix()
        x=self.m.issue(self.f,self.out,"2026-01-03",280)
        self.assertEqual(x["cost_ugx"],500)
        self.assertEqual(self.m.stock(self.f,self.out)["value_ugx"],0)
    def test_05_multiplier(self):
        self.assertEqual(self.mix(out=600,multiplier=2)["cost_ugx"],1000)
    def test_06_duplicate(self):
        self.mix()
        before=self.m.stock(self.f,self.a)
        with self.assertRaises(ValueError): self.mix()
        self.assertEqual(self.m.stock(self.f,self.a),before)
    def test_07_insufficient(self):
        before=self.m.stock(self.f,self.a)
        with self.assertRaises(ValueError): self.mix(out=900,multiplier=3)
        self.assertEqual(self.m.stock(self.f,self.a),before)
        self.assertEqual(self.m.batches(self.f),[])
    def test_08_invalid_yield_and_recipe(self):
        for bad in (0,301,True):
            with self.assertRaises(ValueError): self.mix(out=bad)
        with self.assertRaises(ValueError): self.m.register_recipe(self.f,"Loop",self.out,{self.out:1})
        with self.assertRaises(ValueError): self.m.register_recipe(self.f,"Empty",self.out,{})
    def test_09_farm_isolation(self):
        self.assertEqual(self.m.batches(self.other),[])
        with self.assertRaises(ValueError): self.m.mix(self.other,self.recipe,"X","2026-01-02",1)
        x=self.m.register_item(self.other,"X","X")
        with self.assertRaises(ValueError): self.m.register_recipe(self.f,"Foreign",self.out,{x:1})
    def test_10_rollback_trigger(self):
        self.db.execute("""CREATE TRIGGER synthetic_mix_failure BEFORE INSERT ON feed_mix_batches
            BEGIN SELECT RAISE(ABORT,'synthetic'); END""")
        self.db.commit()
        with self.assertRaises(sqlite3.IntegrityError): self.mix()
        self.assertEqual(self.m.stock(self.f,self.a)["quantity_grams"],200)
        self.assertEqual(self.m.stock(self.f,self.b)["quantity_grams"],400)
        self.assertEqual(self.m.stock(self.f,self.out)["quantity_grams"],0)
        self.assertEqual(self.m.history(self.f,self.a),[])
    def test_11_migrate_v004(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"test.sqlite"
            with closing(sqlite3.connect(path)) as db:
                db.row_factory=sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                with db:
                    for s in STATEMENTS+MIGRATION_V002+MIGRATION_V003+MIGRATION_V004: db.execute(s)
                    db.execute("PRAGMA user_version=4")
                f=LivestockRegistry(db).register_farm("Legacy")
                m=RecipeRegistry(db)
                a=m.register_item(f,"A","A")
                m.receive(f,a,"2026-01-01",100,100,"opening")
                m.issue(f,a,"2026-01-02",30)
            with closing(open_database(path)) as db:
                m=RecipeRegistry(db)
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],12)
                self.assertEqual(m.stock(f,a)["value_ugx"],70)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM feed_allocations").fetchone()[0],1)
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(),[])
    def test_12_integrity(self):
        self.mix()
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(),[])
