"""V005: atomic feed transformations with explicit lot and issue provenance."""
from agri_core.feed_schema import MIGRATION_V004

# Rebuild the stock/issue tables so new values have explicit meaning, preserving
# IDs, receipt ordering, allocations and all V004 constraints. Foreign keys stay on.
MIGRATION_V005 = [
    MIGRATION_V004[2].replace("CREATE TABLE feed_lots", "CREATE TABLE feed_lots_v005", 1)
        .replace("'purchase','opening','harvest'", "'purchase','opening','harvest','mix'"),
    MIGRATION_V004[3].replace("CREATE TABLE feed_issues", "CREATE TABLE feed_issues_v005", 1)
        .replace("'feeding','waste'", "'feeding','waste','mix'"),
    MIGRATION_V004[4].replace("CREATE TABLE feed_allocations", "CREATE TABLE feed_allocations_v005", 1)
        .replace("REFERENCES feed_issues(", "REFERENCES feed_issues_v005(")
        .replace("REFERENCES feed_lots(", "REFERENCES feed_lots_v005("),
    "INSERT INTO feed_lots_v005 SELECT * FROM feed_lots",
    "INSERT INTO feed_issues_v005 SELECT * FROM feed_issues",
    "INSERT INTO feed_allocations_v005 SELECT * FROM feed_allocations",
    "DROP TABLE feed_allocations",
    "DROP TABLE feed_issues",
    "DROP TABLE feed_lots",
    "ALTER TABLE feed_lots_v005 RENAME TO feed_lots",
    "ALTER TABLE feed_issues_v005 RENAME TO feed_issues",
    "ALTER TABLE feed_allocations_v005 RENAME TO feed_allocations",
    MIGRATION_V004[5],
    MIGRATION_V004[6],
    """CREATE TABLE feed_recipes (
        id TEXT PRIMARY KEY NOT NULL, farm_id TEXT NOT NULL,
        name TEXT NOT NULL CHECK(length(trim(name))>0), output_item_id TEXT NOT NULL,
        UNIQUE(farm_id,name), UNIQUE(farm_id,id),
        FOREIGN KEY(farm_id,output_item_id) REFERENCES feed_items(farm_id,id))""",
    """CREATE TABLE feed_recipe_lines (
        farm_id TEXT NOT NULL, recipe_id TEXT NOT NULL, item_id TEXT NOT NULL,
        grams INTEGER NOT NULL CHECK(typeof(grams)='integer' AND grams>0),
        PRIMARY KEY(recipe_id,item_id),
        FOREIGN KEY(farm_id,recipe_id) REFERENCES feed_recipes(farm_id,id),
        FOREIGN KEY(farm_id,item_id) REFERENCES feed_items(farm_id,id))""",
    """CREATE TABLE feed_mix_batches (
        id TEXT PRIMARY KEY NOT NULL, farm_id TEXT NOT NULL, recipe_id TEXT NOT NULL,
        code TEXT NOT NULL CHECK(length(trim(code))>0), mix_date TEXT NOT NULL,
        output_item_id TEXT NOT NULL, output_lot_id TEXT NOT NULL UNIQUE,
        multiplier INTEGER NOT NULL CHECK(typeof(multiplier)='integer' AND multiplier>0),
        input_grams INTEGER NOT NULL CHECK(typeof(input_grams)='integer' AND input_grams>0),
        output_grams INTEGER NOT NULL CHECK(typeof(output_grams)='integer' AND output_grams BETWEEN 1 AND input_grams),
        cost_ugx INTEGER NOT NULL CHECK(typeof(cost_ugx)='integer' AND cost_ugx>=0),
        UNIQUE(farm_id,code), UNIQUE(farm_id,id),
        FOREIGN KEY(farm_id,recipe_id) REFERENCES feed_recipes(farm_id,id),
        FOREIGN KEY(farm_id,output_item_id,output_lot_id) REFERENCES feed_lots(farm_id,item_id,id))""",
    """CREATE TABLE feed_mix_inputs (
        farm_id TEXT NOT NULL, batch_id TEXT NOT NULL, item_id TEXT NOT NULL,
        issue_id TEXT NOT NULL UNIQUE, PRIMARY KEY(batch_id,item_id),
        FOREIGN KEY(farm_id,batch_id) REFERENCES feed_mix_batches(farm_id,id),
        FOREIGN KEY(farm_id,item_id,issue_id) REFERENCES feed_issues(farm_id,item_id,id))"""
]
