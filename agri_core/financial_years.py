"""Owner-authorized financial year management."""

from uuid import uuid4

from agri_core.accounting import Ledger, day, text


class FinancialYears:
    def __init__(self, db, farm, actor, role):
        ledger = Ledger(db, farm, actor, role)

        self.db = db
        self.farm = ledger.f
        self.actor = ledger.actor

    def create(self, starts_on, ends_on):
        starts_on = day(starts_on)
        ends_on = day(ends_on)

        if starts_on > ends_on:
            raise ValueError("Invalid financial year date range")

        if self.db.in_transaction:
            raise RuntimeError(
                "Financial year creation requires independent transaction"
            )

        if self.db.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            raise RuntimeError("Foreign key enforcement required")

        identifier = uuid4().hex

        with self.db:
            self.db.execute("BEGIN IMMEDIATE")

            self.db.execute(
                """
                INSERT INTO financial_years (
                    farm, id, starts_on, ends_on, actor
                )
                VALUES (?, ?, ?, ?, ?)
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

    def get(self, identifier):
        identifier = text(identifier)

        row = self.db.execute(
            """
            SELECT *
            FROM financial_years
            WHERE farm = ? AND id = ?
            """,
            (self.farm, identifier),
        ).fetchone()

        if row is None:
            raise ValueError("Unknown financial year")

        return dict(row)

    def list(self, limit=50, offset=0):
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError("Invalid limit")

        if type(offset) is not int or not 0 <= offset <= 2147483647:
            raise ValueError("Invalid offset")

        rows = self.db.execute(
            """
            SELECT *
            FROM financial_years
            WHERE farm = ?
            ORDER BY starts_on DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            (self.farm, limit, offset),
        ).fetchall()

        return [dict(row) for row in rows]

    def containing(self, when):
        when = day(when)

        row = self.db.execute(
            """
            SELECT *
            FROM financial_years
            WHERE farm = ?
              AND starts_on <= ?
              AND ends_on >= ?
            """,
            (self.farm, when, when),
        ).fetchone()

        return dict(row) if row is not None else None
