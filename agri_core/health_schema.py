"""V007 farm-scoped animal health records."""

MIGRATION_V007 = [
    """CREATE UNIQUE INDEX livestock_farm_identity
       ON livestock(farm_id, id)""",

    """CREATE UNIQUE INDEX livestock_event_identity
       ON livestock_events(livestock_id, id)""",

    """CREATE TABLE veterinary_visits (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL,
        livestock_id TEXT NOT NULL,
        visit_date TEXT NOT NULL,
        professional TEXT NOT NULL
            CHECK(length(trim(professional)) > 0),
        observations TEXT NOT NULL
            CHECK(length(trim(observations)) > 0),
        cost_ugx INTEGER NOT NULL
            CHECK(typeof(cost_ugx) = 'integer' AND cost_ugx >= 0),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(farm_id, livestock_id)
            REFERENCES livestock(farm_id, id)
    )""",

    """CREATE TABLE health_observations (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL,
        livestock_id TEXT NOT NULL,
        observed_date TEXT NOT NULL,
        symptoms TEXT NOT NULL
            CHECK(length(trim(symptoms)) > 0),
        affected_quantity INTEGER NOT NULL
            CHECK(typeof(affected_quantity) = 'integer'
                AND affected_quantity > 0),
        recorded_by TEXT NOT NULL
            CHECK(length(trim(recorded_by)) > 0),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(farm_id, livestock_id)
            REFERENCES livestock(farm_id, id)
    )""",

    """CREATE TABLE health_isolation_events (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL,
        livestock_id TEXT NOT NULL,
        event_date TEXT NOT NULL,
        action TEXT NOT NULL
            CHECK(action IN ('isolate', 'release')),
        reason TEXT NOT NULL
            CHECK(length(trim(reason)) > 0),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(farm_id, livestock_id)
            REFERENCES livestock(farm_id, id)
    )""",

    """CREATE TABLE mortality_causes (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL,
        livestock_id TEXT NOT NULL,
        death_event_id TEXT NOT NULL UNIQUE,
        recorded_date TEXT NOT NULL,
        cause TEXT NOT NULL
            CHECK(length(trim(cause)) > 0),
        confirmation_status TEXT NOT NULL
            CHECK(confirmation_status IN (
                'unknown', 'suspected', 'confirmed'
            )),
        recorded_by TEXT NOT NULL
            CHECK(length(trim(recorded_by)) > 0),
        professional TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK(confirmation_status != 'confirmed'
            OR (professional IS NOT NULL
                AND length(trim(professional)) > 0)),
        FOREIGN KEY(farm_id, livestock_id)
            REFERENCES livestock(farm_id, id),
        FOREIGN KEY(livestock_id, death_event_id)
            REFERENCES livestock_events(livestock_id, id)
    )""",

    """CREATE TRIGGER mortality_requires_death
       BEFORE INSERT ON mortality_causes
       WHEN NOT EXISTS (
           SELECT 1 FROM livestock_events
           WHERE id = NEW.death_event_id
             AND livestock_id = NEW.livestock_id
             AND event_type = 'death'
       )
       BEGIN
           SELECT RAISE(ABORT, 'Death event required');
       END""",
]

for table, date_column in (
    ("veterinary_visits", "visit_date"),
    ("health_observations", "observed_date"),
    ("health_isolation_events", "event_date"),
    ("mortality_causes", "recorded_date"),
):
    MIGRATION_V007.extend([
        f"""CREATE INDEX {table}_lookup
            ON {table}(farm_id, livestock_id, {date_column})""",

        f"""CREATE TRIGGER {table}_no_update
            BEFORE UPDATE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'Health record is immutable');
            END""",

        f"""CREATE TRIGGER {table}_no_delete
            BEFORE DELETE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'Health record is immutable');
            END""",
    ])