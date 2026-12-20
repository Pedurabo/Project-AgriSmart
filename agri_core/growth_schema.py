"""V003 offspring lifecycle schema."""

MIGRATION_V003 = [

    """
    CREATE TABLE weaning_records (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        livestock_id TEXT NOT NULL UNIQUE REFERENCES livestock(id),
        weaning_date TEXT NOT NULL,
        quantity INTEGER NOT NULL CHECK(
            typeof(quantity) = 'integer' AND quantity > 0
        )
    )
    """,

    """
    CREATE TABLE weight_records (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        livestock_id TEXT NOT NULL REFERENCES livestock(id),
        measured_date TEXT NOT NULL,
        average_weight_grams INTEGER NOT NULL CHECK(
            typeof(average_weight_grams) = 'integer'
            AND average_weight_grams > 0
        ),
        sample_quantity INTEGER NOT NULL CHECK(
            typeof(sample_quantity) = 'integer'
            AND sample_quantity > 0
        )
    )
    """,

    """
    CREATE TABLE livestock_transfers (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        source_batch_id TEXT NOT NULL REFERENCES livestock(id),
        individual_id TEXT NOT NULL UNIQUE REFERENCES livestock(id),
        transfer_date TEXT NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 1 CHECK(quantity = 1),
        CHECK(source_batch_id != individual_id)
    )
    """,

    """
    CREATE TABLE market_readiness (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        livestock_id TEXT NOT NULL REFERENCES livestock(id),
        assessed_date TEXT NOT NULL,
        ready INTEGER NOT NULL CHECK(ready IN (0, 1)),
        notes TEXT NOT NULL DEFAULT ''
    )
    """,

    """
    CREATE INDEX weight_records_lookup
    ON weight_records(farm_id, livestock_id, measured_date)
    """,

    """
    CREATE INDEX livestock_transfer_lookup
    ON livestock_transfers(farm_id, source_batch_id)
    """,

    """
    CREATE INDEX market_readiness_lookup
    ON market_readiness(farm_id, livestock_id, assessed_date)
    """,
]