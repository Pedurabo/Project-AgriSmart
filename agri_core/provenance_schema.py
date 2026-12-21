"""V013 immutable financial source provenance."""

SOURCE_QUERIES = {
    "livestock_sale": """
        SELECT e.id
        FROM livestock_events e
        JOIN livestock l ON l.id=e.livestock_id
        WHERE l.farm_id={farm}
          AND e.id={source}
          AND e.event_type='sale'
    """,
    "feed_purchase": """
        SELECT id FROM feed_lots
        WHERE farm_id={farm}
          AND id={source}
          AND source='purchase'
    """,
    "medicine_purchase": """
        SELECT id FROM medicine_receipts
        WHERE farm_id={farm}
          AND id={source}
    """,
    "veterinary_service": """
        SELECT id FROM veterinary_visits
        WHERE farm_id={farm}
          AND id={source}
    """,
}

MIGRATION_V013 = [
    """
    CREATE TABLE journal_provenance (
        farm TEXT NOT NULL REFERENCES farms(id),
        journal_id TEXT NOT NULL,
        source_type TEXT NOT NULL CHECK(
            source_type IN (
                'livestock_sale',
                'feed_purchase',
                'medicine_purchase',
                'veterinary_service'
            )
        ),
        source_id TEXT NOT NULL CHECK(
            length(source_id) BETWEEN 1 AND 500
            AND trim(source_id)=source_id
        ),
        recorded_by TEXT NOT NULL CHECK(
            length(trim(recorded_by)) BETWEEN 1 AND 500
        ),
        recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(farm,journal_id),
        UNIQUE(farm,source_type,source_id),
        FOREIGN KEY(farm,journal_id)
            REFERENCES journal_entries(farm,id)
            DEFERRABLE INITIALLY DEFERRED
    ) WITHOUT ROWID
    """,
    """
    CREATE TRIGGER provenance_no_duplicate
    BEFORE INSERT ON journal_provenance
    WHEN EXISTS(
        SELECT 1 FROM journal_provenance
        WHERE farm=NEW.farm
          AND (
              journal_id=NEW.journal_id
              OR (
                  source_type=NEW.source_type
                  AND source_id=NEW.source_id
              )
          )
    )
    BEGIN
        SELECT RAISE(ABORT,'Duplicate financial provenance');
    END
    """,
    """
    CREATE TRIGGER provenance_no_retroactive_link
    BEFORE INSERT ON journal_provenance
    WHEN EXISTS(
        SELECT 1 FROM journal_entries
        WHERE farm=NEW.farm AND id=NEW.journal_id
    )
    BEGIN
        SELECT RAISE(ABORT,'Existing journal is sealed');
    END
    """,
    """
    CREATE TRIGGER provenance_validate_journal
    BEFORE INSERT ON journal_entries
    WHEN EXISTS(
        SELECT 1 FROM journal_provenance p
        WHERE p.farm=NEW.farm
          AND p.journal_id=NEW.id
          AND (
              NEW.reversal IS NOT NULL
              OR p.recorded_by<>NEW.actor
          )
    )
    BEGIN
        SELECT RAISE(ABORT,'Invalid provenance journal');
    END
    """,
]

for operation in ("UPDATE", "DELETE"):
    MIGRATION_V013.append(
        f"""
        CREATE TRIGGER provenance_no_{operation.lower()}
        BEFORE {operation} ON journal_provenance
        BEGIN
            SELECT RAISE(ABORT,'Immutable financial provenance');
        END
        """
    )

for source_type, query in SOURCE_QUERIES.items():
    sql = query.format(
        farm="NEW.farm",
        source="NEW.source_id",
    )

    MIGRATION_V013.append(
        f"""
        CREATE TRIGGER provenance_verify_{source_type}
        BEFORE INSERT ON journal_provenance
        WHEN NEW.source_type='{source_type}'
          AND NOT EXISTS({sql})
        BEGIN
            SELECT RAISE(ABORT,'Invalid operational source');
        END
        """
    )
