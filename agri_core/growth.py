"""Growth and offspring lifecycle domain."""

from datetime import date

from agri_core.breeding import iso_date
from agri_core.registry import new_id, required_text


def positive_int(value, maximum):

    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError("Invalid integer quantity")

    return value


class GrowthRegistry:

    def __init__(self, db):
        self.db = db

    def _stock(self, farm_id, livestock_id, active=True):

        row = self.db.execute(
            """
            SELECT * FROM livestock
            WHERE farm_id = ? AND id = ?
            """,
            (farm_id, livestock_id),
        ).fetchone()

        if not row or (active and row["remaining_quantity"] < 1):
            raise ValueError("Livestock unavailable")

        return row

    def _birth_date(self, farm_id, livestock_id):

        self._stock(farm_id, livestock_id, active=False)

        row = self.db.execute(
            """
            SELECT b.birth_date
            FROM births b
            JOIN pregnancies p ON p.id = b.pregnancy_id
            WHERE p.farm_id = ?
              AND b.offspring_batch_id = ?
            """,
            (farm_id, livestock_id),
        ).fetchone()

        if row:
            return row["birth_date"]

        transfer = self.db.execute(
            """
            SELECT source_batch_id FROM livestock_transfers
            WHERE farm_id = ? AND individual_id = ?
            """,
            (farm_id, livestock_id),
        ).fetchone()

        if transfer:

            return self._birth_date(
                farm_id, transfer["source_batch_id"]
            )

        return None

    def _check_date(self, farm_id, livestock_id, value):

        value = iso_date(value)
        born = self._birth_date(farm_id, livestock_id)

        if born and value < born:
            raise ValueError("Record precedes birth")

        return value

    def age_days(self, farm_id, livestock_id, as_of):

        as_of = self._check_date(
            farm_id, livestock_id, as_of
        )

        born = self._birth_date(farm_id, livestock_id)

        if born is None:
            return None

        return (
            date.fromisoformat(as_of)
            - date.fromisoformat(born)
        ).days

    def weaning_status(self, farm_id, livestock_id):

        self._stock(farm_id, livestock_id, active=False)

        row = self.db.execute(
            """
            SELECT weaning_date FROM weaning_records
            WHERE farm_id = ? AND livestock_id = ?
            """,
            (farm_id, livestock_id),
        ).fetchone()

        if row:

            return {
                "weaned": True,
                "weaning_date": row["weaning_date"],
                "inherited": False,
            }

        row = self.db.execute(
            """
            SELECT w.weaning_date
            FROM livestock_transfers t
            JOIN weaning_records w
              ON w.livestock_id = t.source_batch_id
             AND w.farm_id = t.farm_id
            WHERE t.farm_id = ?
              AND t.individual_id = ?
              AND w.weaning_date <= t.transfer_date
            """,
            (farm_id, livestock_id),
        ).fetchone()

        return {
            "weaned": row is not None,
            "weaning_date": row["weaning_date"] if row else None,
            "inherited": row is not None,
        }

    def record_weaning(
        self, farm_id, livestock_id, weaning_date
    ):

        identifier = new_id()

        with self.db:

            self.db.execute("BEGIN IMMEDIATE")

            stock = self._stock(farm_id, livestock_id)

            weaning_date = self._check_date(
                farm_id, livestock_id, weaning_date
            )

            if self.weaning_status(
                farm_id, livestock_id
            )["weaned"]:

                raise ValueError("Already weaned")

            self.db.execute(
                """
                INSERT INTO weaning_records(
                    id, farm_id, livestock_id,
                    weaning_date, quantity
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    identifier, farm_id, livestock_id,
                    weaning_date, stock["remaining_quantity"],
                ),
            )

        return identifier

    def record_weight(
        self,
        farm_id,
        livestock_id,
        measured_date,
        average_weight_grams,
        sample_quantity=1,
    ):

        weight = positive_int(average_weight_grams, 10000000)
        sample = positive_int(sample_quantity, 1000000)
        identifier = new_id()

        with self.db:

            self.db.execute("BEGIN IMMEDIATE")

            stock = self._stock(farm_id, livestock_id)

            measured_date = self._check_date(
                farm_id, livestock_id, measured_date
            )

            if sample > stock["remaining_quantity"]:
                raise ValueError("Sample exceeds population")

            self.db.execute(
                """
                INSERT INTO weight_records(
                    id, farm_id, livestock_id, measured_date,
                    average_weight_grams, sample_quantity
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    identifier, farm_id, livestock_id,
                    measured_date, weight, sample,
                ),
            )

        return identifier

    def weight_history(self, farm_id, livestock_id):

        self._stock(farm_id, livestock_id, active=False)

        return [
            dict(row)
            for row in self.db.execute(
                """
                SELECT * FROM weight_records
                WHERE farm_id = ? AND livestock_id = ?
                ORDER BY measured_date, rowid
                """,
                (farm_id, livestock_id),
            )
        ]

    def transfer_one(
        self, farm_id, source_batch_id,
        individual_code, transfer_date, sex="unknown"
    ):

        code = required_text(individual_code)

        if len(code) > 120:
            raise ValueError("Code too long")

        if sex not in ("male", "female", "unknown"):
            raise ValueError("Invalid individual sex")

        identifier = new_id()

        with self.db:

            self.db.execute("BEGIN IMMEDIATE")

            stock = self._stock(farm_id, source_batch_id)

            if stock["registration_type"] != "batch":
                raise ValueError("Source must be a batch")

            if stock["sex"] in ("male", "female"):

                if sex == "unknown":
                    sex = stock["sex"]

                elif sex != stock["sex"]:
                    raise ValueError("Source sex mismatch")

            transfer_date = self._check_date(
                farm_id, source_batch_id, transfer_date
            )

            cursor = self.db.execute(
                """
                UPDATE livestock
                SET remaining_quantity = remaining_quantity - 1
                WHERE farm_id = ? AND id = ?
                  AND remaining_quantity > 0
                  AND registration_type = 'batch'
                """,
                (farm_id, source_batch_id),
            )

            if cursor.rowcount != 1:
                raise ValueError("Source batch unavailable")

            self.db.execute(
                """
                INSERT INTO livestock(
                    id, farm_id, housing_id, code, species,
                    registration_type, sex,
                    initial_quantity, remaining_quantity
                )
                VALUES (?, ?, ?, ?, ?, 'individual', ?, 1, 1)
                """,
                (
                    identifier, farm_id, stock["housing_id"],
                    code, stock["species"], sex,
                ),
            )

            self.db.execute(
                """
                INSERT INTO livestock_events(
                    id, livestock_id, event_type, quantity
                )
                VALUES (?, ?, 'registration', 1)
                """,
                (new_id(), identifier),
            )

            self.db.execute(
                """
                INSERT INTO livestock_transfers(
                    id, farm_id, source_batch_id,
                    individual_id, transfer_date
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    new_id(), farm_id, source_batch_id,
                    identifier, transfer_date,
                ),
            )

        return identifier

    def transfer_history(self, farm_id, source_batch_id):

        self._stock(farm_id, source_batch_id, active=False)

        return [
            dict(row)
            for row in self.db.execute(
                """
                SELECT * FROM livestock_transfers
                WHERE farm_id = ? AND source_batch_id = ?
                ORDER BY transfer_date, rowid
                """,
                (farm_id, source_batch_id),
            )
        ]

    def record_market_readiness(
        self, farm_id, livestock_id,
        assessed_date, ready, notes=""
    ):

        if type(ready) is not bool:
            raise ValueError("Boolean readiness required")

        if not isinstance(notes, str) or len(notes) > 1000:
            raise ValueError("Invalid notes")

        identifier = new_id()

        with self.db:

            self.db.execute("BEGIN IMMEDIATE")

            self._stock(farm_id, livestock_id)

            assessed_date = self._check_date(
                farm_id, livestock_id, assessed_date
            )

            self.db.execute(
                """
                INSERT INTO market_readiness(
                    id, farm_id, livestock_id,
                    assessed_date, ready, notes
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    identifier, farm_id, livestock_id,
                    assessed_date, int(ready), notes.strip(),
                ),
            )

        return identifier

    def market_status(self, farm_id, livestock_id):

        stock = self._stock(
            farm_id, livestock_id, active=False
        )

        row = self.db.execute(
            """
            SELECT * FROM market_readiness
            WHERE farm_id = ? AND livestock_id = ?
            ORDER BY assessed_date DESC, rowid DESC
            LIMIT 1
            """,
            (farm_id, livestock_id),
        ).fetchone()

        if row is None or stock["remaining_quantity"] == 0:
            return {"ready": False, "assessment": None}

        return {"ready": bool(row["ready"]), "assessment": dict(row)}