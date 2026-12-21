"""Owner-authorized accounting period management."""

from uuid import uuid4

from agri_core.accounting import Ledger, day, text


class AccountingPeriods:
    def __init__(self, db, farm, actor, role):
        identity = Ledger(db, farm, actor, role)
        self.db = db
        self.farm = identity.f
        self.actor = identity.actor

    def require_write_connection(self):
        if (
            self.db.in_transaction
            or not self.db.execute(
                "PRAGMA foreign_keys"
            ).fetchone()[0]
        ):
            raise RuntimeError(
                "Independent connection with foreign keys required"
            )

    def create(self, starts_on, ends_on):
        starts_on = day(starts_on)
        ends_on = day(ends_on)

        if starts_on > ends_on:
            raise ValueError("Invalid accounting period")

        self.require_write_connection()
        identifier = str(uuid4())

        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute(
                """
                INSERT INTO accounting_periods(
                    farm, id, starts_on, ends_on, created_by
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    self.farm,
                    identifier,
                    starts_on,
                    ends_on,
                    self.actor,
                ),
            )

        return identifier

    def close(self, identifier, reason):
        identifier = text(identifier)
        reason = text(reason)
        self.require_write_connection()

        with self.db:
            self.db.execute("BEGIN IMMEDIATE")

            if self.get(identifier) is None:
                raise ValueError("Unknown accounting period")

            self.db.execute(
                """
                INSERT INTO accounting_period_closures(
                    farm, period, closed_by, reason
                ) VALUES (?, ?, ?, ?)
                """,
                (
                    self.farm,
                    identifier,
                    self.actor,
                    reason,
                ),
            )

        return self.get(identifier)

    def get(self, identifier):
        row = self.db.execute(
            """
            SELECT p.*,
                CASE WHEN c.period IS NULL
                    THEN 'open' ELSE 'closed'
                END AS status,
                c.closed_by,
                c.closed_at,
                c.reason AS closing_reason
            FROM accounting_periods p
            LEFT JOIN accounting_period_closures c
              ON c.farm=p.farm AND c.period=p.id
            WHERE p.farm=? AND p.id=?
            """,
            (self.farm, text(identifier)),
        ).fetchone()

        return dict(row) if row is not None else None

    def list(self, limit=50, offset=0):
        if (
            type(limit) is not int
            or type(offset) is not int
            or not 1 <= limit <= 200
            or not 0 <= offset <= 2147483647
        ):
            raise ValueError("Invalid pagination")

        keys = self.db.execute(
            """
            SELECT id FROM accounting_periods
            WHERE farm=?
            ORDER BY starts_on DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            (self.farm, limit, offset),
        ).fetchall()

        total = self.db.execute(
            "SELECT COUNT(*) FROM accounting_periods WHERE farm=?",
            (self.farm,),
        ).fetchone()[0]

        return {
            "items": [self.get(row[0]) for row in keys],
            "limit": limit,
            "offset": offset,
            "total": total,
        }
