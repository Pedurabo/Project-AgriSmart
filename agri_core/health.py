"""Descriptive animal health records; no automated diagnosis."""

from contextlib import contextmanager

from agri_core.breeding import iso_date
from agri_core.growth import GrowthRegistry
from agri_core.registry import new_id, required_text


MAX_INT = 2**63 - 1


def text(value, maximum=2000):
    value = required_text(value)
    if len(value) > maximum:
        raise ValueError("Text exceeds permitted length")
    return value


def integer(value, minimum=0):
    if type(value) is not int or not minimum <= value <= MAX_INT:
        raise ValueError("Invalid integer")
    return value


class HealthRegistry:

    def __init__(self, db):
        self.db = db

    @contextmanager
    def _write(self):
        if self.db.in_transaction:
            raise RuntimeError("Independent transaction required")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield

    def _animal(self, farm_id, livestock_id, active=True):
        row = self.db.execute(
            """SELECT * FROM livestock
               WHERE farm_id = ? AND id = ?""",
            (farm_id, livestock_id),
        ).fetchone()

        if row is None or (
            active and row["remaining_quantity"] == 0
        ):
            raise ValueError("Livestock unavailable")

        return row

    def _date(self, farm_id, livestock_id, value):
        value = iso_date(value)
        born = GrowthRegistry(self.db)._birth_date(
            farm_id, livestock_id
        )
        if born and value < born:
            raise ValueError("Health record precedes birth")
        return value

    def record_visit(
        self, farm_id, livestock_id, visit_date,
        professional, observations, cost_ugx=0,
    ):
        professional = text(professional, 200)
        observations = text(observations)
        cost_ugx = integer(cost_ugx)
        identifier = new_id()

        with self._write():
            self._animal(farm_id, livestock_id)
            visit_date = self._date(
                farm_id, livestock_id, visit_date
            )
            self.db.execute(
                """INSERT INTO veterinary_visits(
                    id, farm_id, livestock_id, visit_date,
                    professional, observations, cost_ugx
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (identifier, farm_id, livestock_id,
                 visit_date, professional, observations,
                 cost_ugx),
            )
        return identifier

    def record_observation(
        self, farm_id, livestock_id, observed_date,
        symptoms, recorded_by, affected_quantity=1,
    ):
        symptoms = text(symptoms)
        recorded_by = text(recorded_by, 200)
        affected_quantity = integer(affected_quantity, 1)
        identifier = new_id()

        with self._write():
            animal = self._animal(farm_id, livestock_id)
            observed_date = self._date(
                farm_id, livestock_id, observed_date
            )
            if affected_quantity > animal["remaining_quantity"]:
                raise ValueError("Affected quantity exceeds population")

            self.db.execute(
                """INSERT INTO health_observations(
                    id, farm_id, livestock_id, observed_date,
                    symptoms, affected_quantity, recorded_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (identifier, farm_id, livestock_id,
                 observed_date, symptoms,
                 affected_quantity, recorded_by),
            )
        return identifier

    def _latest_isolation(self, farm_id, livestock_id):
        return self.db.execute(
            """SELECT * FROM health_isolation_events
               WHERE farm_id = ? AND livestock_id = ?
               ORDER BY event_date DESC, rowid DESC LIMIT 1""",
            (farm_id, livestock_id),
        ).fetchone()

    def record_isolation(
        self, farm_id, livestock_id, event_date,
        action, reason,
    ):
        if action not in ("isolate", "release"):
            raise ValueError("Unsupported isolation action")

        reason = text(reason)
        identifier = new_id()

        with self._write():
            self._animal(farm_id, livestock_id)
            event_date = self._date(
                farm_id, livestock_id, event_date
            )
            latest = self._latest_isolation(
                farm_id, livestock_id
            )

            if latest and event_date < latest["event_date"]:
                raise ValueError("Isolation chronology violation")

            isolated = (
                latest is not None
                and latest["action"] == "isolate"
            )

            if (action == "isolate") == isolated:
                raise ValueError("Invalid isolation transition")

            self.db.execute(
                """INSERT INTO health_isolation_events(
                    id, farm_id, livestock_id,
                    event_date, action, reason
                ) VALUES (?, ?, ?, ?, ?, ?)""",
                (identifier, farm_id, livestock_id,
                 event_date, action, reason),
            )
        return identifier

    def isolation_status(self, farm_id, livestock_id):
        animal = self._animal(
            farm_id, livestock_id, active=False
        )
        latest = self._latest_isolation(
            farm_id, livestock_id
        )
        return {
            "isolated": bool(
                animal["remaining_quantity"] > 0
                and latest
                and latest["action"] == "isolate"
            ),
            "active_population": animal["remaining_quantity"],
            "last_event": dict(latest) if latest else None,
        }

    def document_mortality(
        self, farm_id, livestock_id, death_event_id,
        recorded_date, cause, confirmation_status,
        recorded_by, professional=None,
    ):
        cause = text(cause)
        recorded_by = text(recorded_by, 200)

        if confirmation_status not in (
            "unknown", "suspected", "confirmed"
        ):
            raise ValueError("Invalid confirmation status")

        if professional is not None:
            professional = text(professional, 200)

        if confirmation_status == "confirmed" and not professional:
            raise ValueError("Confirming professional required")

        identifier = new_id()

        with self._write():
            self._animal(
                farm_id, livestock_id, active=False
            )
            recorded_date = self._date(
                farm_id, livestock_id, recorded_date
            )

            event = self.db.execute(
                """SELECT * FROM livestock_events
                   WHERE id = ? AND livestock_id = ?
                     AND event_type = 'death'""",
                (death_event_id, livestock_id),
            ).fetchone()

            if event is None:
                raise ValueError("Death event unavailable")

            if recorded_date < event["created_at"][:10]:
                raise ValueError("Documentation precedes recorded death")

            self.db.execute(
                """INSERT INTO mortality_causes(
                    id, farm_id, livestock_id, death_event_id,
                    recorded_date, cause, confirmation_status,
                    recorded_by, professional
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (identifier, farm_id, livestock_id,
                 death_event_id, recorded_date, cause,
                 confirmation_status, recorded_by, professional),
            )
        return identifier

    def _history(self, farm_id, livestock_id, table, column):
        self._animal(farm_id, livestock_id, active=False)
        return [
            dict(row) for row in self.db.execute(
                f"""SELECT * FROM {table}
                    WHERE farm_id = ? AND livestock_id = ?
                    ORDER BY {column}, rowid""",
                (farm_id, livestock_id),
            )
        ]

    def visits(self, farm_id, livestock_id):
        return self._history(
            farm_id, livestock_id,
            "veterinary_visits", "visit_date"
        )

    def observations(self, farm_id, livestock_id):
        return self._history(
            farm_id, livestock_id,
            "health_observations", "observed_date"
        )

    def isolation_history(self, farm_id, livestock_id):
        return self._history(
            farm_id, livestock_id,
            "health_isolation_events", "event_date"
        )

    def mortality_history(self, farm_id, livestock_id):
        return self._history(
            farm_id, livestock_id,
            "mortality_causes", "recorded_date"
        )