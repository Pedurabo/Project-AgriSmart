"""V011 double-entry accounting foundation."""

MIGRATION_V011 = [

    """
    CREATE TABLE financial_accounts(
        farm TEXT NOT NULL REFERENCES farms(id),
        code TEXT NOT NULL,
        name TEXT NOT NULL,
        kind TEXT NOT NULL,
        PRIMARY KEY(farm, code)
    ) WITHOUT ROWID
    """,

    """
    CREATE TABLE journal_entries(
        farm TEXT NOT NULL REFERENCES farms(id),
        id TEXT NOT NULL,

        day TEXT NOT NULL CHECK(
            date(day, '+0 days') IS day
            AND day BETWEEN '0001-01-01' AND '9999-12-31'
        ),

        source TEXT NOT NULL CHECK(
            length(trim(source)) > 0
        ),

        memo TEXT NOT NULL,
        actor TEXT NOT NULL,
        reversal TEXT,

        PRIMARY KEY(farm, id),
        UNIQUE(farm, source),
        UNIQUE(farm, reversal),

        FOREIGN KEY(farm, reversal)
            REFERENCES journal_entries(farm, id)

    ) WITHOUT ROWID
    """,

    """
    CREATE TABLE journal_lines(
        farm TEXT NOT NULL,
        entry TEXT NOT NULL,
        code TEXT NOT NULL,

        amount BLOB NOT NULL CHECK(
            typeof(amount) = 'integer'
            AND amount <> 0
            AND amount > -9223372036854775808
        ),

        PRIMARY KEY(farm, entry, code),

        FOREIGN KEY(farm, code)
            REFERENCES financial_accounts(farm, code),

        FOREIGN KEY(farm, entry)
            REFERENCES journal_entries(farm, id)
            DEFERRABLE INITIALLY DEFERRED

    ) WITHOUT ROWID
    """,

    """
    CREATE TRIGGER sealed
    BEFORE INSERT ON journal_lines
    WHEN EXISTS(
        SELECT 1
        FROM journal_entries
        WHERE farm = NEW.farm
        AND id = NEW.entry
    )
    BEGIN
        SELECT RAISE(ABORT, 'sealed');
    END
    """,

    """
    CREATE TRIGGER validate_post
    BEFORE INSERT ON journal_entries
    BEGIN

        SELECT CASE WHEN (
            SELECT COUNT(*) < 2 OR SUM(amount) <> 0
            FROM journal_lines
            WHERE farm = NEW.farm
            AND entry = NEW.id
        )
        THEN RAISE(ABORT, 'unbalanced')
        END;

        SELECT CASE WHEN NEW.reversal IS NOT NULL
        AND (

            NOT EXISTS(
                SELECT 1
                FROM journal_entries
                WHERE farm = NEW.farm
                AND id = NEW.reversal
                AND reversal IS NULL
                AND day <= NEW.day
            )

            OR (
                SELECT COUNT(*)
                FROM journal_lines
                WHERE farm = NEW.farm
                AND entry = NEW.id
            ) <> (
                SELECT COUNT(*)
                FROM journal_lines
                WHERE farm = NEW.farm
                AND entry = NEW.reversal
            )

            OR EXISTS(
                SELECT 1
                FROM journal_lines a
                WHERE a.farm = NEW.farm
                AND a.entry = NEW.id
                AND NOT EXISTS(
                    SELECT 1
                    FROM journal_lines b
                    WHERE b.farm = a.farm
                    AND b.entry = NEW.reversal
                    AND b.code = a.code
                    AND b.amount = -a.amount
                )
            )
        )
        THEN RAISE(ABORT, 'invalid reversal')
        END;

    END
    """,
]


for table in (
    "journal_entries",
    "journal_lines",
    "financial_accounts",
):

    for operation in ("UPDATE", "DELETE"):

        MIGRATION_V011.append(
            f"""
            CREATE TRIGGER lock_{table}_{operation}
            BEFORE {operation} ON {table}
            BEGIN
                SELECT RAISE(ABORT, 'immutable');
            END
            """
        )


MIGRATION_V011 += [

    """
    CREATE TRIGGER no_repost
    BEFORE INSERT ON journal_entries
    WHEN EXISTS(
        SELECT 1
        FROM journal_entries
        WHERE farm = NEW.farm
        AND (
            id = NEW.id
            OR source = NEW.source
            OR reversal = NEW.reversal
        )
    )
    BEGIN
        SELECT RAISE(ABORT, 'duplicate posting');
    END
    """,

    """
    CREATE TRIGGER no_rechart
    BEFORE INSERT ON financial_accounts
    WHEN EXISTS(
        SELECT 1
        FROM financial_accounts
        WHERE farm = NEW.farm
        AND code = NEW.code
    )
    BEGIN
        SELECT RAISE(ABORT, 'duplicate account');
    END
    """,
]
