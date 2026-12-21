import sqlite3

from agri_core.breeding_schema import MIGRATION_V002
from agri_core.growth_schema import MIGRATION_V003
from agri_core.feed_schema import MIGRATION_V004
from agri_core.recipe_schema import MIGRATION_V005
from agri_core.adjustment_schema import MIGRATION_V006
from agri_core.health_schema import MIGRATION_V007
from agri_core.medicine_schema import MIGRATION_V008
from agri_core.treatment_schema import MIGRATION_V009
from agri_core.preventive_schema import MIGRATION_V010


from agri_core.accounting_schema import MIGRATION_V011
from agri_core.period_schema import MIGRATION_V012
from agri_core.provenance_schema import MIGRATION_V013
from agri_core.financial_year_schema import MIGRATION_V014

SCHEMA_VERSION = 14

STATEMENTS = [

    """
    CREATE TABLE farms (
        id TEXT PRIMARY KEY NOT NULL,
        name TEXT NOT NULL
            CHECK(length(trim(name)) > 0),
        created_at TEXT NOT NULL
            DEFAULT CURRENT_TIMESTAMP
    )
    """,

    """
    CREATE TABLE housing (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        name TEXT NOT NULL
            CHECK(length(trim(name)) > 0),
        UNIQUE(farm_id, name),
        UNIQUE(farm_id, id)
    )
    """,

    """
    CREATE TABLE livestock (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        housing_id TEXT,
        code TEXT NOT NULL
            CHECK(length(trim(code)) > 0),
        species TEXT NOT NULL
            CHECK(species IN ('pig', 'cattle', 'goat')),
        registration_type TEXT NOT NULL
            CHECK(registration_type IN ('individual', 'batch')),
        sex TEXT NOT NULL
            CHECK(sex IN ('male', 'female', 'mixed', 'unknown')),
        initial_quantity INTEGER NOT NULL
            CHECK(typeof(initial_quantity) = 'integer'
                AND initial_quantity > 0),
        remaining_quantity INTEGER NOT NULL
            CHECK(typeof(remaining_quantity) = 'integer'
                AND remaining_quantity >= 0
                AND remaining_quantity <= initial_quantity),
        created_at TEXT NOT NULL
            DEFAULT CURRENT_TIMESTAMP,
        CHECK(registration_type != 'individual'
            OR (initial_quantity = 1 AND sex != 'mixed')),
        UNIQUE(farm_id, code),
        FOREIGN KEY(farm_id, housing_id)
            REFERENCES housing(farm_id, id)
    )
    """,

    """
    CREATE TABLE livestock_events (
        id TEXT PRIMARY KEY NOT NULL,
        livestock_id TEXT NOT NULL REFERENCES livestock(id),
        event_type TEXT NOT NULL
            CHECK(event_type IN ('registration', 'sale', 'death')),
        quantity INTEGER NOT NULL
            CHECK(typeof(quantity) = 'integer' AND quantity > 0),
        created_at TEXT NOT NULL
            DEFAULT CURRENT_TIMESTAMP
    )
    """,

    """
    CREATE INDEX livestock_farm_species_idx
    ON livestock(farm_id, species)
    """,

    """
    CREATE INDEX livestock_events_idx
    ON livestock_events(livestock_id)
    """,
]


def open_database(path=":memory:"):

    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")

    try:
        db.execute("BEGIN IMMEDIATE")

        version = db.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if version == 0:
            for statement in STATEMENTS:
                db.execute(statement)

            db.execute("PRAGMA user_version = 1")
            version = 1

        if version == 1:

            for statement in MIGRATION_V002:
                db.execute(statement)

            db.execute("PRAGMA user_version = 2")
            version = 2

        if version == 2:

            for statement in MIGRATION_V003:
                db.execute(statement)

            db.execute("PRAGMA user_version = 3")
            version = 3

        if version == 3:
            for statement in MIGRATION_V004:
                db.execute(statement)
            db.execute("PRAGMA user_version = 4")
            version = 4

        if version == 4:
            for statement in MIGRATION_V005:
                db.execute(statement)
            db.execute("PRAGMA user_version = 5")
            version = 5

        if version == 5:
            for statement in MIGRATION_V006:
                db.execute(statement)
            db.execute("PRAGMA user_version = 6")
            version = 6

        if version == 6:
            for statement in MIGRATION_V007:
                db.execute(statement)
            db.execute("PRAGMA user_version = 7")
            version = 7

        if version == 7:
            for statement in MIGRATION_V008:
                db.execute(statement)
            db.execute("PRAGMA user_version = 8")
            version = 8

        if version == 8:
            for statement in MIGRATION_V009:
                db.execute(statement)
            db.execute("PRAGMA user_version = 9")
            version = 9

        if version == 9:
            for statement in MIGRATION_V010:
                db.execute(statement)
            db.execute("PRAGMA user_version = 10")
            version = 10

        if version == 10:
            for statement in MIGRATION_V011:
                db.execute(statement)
            db.execute("PRAGMA user_version = 11")
            version = 11

        if version == 11:
            for statement in MIGRATION_V012:
                db.execute(statement)
            db.execute("PRAGMA user_version = 12")
            version = 12

        if version == 12:
            for statement in MIGRATION_V013:
                db.execute(statement)
            db.execute("PRAGMA user_version = 13")
            version = 13

        if version == 13:
            for statement in MIGRATION_V014:
                db.execute(statement)
            db.execute("PRAGMA user_version = 14")
            version = 14
        if version != SCHEMA_VERSION:
            raise RuntimeError("Unsupported schema version")

        db.commit()

        return db

    except Exception:
        db.rollback()
        db.close()
        raise
