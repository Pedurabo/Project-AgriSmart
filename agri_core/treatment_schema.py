"""V009 veterinary treatment and medication administration."""

MIGRATION_V009 = [
    """CREATE TABLE treatments (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL,
        livestock_id TEXT NOT NULL,
        medicine_id TEXT NOT NULL,
        code TEXT NOT NULL,
        treatment_date TEXT NOT NULL,
        professional TEXT NOT NULL,
        instructions TEXT NOT NULL,
        reason TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(farm_id, code),
        UNIQUE(farm_id, id),
        CHECK(length(trim(code)) > 0),
        CHECK(length(trim(professional)) > 0),
        CHECK(length(trim(instructions)) > 0),
        CHECK(length(trim(reason)) > 0),
        FOREIGN KEY(farm_id, livestock_id)
            REFERENCES livestock(farm_id, id),
        FOREIGN KEY(farm_id, medicine_id)
            REFERENCES medicines(farm_id, id)
    )""",

    """CREATE TABLE medication_administrations (
        id TEXT PRIMARY KEY NOT NULL,
        farm_id TEXT NOT NULL,
        treatment_id TEXT NOT NULL,
        receipt_id TEXT NOT NULL,
        code TEXT NOT NULL,
        administered_date TEXT NOT NULL,
        quantity INTEGER NOT NULL
            CHECK(typeof(quantity)='integer' AND quantity>0),
        affected_quantity INTEGER NOT NULL
            CHECK(typeof(affected_quantity)='integer'
                  AND affected_quantity>0),
        cost_ugx INTEGER NOT NULL
            CHECK(typeof(cost_ugx)='integer' AND cost_ugx>=0),
        administered_by TEXT NOT NULL,
        withdrawal_instructions TEXT NOT NULL,
        meat_withdrawal_until TEXT,
        milk_withdrawal_until TEXT,
        egg_withdrawal_until TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(farm_id, code),
        CHECK(length(trim(code))>0),
        CHECK(length(trim(administered_by))>0),
        CHECK(length(trim(withdrawal_instructions))>0),
        CHECK(meat_withdrawal_until IS NULL OR
              meat_withdrawal_until>=administered_date),
        CHECK(milk_withdrawal_until IS NULL OR
              milk_withdrawal_until>=administered_date),
        CHECK(egg_withdrawal_until IS NULL OR
              egg_withdrawal_until>=administered_date),
        FOREIGN KEY(farm_id, treatment_id)
            REFERENCES treatments(farm_id, id),
        FOREIGN KEY(farm_id, receipt_id)
            REFERENCES medicine_receipts(farm_id, id)
    )""",

    """CREATE INDEX treatment_livestock_lookup
       ON treatments(farm_id, livestock_id, treatment_date)""",

    """CREATE INDEX administration_receipt_lookup
       ON medication_administrations(
           farm_id, receipt_id, administered_date
       )""",

    """CREATE INDEX administration_treatment_lookup
       ON medication_administrations(
           farm_id, treatment_id, administered_date
       )""",

    """CREATE TRIGGER administration_validate
       BEFORE INSERT ON medication_administrations
       BEGIN
           SELECT CASE WHEN NOT EXISTS (
               SELECT 1
               FROM treatments t
               JOIN medicine_receipts r
                 ON r.farm_id=t.farm_id
                AND r.medicine_id=t.medicine_id
               JOIN livestock l
                 ON l.farm_id=t.farm_id
                AND l.id=t.livestock_id
               WHERE t.farm_id=NEW.farm_id
                 AND t.id=NEW.treatment_id
                 AND r.id=NEW.receipt_id
                 AND NEW.administered_date>=t.treatment_date
                 AND NEW.administered_date>=r.received_date
                 AND NEW.administered_date<r.expiry_date
                 AND l.remaining_quantity>=NEW.affected_quantity
           ) THEN RAISE(ABORT, 'Invalid administration reference')
           END;

           SELECT CASE WHEN NEW.quantity > (
               SELECT quantity FROM medicine_receipts
               WHERE farm_id=NEW.farm_id AND id=NEW.receipt_id
           ) - COALESCE((
               SELECT SUM(quantity)
               FROM medication_administrations
               WHERE farm_id=NEW.farm_id
                 AND receipt_id=NEW.receipt_id
           ), 0)
           THEN RAISE(ABORT, 'Insufficient medication stock')
           END;

           SELECT CASE WHEN NEW.cost_ugx > (
               SELECT total_ugx FROM medicine_receipts
               WHERE farm_id=NEW.farm_id AND id=NEW.receipt_id
           ) - COALESCE((
               SELECT SUM(cost_ugx)
               FROM medication_administrations
               WHERE farm_id=NEW.farm_id
                 AND receipt_id=NEW.receipt_id
           ), 0)
           THEN RAISE(ABORT, 'Medication cost exceeds receipt')
           END;

           SELECT CASE WHEN EXISTS (
               SELECT 1 FROM medication_administrations
               WHERE farm_id=NEW.farm_id
                 AND receipt_id=NEW.receipt_id
                 AND administered_date>NEW.administered_date
           ) THEN RAISE(ABORT, 'Administration chronology conflict')
           END;
       END""",
]

for table in ("treatments", "medication_administrations"):
    MIGRATION_V009.extend([
        f"""CREATE TRIGGER {table}_no_update
            BEFORE UPDATE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'Immutable treatment record');
            END""",

        f"""CREATE TRIGGER {table}_no_delete
            BEFORE DELETE ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'Immutable treatment record');
            END""",
    ])