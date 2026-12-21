"""V008 medication inventory foundation."""

MIGRATION_V008 = [
    """CREATE TABLE medicines (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        code TEXT NOT NULL,
        name TEXT NOT NULL,
        strength TEXT NOT NULL,
        formulation TEXT NOT NULL,
        unit TEXT NOT NULL CHECK(unit IN (
            'microlitre', 'milligram', 'tablet',
            'capsule', 'unit'
        )),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(farm_id, code),
        UNIQUE(farm_id, id),
        CHECK(length(trim(code)) > 0),
        CHECK(length(trim(name)) > 0),
        CHECK(length(trim(strength)) > 0),
        CHECK(length(trim(formulation)) > 0)
    )""",

    """CREATE TABLE medicine_suppliers (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        name TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(farm_id, name),
        UNIQUE(farm_id, id),
        CHECK(length(trim(name)) > 0)
    )""",

    """CREATE TABLE medicine_receipts (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL,
        medicine_id TEXT NOT NULL,
        supplier_id TEXT NOT NULL,
        receipt_code TEXT NOT NULL,
        batch_number TEXT NOT NULL,
        received_date TEXT NOT NULL,
        expiry_date TEXT NOT NULL,
        quantity INTEGER NOT NULL
            CHECK(typeof(quantity) = 'integer'
                AND quantity > 0),
        total_ugx INTEGER NOT NULL
            CHECK(typeof(total_ugx) = 'integer'
                AND total_ugx >= 0),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(farm_id, receipt_code),
        UNIQUE(farm_id, id),
        CHECK(length(trim(receipt_code)) > 0),
        CHECK(length(trim(batch_number)) > 0),
        CHECK(expiry_date >= received_date),
        FOREIGN KEY(farm_id, medicine_id)
            REFERENCES medicines(farm_id, id),
        FOREIGN KEY(farm_id, supplier_id)
            REFERENCES medicine_suppliers(farm_id, id)
    )""",

    """CREATE INDEX medicine_receipt_lookup
       ON medicine_receipts(
           farm_id, medicine_id, expiry_date, received_date
       )""",

    """CREATE INDEX medicine_receipt_expenditure
       ON medicine_receipts(farm_id, received_date)""",
]

for table in (
    "medicines",
    "medicine_suppliers",
    "medicine_receipts",
):
    MIGRATION_V008.extend([
        f"""CREATE TRIGGER {table}_no_update
            BEFORE UPDATE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'Immutable medicine record');
            END""",

        f"""CREATE TRIGGER {table}_no_delete
            BEFORE DELETE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'Immutable medicine record');
            END""",
    ])