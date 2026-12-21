"""Farm-scoped financial provenance queries."""

from agri_core.accounting import Ledger, text


class AccountingProvenance:
    def __init__(self, db, farm, actor, role):
        identity = Ledger(db, farm, actor, role)
        self.db = db
        self.farm = identity.f

    def get(self, journal_id):
        journal_id = text(journal_id)

        journal = self.db.execute(
            """
            SELECT id,reversal FROM journal_entries
            WHERE farm=? AND id=?
            """,
            (self.farm,journal_id),
        ).fetchone()

        if journal is None:
            raise ValueError("Unknown journal")

        original = journal["reversal"] or journal["id"]

        row = self.db.execute(
            """
            SELECT * FROM journal_provenance
            WHERE farm=? AND journal_id=?
            """,
            (self.farm,original),
        ).fetchone()

        if row is None:
            return None

        result = dict(row)
        result["requested_journal_id"] = journal_id
        result["inherited_from_reversal"] = (
            journal["reversal"] is not None
        )
        return result

    def list(self, limit=50, offset=0):
        if (
            type(limit) is not int
            or type(offset) is not int
            or not 1 <= limit <= 200
            or not 0 <= offset <= 2147483647
        ):
            raise ValueError("Invalid pagination")

        rows = self.db.execute(
            """
            SELECT p.*,
                r.id AS reversal_journal_id
            FROM journal_provenance p
            LEFT JOIN journal_entries r
              ON r.farm=p.farm
              AND r.reversal=p.journal_id
            WHERE p.farm=?
            ORDER BY p.recorded_at DESC,p.journal_id DESC
            LIMIT ? OFFSET ?
            """,
            (self.farm,limit,offset),
        ).fetchall()

        total = self.db.execute(
            """
            SELECT COUNT(*) FROM journal_provenance
            WHERE farm=?
            """,
            (self.farm,),
        ).fetchone()[0]

        return {
            "items": [dict(row) for row in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        }
