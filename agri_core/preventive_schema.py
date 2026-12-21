"""V010 preventive care schedules and immutable lifecycle events."""

MIGRATION_V010 = [
    """CREATE UNIQUE INDEX administration_farm_identity
       ON medication_administrations(farm_id, id)""",

    """CREATE TABLE preventive_plans (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL REFERENCES farms(id),
        livestock_id TEXT,
        code TEXT NOT NULL,
        category TEXT NOT NULL CHECK(category IN (
            'vaccination', 'deworming',
            'veterinary_followup', 'health_check'
        )),
        title TEXT NOT NULL,
        planned_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        professional TEXT NOT NULL,
        instructions TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(farm_id, code),
        UNIQUE(farm_id, id),
        CHECK(length(trim(code))>0),
        CHECK(length(trim(title))>0),
        CHECK(length(trim(professional))>0),
        CHECK(length(trim(instructions))>0),
        CHECK(due_date>=planned_date),
        CHECK(
            category NOT IN ('vaccination', 'deworming')
            OR livestock_id IS NOT NULL
        ),
        FOREIGN KEY(farm_id, livestock_id)
            REFERENCES livestock(farm_id, id)
    )""",

    """CREATE TABLE preventive_events (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL,
        plan_id TEXT NOT NULL,
        code TEXT NOT NULL,
        event_date TEXT NOT NULL,
        action TEXT NOT NULL CHECK(action IN (
            'reschedule', 'complete', 'cancel'
        )),
        new_due_date TEXT,
        recorded_by TEXT NOT NULL,
        professional TEXT,
        notes TEXT NOT NULL,
        administration_id TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(farm_id, code),
        UNIQUE(farm_id, administration_id),
        CHECK(length(trim(code))>0),
        CHECK(length(trim(recorded_by))>0),
        CHECK(length(trim(notes))>0),
        CHECK(
            (action='reschedule'
             AND new_due_date IS NOT NULL
             AND new_due_date>=event_date
             AND professional IS NOT NULL
             AND length(trim(professional))>0)
            OR
            (action<>'reschedule' AND new_due_date IS NULL)
        ),
        CHECK(
            administration_id IS NULL OR action='complete'
        ),
        FOREIGN KEY(farm_id, plan_id)
            REFERENCES preventive_plans(farm_id, id),
        FOREIGN KEY(farm_id, administration_id)
            REFERENCES medication_administrations(farm_id, id)
    )""",

    """CREATE INDEX preventive_plan_lookup
       ON preventive_plans(farm_id, livestock_id, due_date)""",

    """CREATE INDEX preventive_event_lookup
       ON preventive_events(farm_id, plan_id, event_date)""",

    """CREATE TRIGGER preventive_event_validate
       BEFORE INSERT ON preventive_events
       BEGIN
           SELECT CASE WHEN EXISTS (
               SELECT 1 FROM preventive_events
               WHERE farm_id=NEW.farm_id
                 AND plan_id=NEW.plan_id
                 AND action IN ('complete', 'cancel')
           ) THEN RAISE(ABORT, 'Preventive plan closed')
           END;

           SELECT CASE WHEN EXISTS (
               SELECT 1 FROM preventive_events
               WHERE farm_id=NEW.farm_id
                 AND plan_id=NEW.plan_id
                 AND event_date>NEW.event_date
           ) THEN RAISE(ABORT, 'Preventive event chronology')
           END;

           SELECT CASE WHEN NEW.event_date < (
               SELECT planned_date FROM preventive_plans
               WHERE farm_id=NEW.farm_id AND id=NEW.plan_id
           ) THEN RAISE(ABORT, 'Event precedes plan')
           END;

           SELECT CASE WHEN NEW.action='complete'
               AND EXISTS (
                   SELECT 1 FROM preventive_plans p
                   JOIN livestock l
                     ON l.farm_id=p.farm_id
                    AND l.id=p.livestock_id
                   WHERE p.farm_id=NEW.farm_id
                     AND p.id=NEW.plan_id
                     AND l.remaining_quantity=0
               )
           THEN RAISE(ABORT, 'Livestock inactive')
           END;

           SELECT CASE WHEN NEW.action='complete'
               AND NEW.administration_id IS NULL
               AND EXISTS (
                   SELECT 1 FROM preventive_plans
                   WHERE farm_id=NEW.farm_id
                     AND id=NEW.plan_id
                     AND category IN ('vaccination', 'deworming')
               )
           THEN RAISE(ABORT, 'Administration reference required')
           END;

           SELECT CASE WHEN NEW.administration_id IS NOT NULL
               AND NOT EXISTS (
                   SELECT 1
                   FROM preventive_plans p
                   JOIN medication_administrations a
                     ON a.farm_id=p.farm_id
                   JOIN treatments t
                     ON t.farm_id=a.farm_id
                    AND t.id=a.treatment_id
                   WHERE p.farm_id=NEW.farm_id
                     AND p.id=NEW.plan_id
                     AND a.id=NEW.administration_id
                     AND p.livestock_id=t.livestock_id
                     AND a.administered_date=NEW.event_date
                     AND a.administered_date>=p.planned_date
               )
           THEN RAISE(ABORT, 'Invalid administration reference')
           END;
       END""",
]

for table in ("preventive_plans", "preventive_events"):
    MIGRATION_V010.extend([
        f"""CREATE TRIGGER {table}_no_update
            BEFORE UPDATE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'Immutable preventive record');
            END""",

        f"""CREATE TRIGGER {table}_no_delete
            BEFORE DELETE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'Immutable preventive record');
            END""",
    ])