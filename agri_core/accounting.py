"""Farm-scoped double-entry journal.

Integer UGX amounts only.
Positive amounts are debits.
Negative amounts are credits.

The application must provide trusted identity and role data.
"""

from datetime import date
from uuid import uuid4


CHART = {
    '1000': ('Cash on hand', 'Asset'),
    '1010': ('Mobile money', 'Asset'),
    '1020': ('Bank account', 'Asset'),
    '1100': ('Customer receivables', 'Asset'),
    '1200': ('Feed inventory', 'Asset'),
    '1210': ('Medication inventory', 'Asset'),
    '1300': ('Livestock carrying value', 'Asset'),
    '1400': ('Equipment', 'Asset'),
    '1410': ('Buildings and improvements', 'Asset'),
    '1490': ('Accumulated depreciation', 'Contra asset'),
    '2000': ('Supplier payables', 'Liability'),
    '2100': ('Loans payable', 'Liability'),
    '2200': ('Other outstanding obligations', 'Liability'),
    '3000': ('Owner capital', 'Equity'),
    '3100': ('Owner drawings', 'Contra equity'),
    '3200': ('Retained earnings', 'Equity'),
    '4000': ('Livestock sales', 'Revenue'),
    '4100': ('Farm product sales', 'Revenue'),
    '4200': ('Other operating income', 'Revenue'),
    '5000': ('Feed consumption', 'Expense'),
    '5010': ('Medication consumption', 'Expense'),
    '5020': ('Veterinary services', 'Expense'),
    '5030': ('Labour', 'Expense'),
    '5040': ('Transport', 'Expense'),
    '5050': ('Utilities', 'Expense'),
    '5060': ('Repairs and maintenance', 'Expense'),
    '5070': ('Inventory losses', 'Expense'),
    '5080': ('Depreciation', 'Expense'),
    '5090': ('Livestock carrying cost on disposal', 'Expense'),
    '5100': ('Other operating expenses', 'Expense'),
}


def day(value):

    if (
        type(value) is not str
        or date.fromisoformat(value).isoformat() != value
    ):
        raise ValueError("Expected YYYY-MM-DD")

    return value


def text(value):

    if (
        type(value) is not str
        or not value.strip()
        or len(value) > 500
    ):
        raise ValueError("Invalid reference")

    return value.strip()


class Ledger:

    def __init__(self, db, farm, actor, role):

        if role != "owner":
            raise PermissionError("Owner required")

        self.db = db
        self.f = text(farm)
        self.actor = text(actor)

        if not db.execute(
            "SELECT 1 FROM farms WHERE id=?",
            (self.f,),
        ).fetchone():

            raise ValueError("Unknown farm")

    def post(
        self,
        when,
        source,
        memo,
        lines,
        *,
        reversal=None,
        provenance=None,
    ):

        db = self.db
        farm = self.f

        if (
            db.in_transaction
            or not db.execute(
                "PRAGMA foreign_keys"
            ).fetchone()[0]
        ):

            raise RuntimeError(
                "Independent connection with foreign keys required"
            )

        when = day(when)
        source = text(source)
        memo = text(memo)

        if provenance is not None:
            if reversal is not None:
                raise ValueError("Reversal inherits provenance")
            if type(provenance) is not tuple or len(provenance) != 2:
                raise ValueError("Invalid structured provenance")
            source_type, source_id = map(text, provenance)
            from agri_core.provenance_schema import SOURCE_QUERIES
            if source_type not in SOURCE_QUERIES:
                raise ValueError("Unknown operational source type")

        identifier = str(uuid4())

        with db:

            db.execute("BEGIN IMMEDIATE")

            if reversal is not None:

                if lines is not None:
                    raise ValueError(
                        "Reversal lines are derived"
                    )

                reversal = text(reversal)

                lines = [
                    (row[0], -row[1])
                    for row in db.execute(
                        """
                        SELECT code, amount
                        FROM journal_lines
                        WHERE farm=?
                        AND entry=?
                        """,
                        (farm, reversal),
                    )
                ]

            rows = list(lines)

            if (
                len(rows) < 2
                or len({
                    code for code, value in rows
                }) != len(rows)
            ):

                raise ValueError(
                    "Distinct account lines required"
                )

            if any(
                code not in CHART
                or type(value) is not int
                or not value
                for code, value in rows
            ):

                raise ValueError(
                    "Invalid account or amount"
                )

            if (
                sum(value for code, value in rows) != 0
                or sum(
                    value
                    for code, value in rows
                    if value > 0
                ) >= 2**63
            ):

                raise ValueError(
                    "Unbalanced or excessive journal"
                )

            db.executemany(
                """
                INSERT INTO financial_accounts
                SELECT ?, ?, ?, ?
                WHERE NOT EXISTS(
                    SELECT 1 FROM financial_accounts
                    WHERE farm=? AND code=?
                )
                """,
                [
                    (
                        farm,
                        code,
                        *info,
                        farm,
                        code,
                    )
                    for code, info in CHART.items()
                ],
            )

            db.executemany(
                """
                INSERT INTO journal_lines
                VALUES (?, ?, ?, ?)
                """,
                [
                    (farm, identifier, code, value)
                    for code, value in rows
                ],
            )

            if provenance is not None:
                db.execute(
                    """
                    INSERT INTO journal_provenance(
                        farm,journal_id,source_type,
                        source_id,recorded_by
                    ) VALUES (?,?,?,?,?)
                    """,
                    (
                        farm, identifier, source_type,
                        source_id, self.actor,
                    ),
                )

            db.execute(
                """
                INSERT INTO journal_entries
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    farm,
                    identifier,
                    when,
                    source,
                    memo,
                    self.actor,
                    reversal,
                ),
            )

        return identifier

    def reverse(
        self,
        key,
        when,
        source,
        reason,
    ):

        return self.post(
            when,
            source,
            reason,
            None,
            reversal=text(key),
        )

    def trial(self, through):

        balances = dict.fromkeys(CHART, 0)

        for code, amount in self.db.execute(
            """
            SELECT l.code, l.amount
            FROM journal_lines l
            JOIN journal_entries e
                ON e.farm=l.farm
                AND e.id=l.entry
            WHERE e.farm=?
            AND e.day<=?
            """,
            (self.f, day(through)),
        ):

            balances[code] += amount

        debit = sum(
            value
            for value in balances.values()
            if value > 0
        )

        credit = -sum(
            value
            for value in balances.values()
            if value < 0
        )

        if debit != credit:
            raise RuntimeError("Ledger imbalance")

        return {
            "debit_ugx": debit,
            "credit_ugx": credit,
            "balances": balances,
        }
