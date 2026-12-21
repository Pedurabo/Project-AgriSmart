"""V012 farm-scoped accounting periods and immutable closing."""

MIGRATION_V012 = [
    """
    CREATE TABLE accounting_periods(
        farm TEXT NOT NULL REFERENCES farms(id),
        id TEXT NOT NULL,
        starts_on TEXT NOT NULL CHECK(
            date(starts_on, '+0 days') IS starts_on
            AND starts_on BETWEEN '0001-01-01' AND '9999-12-31'
        ),
        ends_on TEXT NOT NULL CHECK(
            date(ends_on, '+0 days') IS ends_on
            AND ends_on BETWEEN '0001-01-01' AND '9999-12-31'
        ),
        created_by TEXT NOT NULL CHECK(
            length(trim(created_by)) BETWEEN 1 AND 500
        ),
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(farm, id),
        CHECK(starts_on <= ends_on)
    ) WITHOUT ROWID
    """,
    """
    CREATE INDEX accounting_period_dates
    ON accounting_periods(farm, starts_on, ends_on)
    """,
    """
    CREATE TABLE accounting_period_closures(
        farm TEXT NOT NULL,
        period TEXT NOT NULL,
        closed_by TEXT NOT NULL CHECK(
            length(trim(closed_by)) BETWEEN 1 AND 500
        ),
        reason TEXT NOT NULL CHECK(
            length(trim(reason)) BETWEEN 1 AND 500
        ),
        closed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(farm, period),
        FOREIGN KEY(farm, period)
            REFERENCES accounting_periods(farm, id)
    ) WITHOUT ROWID
    """,
    """
    CREATE TRIGGER accounting_period_no_overlap
    BEFORE INSERT ON accounting_periods
    WHEN EXISTS(
        SELECT 1 FROM accounting_periods
        WHERE farm=NEW.farm
        AND (
            id=NEW.id
            OR (
                starts_on <= NEW.ends_on
                AND ends_on >= NEW.starts_on
            )
        )
    )
    BEGIN
        SELECT RAISE(ABORT, 'overlapping or duplicate period');
    END
    """,
    """
    CREATE TRIGGER accounting_period_no_reclose
    BEFORE INSERT ON accounting_period_closures
    WHEN EXISTS(
        SELECT 1 FROM accounting_period_closures
        WHERE farm=NEW.farm AND period=NEW.period
    )
    BEGIN
        SELECT RAISE(ABORT, 'period already closed');
    END
    """,
    """
    CREATE TRIGGER accounting_period_closed_posting
    BEFORE INSERT ON journal_entries
    WHEN EXISTS(
        SELECT 1
        FROM accounting_periods p
        JOIN accounting_period_closures c
          ON c.farm=p.farm AND c.period=p.id
        WHERE p.farm=NEW.farm
        AND NEW.day BETWEEN p.starts_on AND p.ends_on
    )
    BEGIN
        SELECT RAISE(ABORT, 'accounting period closed');
    END
    """,
]

for table in (
    "accounting_periods",
    "accounting_period_closures",
):
    for operation in ("UPDATE", "DELETE"):
        MIGRATION_V012.append(
            f"""
            CREATE TRIGGER lock_{table}_{operation}
            BEFORE {operation} ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'immutable accounting period');
            END
            """
        )
