"""Transactional V002 breeding database migration."""

MIGRATION_V002 = [

    """
    CREATE TABLE pregnancies (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        dam_id TEXT NOT NULL REFERENCES livestock(id),
        sire_id TEXT REFERENCES livestock(id),
        breeding_date TEXT NOT NULL,
        expected_date TEXT,
        status TEXT NOT NULL DEFAULT 'active'
            CHECK(status IN ('active', 'delivered', 'ended')),
        closure_date TEXT,
        closure_reason TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

        CHECK(sire_id IS NULL OR sire_id != dam_id),

        CHECK(
            expected_date IS NULL
            OR expected_date >= breeding_date
        ),

        CHECK(
            closure_date IS NULL
            OR closure_date >= breeding_date
        ),

        CHECK(
            (
                status = 'active'
                AND closure_date IS NULL
                AND closure_reason IS NULL
            )
            OR
            (
                status != 'active'
                AND closure_date IS NOT NULL
                AND closure_reason IS NOT NULL
            )
        )
    )
    """,

    """
    CREATE UNIQUE INDEX active_pregnancy_per_dam
    ON pregnancies(dam_id)
    WHERE status = 'active'
    """,

    """
    CREATE INDEX pregnancies_farm_status_idx
    ON pregnancies(farm_id, status)
    """,

    """
    CREATE TABLE births (
        id TEXT PRIMARY KEY NOT NULL,
        pregnancy_id TEXT NOT NULL UNIQUE
            REFERENCES pregnancies(id),

        birth_date TEXT NOT NULL,

        live_quantity INTEGER NOT NULL
            CHECK(
                typeof(live_quantity) = 'integer'
                AND live_quantity >= 0
            ),

        stillborn_quantity INTEGER NOT NULL DEFAULT 0
            CHECK(
                typeof(stillborn_quantity) = 'integer'
                AND stillborn_quantity >= 0
            ),

        offspring_batch_id TEXT UNIQUE
            REFERENCES livestock(id),

        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

        CHECK(live_quantity + stillborn_quantity > 0),

        CHECK(
            (
                live_quantity = 0
                AND offspring_batch_id IS NULL
            )
            OR
            (
                live_quantity > 0
                AND offspring_batch_id IS NOT NULL
            )
        )
    )
    """,

    """
    CREATE TRIGGER close_pregnancy_on_dam_exit
    AFTER UPDATE OF remaining_quantity ON livestock
    WHEN OLD.remaining_quantity > 0
         AND NEW.remaining_quantity = 0
    BEGIN
        UPDATE pregnancies
        SET status = 'ended',
            closure_date = MAX(date('now'), breeding_date),
            closure_reason = 'dam_exit'
        WHERE dam_id = NEW.id
          AND farm_id = NEW.farm_id
          AND status = 'active';
    END
    """,
]