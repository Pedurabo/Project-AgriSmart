"""V006 explicit stock-count correction provenance."""
from agri_core.recipe_schema import MIGRATION_V005
from agri_core.feed_schema import MIGRATION_V004

def rebuild(statement, tables):
    for name in tables:
        statement=statement.replace("CREATE TABLE "+name+" (","CREATE TABLE "+name+"_v006 (")
        statement=statement.replace("REFERENCES "+name+"(","REFERENCES "+name+"_v006(")
    return statement

tables=("feed_lots","feed_issues","feed_allocations","feed_mix_batches","feed_mix_inputs")
# Normalize V005 temporary table names in its original CREATE statements.
defs=[MIGRATION_V005[i].replace("_v005","") for i in (0,1,2,16,17)]
defs[0]=defs[0].replace("'harvest','mix'","'harvest','mix','adjustment'")
defs[1]=defs[1].replace("'waste','mix'","'waste','mix','adjustment'")
MIGRATION_V006=[
    *[rebuild(s,tables) for s in defs],
    *["INSERT INTO "+n+"_v006 SELECT * FROM "+n for n in tables],
    *["DROP TABLE "+n for n in reversed(tables)],
    *["ALTER TABLE "+n+"_v006 RENAME TO "+n for n in tables],
    MIGRATION_V004[5], MIGRATION_V004[6],
    """CREATE TABLE feed_stock_corrections (
        id TEXT PRIMARY KEY NOT NULL, farm_id TEXT NOT NULL, item_id TEXT NOT NULL,
        code TEXT NOT NULL CHECK(length(trim(code))>0),
        counted_date TEXT NOT NULL, reason TEXT NOT NULL CHECK(length(trim(reason))>0),
        before_grams INTEGER NOT NULL CHECK(typeof(before_grams)='integer' AND before_grams>=0),
        observed_grams INTEGER NOT NULL CHECK(typeof(observed_grams)='integer' AND observed_grams>=0),
        cost_ugx INTEGER NOT NULL CHECK(typeof(cost_ugx)='integer' AND cost_ugx>=0),
        lot_id TEXT UNIQUE, issue_id TEXT UNIQUE,
        UNIQUE(farm_id,code),
        CHECK((observed_grams>before_grams AND lot_id IS NOT NULL AND issue_id IS NULL)
            OR (observed_grams<before_grams AND issue_id IS NOT NULL AND lot_id IS NULL)),
        FOREIGN KEY(farm_id,item_id) REFERENCES feed_items(farm_id,id),
        FOREIGN KEY(farm_id,item_id,lot_id) REFERENCES feed_lots(farm_id,item_id,id),
        FOREIGN KEY(farm_id,item_id,issue_id) REFERENCES feed_issues(farm_id,item_id,id))""",
    """CREATE TRIGGER feed_correction_no_update BEFORE UPDATE ON feed_stock_corrections
       BEGIN SELECT RAISE(ABORT,'Stock correction is immutable'); END""",
    """CREATE TRIGGER feed_correction_no_delete BEFORE DELETE ON feed_stock_corrections
       BEGIN SELECT RAISE(ABORT,'Stock correction is immutable'); END"""
]
