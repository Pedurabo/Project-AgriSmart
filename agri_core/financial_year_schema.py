"""Immutable farm-specific financial year definitions."""

MIGRATION_V014 = [
    """
    CREATE TABLE financial_years (
        farm TEXT NOT NULL,
        id TEXT NOT NULL,
        starts_on TEXT NOT NULL,
        ends_on TEXT NOT NULL,
        actor TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

        PRIMARY KEY (farm, id),
        FOREIGN KEY (farm) REFERENCES farms(id) ON DELETE RESTRICT,

        CHECK (
            date(starts_on, '+0 days') IS starts_on
            AND starts_on BETWEEN '0001-01-01' AND '9999-12-31'
        ),

        CHECK (
            date(ends_on, '+0 days') IS ends_on
            AND ends_on BETWEEN '0001-01-01' AND '9999-12-31'
        ),

        CHECK (starts_on <= ends_on),
        CHECK (length(trim(actor)) BETWEEN 1 AND 500)
    )
    """,
    """
    CREATE INDEX financial_year_dates
    ON financial_years(farm, starts_on, ends_on)
    """,
    """
    CREATE TRIGGER financial_year_no_overlap
    BEFORE INSERT ON financial_years
    WHEN EXISTS (
        SELECT 1
        FROM financial_years
        WHERE farm = NEW.farm
          AND (
              id = NEW.id
              OR (
                  starts_on <= NEW.ends_on
                  AND ends_on >= NEW.starts_on
              )
          )
    )
    BEGIN
        SELECT RAISE(ABORT, 'Financial year overlaps existing year');
    END
    """,
    """
    CREATE TRIGGER financial_year_no_update
    BEFORE UPDATE ON financial_years
    BEGIN
        SELECT RAISE(ABORT, 'Financial year is immutable');
    END
    """,
    """
    CREATE TRIGGER financial_year_no_delete
    BEFORE DELETE ON financial_years
    BEGIN
        SELECT RAISE(ABORT, 'Financial year is immutable');
    END
    """,
]
