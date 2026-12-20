from uuid import uuid4


SPECIES = ("pig", "cattle", "goat")


def new_id():
    return str(uuid4())


def required_text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Non-empty text required")
    return value.strip()


def positive_quantity(value):
    if type(value) is not int or value <= 0:
        raise ValueError("Positive integer required")
    return value


class LivestockRegistry:

    def __init__(self, db):
        self.db = db

    def register_farm(self, name):

        identifier = new_id()

        with self.db:
            self.db.execute(
                "INSERT INTO farms(id, name) VALUES (?, ?)",
                (identifier, required_text(name)),
            )

        return identifier

    def register_housing(self, farm_id, name):

        identifier = new_id()

        with self.db:
            self.db.execute(
                """
                INSERT INTO housing(id, farm_id, name)
                VALUES (?, ?, ?)
                """,
                (identifier, farm_id, required_text(name)),
            )

        return identifier

    def register(
        self, farm_id, code, species,
        registration_type="individual",
        quantity=1, sex="unknown",
        housing_id=None
    ):

        identifier = new_id()
        quantity = positive_quantity(quantity)

        with self.db:

            self.db.execute(
                """
                INSERT INTO livestock(
                    id, farm_id, housing_id, code,
                    species, registration_type, sex,
                    initial_quantity, remaining_quantity
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    identifier,
                    farm_id,
                    housing_id,
                    required_text(code),
                    species,
                    registration_type,
                    sex,
                    quantity,
                    quantity,
                ),
            )

            self._event(
                identifier, "registration", quantity
            )

        return identifier

    def _event(self, livestock_id, event_type, quantity):

        self.db.execute(
            """
            INSERT INTO livestock_events(
                id, livestock_id, event_type, quantity
            )
            VALUES (?, ?, ?, ?)
            """,
            (new_id(), livestock_id, event_type, quantity),
        )

    def record_exit(
        self, farm_id, livestock_id, quantity, event_type
    ):

        quantity = positive_quantity(quantity)

        if event_type not in ("sale", "death"):
            raise ValueError("Unsupported event")

        with self.db:

            cursor = self.db.execute(
                """
                UPDATE livestock
                SET remaining_quantity =
                    remaining_quantity - ?
                WHERE id = ?
                  AND farm_id = ?
                  AND remaining_quantity >= ?
                """,
                (
                    quantity, livestock_id,
                    farm_id, quantity
                ),
            )

            if cursor.rowcount != 1:
                raise ValueError(
                    "Livestock unavailable or insufficient quantity"
                )

            self._event(
                livestock_id, event_type, quantity
            )

    def population(self, farm_id):

        if not self.db.execute(
            "SELECT id FROM farms WHERE id = ?",
            (farm_id,),
        ).fetchone():
            raise ValueError("Farm not found")

        result = dict.fromkeys(SPECIES, 0)

        rows = self.db.execute(
            """
            SELECT species,
                   SUM(remaining_quantity) AS quantity
            FROM livestock
            WHERE farm_id = ?
            GROUP BY species
            """,
            (farm_id,),
        )

        for row in rows:
            result[row["species"]] = row["quantity"]

        result["total"] = sum(result.values())

        return result

    def list_livestock(self, farm_id):

        return [
            dict(row)
            for row in self.db.execute(
                """
                SELECT *
                FROM livestock
                WHERE farm_id = ?
                ORDER BY code
                """,
                (farm_id,),
            )
        ]

    def history(self, farm_id, livestock_id):

        return [
            dict(row)
            for row in self.db.execute(
                """
                SELECT e.*
                FROM livestock_events e
                JOIN livestock l
                  ON l.id = e.livestock_id
                WHERE l.farm_id = ?
                  AND l.id = ?
                ORDER BY e.rowid
                """,
                (farm_id, livestock_id),
            )
        ]