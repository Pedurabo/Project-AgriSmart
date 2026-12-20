"""Farm-scoped breeding and reproduction domain."""

from datetime import date

from agri_core.registry import new_id, required_text


def iso_date(value):

    if not isinstance(value, str):
        raise ValueError("Calendar date required")

    parsed = date.fromisoformat(value)

    if parsed.isoformat() != value:
        raise ValueError("Use YYYY-MM-DD dates")

    return value


def quantity(value):

    if type(value) is not int:
        raise ValueError("Integer quantity required")

    if not 0 <= value <= 1000000:
        raise ValueError("Invalid quantity")

    return value


class BreedingRegistry:

    def __init__(self, db):
        self.db = db

    def _ensure_farm(self, farm_id):

        row = self.db.execute(
            "SELECT id FROM farms WHERE id = ?",
            (farm_id,),
        ).fetchone()

        if not row:
            raise ValueError("Farm not found")

    def _animal(self, farm_id, animal_id, sex):

        row = self.db.execute(
            """
            SELECT *
            FROM livestock
            WHERE id = ?
              AND farm_id = ?
              AND registration_type = 'individual'
              AND remaining_quantity = 1
              AND sex = ?
            """,
            (animal_id, farm_id, sex),
        ).fetchone()

        if not row:
            raise ValueError("Breeding animal unavailable")

        return row

    def _active(self, farm_id, pregnancy_id):

        row = self.db.execute(
            """
            SELECT p.*, l.species, l.housing_id
            FROM pregnancies p
            JOIN livestock l ON l.id = p.dam_id
            WHERE p.id = ?
              AND p.farm_id = ?
              AND l.farm_id = p.farm_id
              AND l.remaining_quantity = 1
              AND p.status = 'active'
            """,
            (pregnancy_id, farm_id),
        ).fetchone()

        if not row:
            raise ValueError("Active pregnancy unavailable")

        return row

    def register_pregnancy(
        self,
        farm_id,
        dam_id,
        breeding_date,
        expected_date=None,
        sire_id=None,
    ):

        breeding_date = iso_date(breeding_date)

        if expected_date is not None:

            expected_date = iso_date(expected_date)

            if expected_date < breeding_date:
                raise ValueError("Invalid expected delivery date")

        identifier = new_id()

        with self.db:

            self.db.execute("BEGIN IMMEDIATE")

            self._ensure_farm(farm_id)

            dam = self._animal(
                farm_id, dam_id, "female"
            )

            if sire_id is not None:

                sire = self._animal(
                    farm_id, sire_id, "male"
                )

                if sire["species"] != dam["species"]:
                    raise ValueError("Species mismatch")

            active = self.db.execute(
                """
                SELECT id
                FROM pregnancies
                WHERE dam_id = ?
                  AND status = 'active'
                """,
                (dam_id,),
            ).fetchone()

            if active:
                raise ValueError("Active pregnancy already exists")

            self.db.execute(
                """
                INSERT INTO pregnancies(
                    id,
                    farm_id,
                    dam_id,
                    sire_id,
                    breeding_date,
                    expected_date
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    identifier,
                    farm_id,
                    dam_id,
                    sire_id,
                    breeding_date,
                    expected_date,
                ),
            )

        return identifier

    def record_birth(
        self,
        farm_id,
        pregnancy_id,
        birth_date,
        live_quantity,
        stillborn_quantity=0,
        batch_code=None,
    ):

        birth_date = iso_date(birth_date)

        live_quantity = quantity(live_quantity)
        stillborn_quantity = quantity(stillborn_quantity)

        if live_quantity + stillborn_quantity == 0:
            raise ValueError("At least one offspring required")

        if live_quantity > 0:

            batch_code = required_text(batch_code)

            if len(batch_code) > 120:
                raise ValueError("Batch code too long")

        elif batch_code is not None:
            raise ValueError("No live offspring for batch")

        birth_id = new_id()
        offspring_id = None

        with self.db:

            self.db.execute("BEGIN IMMEDIATE")

            pregnancy = self._active(
                farm_id,
                pregnancy_id,
            )

            if birth_date < pregnancy["breeding_date"]:
                raise ValueError("Birth precedes breeding")

            if live_quantity > 0:

                offspring_id = new_id()

                self.db.execute(
                    """
                    INSERT INTO livestock(
                        id,
                        farm_id,
                        housing_id,
                        code,
                        species,
                        registration_type,
                        sex,
                        initial_quantity,
                        remaining_quantity
                    )
                    VALUES (
                        ?, ?, ?, ?, ?,
                        'batch', 'unknown', ?, ?
                    )
                    """,
                    (
                        offspring_id,
                        farm_id,
                        pregnancy["housing_id"],
                        batch_code,
                        pregnancy["species"],
                        live_quantity,
                        live_quantity,
                    ),
                )

                self.db.execute(
                    """
                    INSERT INTO livestock_events(
                        id,
                        livestock_id,
                        event_type,
                        quantity
                    )
                    VALUES (?, ?, 'registration', ?)
                    """,
                    (
                        new_id(),
                        offspring_id,
                        live_quantity,
                    ),
                )

            self.db.execute(
                """
                INSERT INTO births(
                    id,
                    pregnancy_id,
                    birth_date,
                    live_quantity,
                    stillborn_quantity,
                    offspring_batch_id
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    birth_id,
                    pregnancy_id,
                    birth_date,
                    live_quantity,
                    stillborn_quantity,
                    offspring_id,
                ),
            )

            cursor = self.db.execute(
                """
                UPDATE pregnancies
                SET status = 'delivered',
                    closure_date = ?,
                    closure_reason = 'birth'
                WHERE id = ?
                  AND farm_id = ?
                  AND status = 'active'
                """,
                (
                    birth_date,
                    pregnancy_id,
                    farm_id,
                ),
            )

            if cursor.rowcount != 1:
                raise ValueError("Pregnancy closure failed")

        return {
            "birth_id": birth_id,
            "offspring_batch_id": offspring_id,
            "live_quantity": live_quantity,
            "stillborn_quantity": stillborn_quantity,
        }

    def end_pregnancy(
        self,
        farm_id,
        pregnancy_id,
        closure_date,
    ):

        closure_date = iso_date(closure_date)

        with self.db:

            self.db.execute("BEGIN IMMEDIATE")

            pregnancy = self._active(
                farm_id, pregnancy_id
            )

            if closure_date < pregnancy["breeding_date"]:
                raise ValueError("Invalid closure date")

            self.db.execute(
                """
                UPDATE pregnancies
                SET status = 'ended',
                    closure_date = ?,
                    closure_reason = 'manual'
                WHERE id = ?
                  AND farm_id = ?
                  AND status = 'active'
                """,
                (closure_date, pregnancy_id, farm_id),
            )

    def list_pregnancies(self, farm_id):

        self._ensure_farm(farm_id)

        return [
            dict(row)
            for row in self.db.execute(
                """
                SELECT *
                FROM pregnancies
                WHERE farm_id = ?
                ORDER BY breeding_date, id
                """,
                (farm_id,),
            )
        ]

    def list_births(self, farm_id):

        self._ensure_farm(farm_id)

        return [
            dict(row)
            for row in self.db.execute(
                """
                SELECT b.*
                FROM births b
                JOIN pregnancies p
                  ON p.id = b.pregnancy_id
                WHERE p.farm_id = ?
                ORDER BY b.birth_date, b.id
                """,
                (farm_id,),
            )
        ]