"""V004 feed stock and integer-UGX FIFO allocations."""
MIGRATION_V004 = [
    """CREATE TABLE feed_items (
        id TEXT PRIMARY KEY NOT NULL, farm_id TEXT NOT NULL REFERENCES farms(id),
        code TEXT NOT NULL CHECK(length(trim(code))>0),
        name TEXT NOT NULL CHECK(length(trim(name))>0),
        low_stock_grams INTEGER NOT NULL CHECK(typeof(low_stock_grams)='integer' AND low_stock_grams>=0),
        UNIQUE(farm_id,code), UNIQUE(farm_id,id))""",
    """CREATE TABLE feed_suppliers (
        id TEXT PRIMARY KEY NOT NULL, farm_id TEXT NOT NULL REFERENCES farms(id),
        name TEXT NOT NULL CHECK(length(trim(name))>0),
        UNIQUE(farm_id,name), UNIQUE(farm_id,id))""",
    """CREATE TABLE feed_lots (
        receipt_seq INTEGER PRIMARY KEY AUTOINCREMENT,
        id TEXT NOT NULL UNIQUE, farm_id TEXT NOT NULL, item_id TEXT NOT NULL,
        supplier_id TEXT, received_date TEXT NOT NULL,
        source TEXT NOT NULL CHECK(source IN ('purchase','opening','harvest')),
        original_grams INTEGER NOT NULL CHECK(typeof(original_grams)='integer' AND original_grams>0),
        remaining_grams INTEGER NOT NULL CHECK(typeof(remaining_grams)='integer' AND remaining_grams BETWEEN 0 AND original_grams),
        total_ugx INTEGER NOT NULL CHECK(typeof(total_ugx)='integer' AND total_ugx>=0),
        cost_remaining_ugx INTEGER NOT NULL CHECK(typeof(cost_remaining_ugx)='integer' AND cost_remaining_ugx BETWEEN 0 AND total_ugx),
        CHECK(source!='purchase' OR supplier_id IS NOT NULL),
        CHECK(remaining_grams!=0 OR cost_remaining_ugx=0),
        UNIQUE(farm_id,item_id,id),
        FOREIGN KEY(farm_id,item_id) REFERENCES feed_items(farm_id,id),
        FOREIGN KEY(farm_id,supplier_id) REFERENCES feed_suppliers(farm_id,id))""",
    """CREATE TABLE feed_issues (
        id TEXT PRIMARY KEY NOT NULL, farm_id TEXT NOT NULL, item_id TEXT NOT NULL,
        issue_date TEXT NOT NULL, purpose TEXT NOT NULL CHECK(purpose IN ('feeding','waste')),
        quantity_grams INTEGER NOT NULL CHECK(typeof(quantity_grams)='integer' AND quantity_grams>0),
        cost_ugx INTEGER NOT NULL CHECK(typeof(cost_ugx)='integer' AND cost_ugx>=0),
        notes TEXT NOT NULL DEFAULT '', UNIQUE(farm_id,item_id,id),
        FOREIGN KEY(farm_id,item_id) REFERENCES feed_items(farm_id,id))""",
    """CREATE TABLE feed_allocations (
        farm_id TEXT NOT NULL, item_id TEXT NOT NULL,
        issue_id TEXT NOT NULL, lot_id TEXT NOT NULL,
        quantity_grams INTEGER NOT NULL CHECK(typeof(quantity_grams)='integer' AND quantity_grams>0),
        cost_ugx INTEGER NOT NULL CHECK(typeof(cost_ugx)='integer' AND cost_ugx>=0),
        PRIMARY KEY(issue_id,lot_id),
        FOREIGN KEY(farm_id,item_id,issue_id) REFERENCES feed_issues(farm_id,item_id,id),
        FOREIGN KEY(farm_id,item_id,lot_id) REFERENCES feed_lots(farm_id,item_id,id))""",
    "CREATE INDEX feed_fifo_lookup ON feed_lots(farm_id,item_id,receipt_seq)",
    "CREATE INDEX feed_issue_lookup ON feed_issues(farm_id,item_id,issue_date)"
]
