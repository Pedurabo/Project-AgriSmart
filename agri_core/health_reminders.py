"""Read-only, descriptive farm health reminders."""

from datetime import date, timedelta

from agri_core.health import integer
from agri_core.medicine import MedicineRegistry, canonical_date
from agri_core.preventive import PreventiveRegistry
from agri_core.treatment import TreatmentRegistry


class HealthReminderEngine:

    def __init__(self, db):
        self.db = db

    @staticmethod
    def _window(value):
        value = integer(value)
        if value > 365:
            raise ValueError("Reminder window exceeds 365 days")
        return value

    @staticmethod
    def _shift(value, days):
        try:
            return (
                date.fromisoformat(value) + timedelta(days=days)
            ).isoformat()
        except OverflowError:
            raise ValueError("Reminder date outside range") from None

    @staticmethod
    def _alert(category, status, source_id, event_date, **details):
        return {
            "alert_id": f"{category}:{source_id}",
            "category": category,
            "status": status,
            "source_id": source_id,
            "event_date": event_date,
            **details,
        }

    def report(
        self, farm_id, as_of_date,
        horizon_days=30, observation_days=7,
    ):
        as_of_date = canonical_date(as_of_date)
        horizon_days = self._window(horizon_days)
        observation_days = self._window(observation_days)

        cutoff = self._shift(as_of_date, horizon_days)
        observation_start = self._shift(
            as_of_date, -observation_days
        )

        # Own the read transaction only when necessary.
        owns_transaction = not self.db.in_transaction

        if owns_transaction:
            self.db.execute("BEGIN")

        try:
            return self._report(
                farm_id, as_of_date, horizon_days,
                observation_days, cutoff, observation_start
            )
        finally:
            if owns_transaction:
                self.db.rollback()

    def _report(
        self, farm_id, as_of_date, horizon_days,
        observation_days, cutoff, observation_start,
    ):
        medicine = MedicineRegistry(self.db)
        medicine._farm(farm_id)

        animals = {
            row["id"]: dict(row)
            for row in self.db.execute(
                """SELECT id, code, species, remaining_quantity
                   FROM livestock WHERE farm_id=?""",
                (farm_id,),
            )
        }

        alerts = []

        alerts.extend(self._preventive(
            farm_id, as_of_date, cutoff, animals
        ))

        alerts.extend(self._expiry(
            farm_id, as_of_date, horizon_days
        ))

        alerts.extend(self._withdrawal(
            farm_id, as_of_date, animals
        ))

        alerts.extend(self._isolation(
            farm_id, as_of_date, animals
        ))

        alerts.extend(self._observations(
            farm_id, as_of_date, observation_start, animals
        ))

        alerts.sort(key=lambda item: (
            item["event_date"],
            item["category"],
            item["alert_id"],
        ))

        counts = {}

        for item in alerts:
            status = item["status"]
            counts[status] = counts.get(status, 0) + 1

        return {
            "farm_id": farm_id,
            "as_of_date": as_of_date,
            "horizon_days": horizon_days,
            "observation_days": observation_days,
            "population_basis": "current_recorded_population",
            "historical_population_reconstructed": False,
            "clinical_assessment": False,
            "food_safety_clearance": False,
            "notification_delivery": False,
            "total_alerts": len(alerts),
            "status_counts": counts,
            "alerts": alerts,
        }

    def _preventive(
        self, farm_id, as_of_date, cutoff, animals,
    ):
        registry = PreventiveRegistry(self.db)

        plans = self.db.execute(
            """SELECT * FROM preventive_plans
               WHERE farm_id=? AND planned_date<=?
               ORDER BY planned_date, rowid""",
            (farm_id, as_of_date),
        ).fetchall()

        result = []

        for plan in plans:
            livestock_id = plan["livestock_id"]

            if livestock_id is not None:
                animal = animals.get(livestock_id)
                if not animal or animal["remaining_quantity"] == 0:
                    continue

            due = plan["due_date"]
            professional = plan["professional"]
            terminal = False

            for event in registry.history(farm_id, plan["id"]):
                if event["event_date"] > as_of_date:
                    break

                if event["action"] == "reschedule":
                    due = event["new_due_date"]
                    professional = event["professional"]
                elif event["action"] in ("complete", "cancel"):
                    terminal = True
                    break

            if terminal or due > cutoff:
                continue

            if due < as_of_date:
                status = "overdue"
            elif due == as_of_date:
                status = "due"
            else:
                status = "upcoming"

            result.append(self._alert(
                "preventive", status, plan["id"], due,
                livestock_id=livestock_id,
                care_category=plan["category"],
                title=plan["title"],
                professional=professional,
                instructions=plan["instructions"],
                days_until_due=(
                    date.fromisoformat(due)
                    - date.fromisoformat(as_of_date)
                ).days,
            ))

        return result

    def _expiry(self, farm_id, as_of_date, horizon_days):
        registry = MedicineRegistry(self.db)

        return [
            self._alert(
                "medication_expiry",
                row["expiry_status"],
                row["id"],
                row["expiry_date"],
                medicine_id=row["medicine_id"],
                medicine_name=row["medicine_name"],
                batch_number=row["batch_number"],
                remaining_quantity=row["remaining_quantity"],
                remaining_value_ugx=row["remaining_value_ugx"],
                unit=row["unit"],
            )
            for row in registry.expiry_report(
                farm_id, as_of_date, horizon_days
            )
        ]

    def _withdrawal(self, farm_id, as_of_date, animals):
        registry = TreatmentRegistry(self.db)
        result = []

        # Keep withdrawal records visible even after livestock exit.
        # Exit does not establish product safety.
        for livestock_id, animal in animals.items():
            records = registry.withdrawal_records(
                farm_id, livestock_id
            )

            for row in records:
                if row["administered_date"] > as_of_date:
                    continue

                # V010 has no explicit product-applicability field.
                # Retain every recorded product field without inference.
                for product in ("meat", "milk", "egg"):
                    until = row[product + "_withdrawal_until"]

                    if until is None:
                        status = "withdrawal_unknown"
                    elif until >= as_of_date:
                        status = "withdrawal_recorded_active"
                    else:
                        status = "withdrawal_date_elapsed_review"

                    alert = self._alert(
                        "withdrawal", status,
                        row["id"], row["administered_date"],
                        livestock_id=livestock_id,
                        medicine_id=row["medicine_id"],
                        professional=row["professional"],
                        product=product,
                        withdrawal_until=until,
                        instructions=row["withdrawal_instructions"],
                        current_population=animal["remaining_quantity"],
                        applicability_verified=False,
                        food_safety_clearance=False,
                    )

                    alert["alert_id"] += ":" + product
                    result.append(alert)

        return result

    def _isolation(self, farm_id, as_of_date, animals):
        result = []

        for livestock_id, animal in animals.items():
            if animal["remaining_quantity"] == 0:
                continue

            row = self.db.execute(
                """SELECT * FROM health_isolation_events
                   WHERE farm_id=? AND livestock_id=?
                     AND event_date<=?
                   ORDER BY event_date DESC, rowid DESC
                   LIMIT 1""",
                (farm_id, livestock_id, as_of_date),
            ).fetchone()

            if row is None or row["action"] != "isolate":
                continue

            result.append(self._alert(
                "isolation", "isolation_recorded",
                row["id"], row["event_date"],
                livestock_id=livestock_id,
                livestock_code=animal["code"],
                reason=row["reason"],
                current_population=animal["remaining_quantity"],
            ))

        return result

    def _observations(
        self, farm_id, as_of_date, observation_start, animals,
    ):
        rows = self.db.execute(
            """SELECT * FROM health_observations
               WHERE farm_id=?
                 AND observed_date BETWEEN ? AND ?
               ORDER BY observed_date, rowid""",
            (farm_id, observation_start, as_of_date),
        )

        result = []

        for row in rows:
            animal = animals.get(row["livestock_id"])

            if not animal or animal["remaining_quantity"] == 0:
                continue

            result.append(self._alert(
                "health_observation", "observation_review",
                row["id"], row["observed_date"],
                livestock_id=row["livestock_id"],
                symptoms=row["symptoms"],
                recorded_by=row["recorded_by"],
                recorded_affected_quantity=row["affected_quantity"],
                current_population=animal["remaining_quantity"],
                resolution_known=False,
                diagnosis=None,
            ))

        return result
