"""Authenticated owner-only financial HTTP API."""

import sqlite3

from contextlib import closing
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    conint,
    constr,
    field_validator,
)

from agri_core.accounting import CHART, Ledger, day
from agri_core.database import open_database


PREFIX = "/api/v1/farms/{farm_id}/accounting"

ACCOUNTING_READ_ROUTES = frozenset(
    PREFIX + suffix for suffix in (
        "/accounts",
        "/journals",
        "/journals/{journal_id}",
        "/trial-balance",
    )
)

ACCOUNTING_WRITE_ROUTES = frozenset(
    PREFIX + suffix for suffix in (
        "/journals",
        "/journals/{journal_id}/reverse",
    )
)

Reference = constr(
    strict=True,
    strip_whitespace=True,
    min_length=1,
    max_length=500,
)

Amount = conint(
    strict=True,
    ge=-(2**63 - 1),
    le=2**63 - 1,
)


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JournalLine(StrictInput):

    code: str
    amount_ugx: Amount

    @field_validator("code")
    @classmethod
    def validate_code(cls, value):
        if value not in CHART:
            raise ValueError("Unknown account")
        return value

    @field_validator("amount_ugx")
    @classmethod
    def validate_amount(cls, value):
        if value == 0:
            raise ValueError("Zero amount")
        return value


class JournalInput(StrictInput):

    day: str
    source: Reference
    memo: Reference

    lines: list[JournalLine] = Field(
        min_length=2,
        max_length=30,
    )

    @field_validator("day")
    @classmethod
    def validate_day(cls, value):
        return day(value)


class ReversalInput(StrictInput):

    day: str
    source: Reference
    reason: Reference

    @field_validator("day")
    @classmethod
    def validate_day(cls, value):
        return day(value)


def query_day(value):

    try:
        return day(value)

    except (ValueError, TypeError):
        raise HTTPException(
            422, "Invalid calendar date"
        ) from None


def create_accounting_router(database_path):

    router = APIRouter(
        prefix=PREFIX,
        tags=["accounting"],
    )

    def execute(request, farm_id, operation, read=False):

        farm = str(farm_id)

        principal = getattr(
            request.state,
            "accounting_identity",
            None,
        )

        if principal is None:
            raise HTTPException(
                401,
                "Authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )

        actor, role, scope = principal

        if role != "owner" or scope != farm:
            raise HTTPException(403, "Access denied")

        with closing(open_database(database_path)) as db:

            if read:
                db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN")

            try:

                exists = db.execute(
                    "SELECT 1 FROM farms WHERE id=?",
                    (farm,),
                ).fetchone()

                if exists is None:
                    raise HTTPException(404, "Farm not found")

                ledger = Ledger(
                    db,
                    farm,
                    actor,
                    role,
                )

                return operation(db, ledger, farm)

            except PermissionError:

                raise HTTPException(
                    403, "Access denied"
                ) from None

            except ValueError:

                raise HTTPException(
                    422, "Invalid accounting parameters"
                ) from None

            except sqlite3.IntegrityError:

                raise HTTPException(
                    409, "Accounting operation rejected"
                ) from None

            finally:

                if read and db.in_transaction:
                    db.rollback()

    def journal(db, farm, identifier):

        row = db.execute(
            """
            SELECT *
            FROM journal_entries
            WHERE farm=? AND id=?
            """,
            (farm, identifier),
        ).fetchone()

        if row is None:
            raise HTTPException(404, "Journal not found")

        result = dict(row)

        result["lines"] = [
            {
                "code": code,
                "amount_ugx": amount,
            }
            for code, amount in db.execute(
                """
                SELECT code, amount
                FROM journal_lines
                WHERE farm=? AND entry=?
                ORDER BY code
                """,
                (farm, identifier),
            )
        ]

        return result

    @router.get("/accounts")
    def accounts(request: Request, farm_id: UUID):

        return execute(
            request,
            farm_id,
            lambda db, ledger, farm: {
                "currency": "UGX",
                "items": [
                    {
                        "code": code,
                        "name": name,
                        "category": category,
                    }
                    for code, (name, category)
                    in sorted(CHART.items())
                ],
            },
            read=True,
        )

    @router.get("/journals")
    def journals(
        request: Request,
        farm_id: UUID,
        limit: int = Query(50, ge=1, le=200),
        offset: int = Query(0, ge=0, le=2147483647),
    ):

        def run(db, ledger, farm):

            keys = db.execute(
                """
                SELECT id
                FROM journal_entries
                WHERE farm=?
                ORDER BY day DESC, id DESC
                LIMIT ? OFFSET ?
                """,
                (farm, limit, offset),
            ).fetchall()

            total = db.execute(
                """
                SELECT COUNT(*)
                FROM journal_entries
                WHERE farm=?
                """,
                (farm,),
            ).fetchone()[0]

            return {
                "items": [
                    journal(db, farm, row[0])
                    for row in keys
                ],
                "limit": limit,
                "offset": offset,
                "total": total,
            }

        return execute(
            request, farm_id, run, read=True
        )

    @router.get("/journals/{journal_id}")
    def get_journal(
        request: Request,
        farm_id: UUID,
        journal_id: UUID,
    ):

        return execute(
            request,
            farm_id,
            lambda db, ledger, farm: journal(
                db, farm, str(journal_id)
            ),
            read=True,
        )

    @router.post("/journals", status_code=201)
    def post_journal(
        request: Request,
        farm_id: UUID,
        data: JournalInput,
    ):

        return execute(
            request,
            farm_id,
            lambda db, ledger, farm: {
                "id": ledger.post(
                    data.day,
                    data.source,
                    data.memo,
                    [
                        (line.code, line.amount_ugx)
                        for line in data.lines
                    ],
                )
            },
        )

    @router.post(
        "/journals/{journal_id}/reverse",
        status_code=201,
    )
    def reverse_journal(
        request: Request,
        farm_id: UUID,
        journal_id: UUID,
        data: ReversalInput,
    ):

        def run(db, ledger, farm):

            journal(db, farm, str(journal_id))

            return {
                "id": ledger.reverse(
                    str(journal_id),
                    data.day,
                    data.source,
                    data.reason,
                )
            }

        return execute(request, farm_id, run)

    @router.get("/trial-balance")
    def trial_balance(
        request: Request,
        farm_id: UUID,
        through: str = Query(...),
    ):

        def run(db, ledger, farm):

            cutoff = query_day(through)

            return {
                "currency": "UGX",
                "through": cutoff,
                **ledger.trial(cutoff),
            }

        return execute(
            request, farm_id, run, read=True
        )

    return router