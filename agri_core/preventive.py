"""Recorded preventive care plans, not clinical recommendations."""

from agri_core.health import HealthRegistry, text
from agri_core.medicine import MedicineRegistry, canonical_date
from agri_core.registry import new_id


CATEGORIES = frozenset({
    "vaccination",
    "deworming",
    "veterinary_followup",
    "health_check",
})

MEDICATION_CATEGORIES = frozenset({
    "vaccination",
    "deworming",
})


class PreventiveRegistry(MedicineRegistry):

    def _plan(self, farm_id, plan_id):
        row = self.db.execute(
            """SELECT * FROM preventive_plans
               WHERE farm_id=? AND id=?""",
            (farm_id, plan_id),
        ).fetchone()

        if row is None:
            raise ValueError("Preventive plan unavailable")

        return row

    def register_plan(
        self, farm_id, code, category, title,
        planned_date, due_date, professional,
        instructions, livestock_id=None,
    ):
        code = text(code, 100).upper()
        title = text(title, 200)
        professional = text(professional, 200)
        instructions = text(instructions)

        planned_date = canonical_date(planned_date)
        due_date = canonical_date(due_date)

        if not isinstance(category, str) or category not in CATEGORIES:
            raise ValueError("Unsupported preventive category")

        if due_date < planned_date:
            raise ValueError("Due date precedes plan")

        if category in MEDICATION_CATEGORIES and livestock_id is None:
            raise ValueError("Livestock identity required")

        identifier = new_id()

        with self._write():
            self._farm(farm_id)

            if livestock_id is not None:
                health = HealthRegistry(self.db)
                health._animal(farm_id, livestock_id)
                health._date(farm_id, livestock_id, planned_date)

            self.db.execute(
                """INSERT INTO preventive_plans(
                    id, farm_id, livestock_id, code,
                    category, title, planned_date,
                    due_date, professional, instructions
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    identifier, farm_id, livestock_id,
                    code, category, title, planned_date,
                    due_date, professional, instructions,
                ),
            )

        return identifier

    def history(self, farm_id, plan_id):
        self._plan(farm_id, plan_id)

        return [
            dict(row) for row in self.db.execute(
                """SELECT * FROM preventive_events
                   WHERE farm_id=? AND plan_id=?
                   ORDER BY event_date, rowid""",
                (farm_id, plan_id),
            )
        ]

    def state(self, farm_id, plan_id):
        plan = dict(self._plan(farm_id, plan_id))
        events = self.history(farm_id, plan_id)

        plan["original_due_date"] = plan["due_date"]
        plan["current_due_date"] = plan["due_date"]
        plan["current_professional"] = plan["professional"]
        plan["status"] = "scheduled"
        plan["last_event_date"] = plan["planned_date"]
        plan["completed_date"] = None
        plan["cancelled_date"] = None

        for event in events:
            plan["last_event_date"] = event["event_date"]

            if event["action"] == "reschedule":
                plan["current_due_date"] = event["new_due_date"]
                plan["current_professional"] = event["professional"]

            elif event["action"] == "complete":
                plan["status"] = "completed"
                plan["completed_date"] = event["event_date"]

            elif event["action"] == "cancel":
                plan["status"] = "cancelled"
                plan["cancelled_date"] = event["event_date"]

        plan["active_population"] = None

        if plan["livestock_id"] is not None:
            animal = HealthRegistry(self.db)._animal(
                farm_id, plan["livestock_id"], active=False
            )

            plan["active_population"] = animal["remaining_quantity"]

            if (
                plan["status"] == "scheduled"
                and plan["active_population"] == 0
            ):
                plan["status"] = "inactive_livestock"

        return plan

    def list_plans(self, farm_id, livestock_id=None):
        self._farm(farm_id)

        sql = """SELECT id FROM preventive_plans
                 WHERE farm_id=?"""

        params = [farm_id]

        if livestock_id is not None:
            HealthRegistry(self.db)._animal(
                farm_id, livestock_id, active=False
            )

            sql += " AND livestock_id=?"
            params.append(livestock_id)

        rows = self.db.execute(sql, params).fetchall()

        plans = [
            self.state(farm_id, row["id"])
            for row in rows
        ]

        return sorted(
            plans,
            key=lambda p: (p["current_due_date"], p["code"]),
        )

    def _event(
        self, farm_id, plan_id, code, event_date,
        action, recorded_by, notes,
        new_due_date=None, professional=None,
        administration_id=None,
    ):
        code = text(code, 100).upper()
        event_date = canonical_date(event_date)
        recorded_by = text(recorded_by, 200)
        notes = text(notes)

        if action not in {"reschedule", "complete", "cancel"}:
            raise ValueError("Unsupported preventive action")

        if action == "reschedule":
            new_due_date = canonical_date(new_due_date)
            professional = text(professional, 200)

            if new_due_date < event_date:
                raise ValueError("New due date precedes rescheduling")

        elif new_due_date is not None:
            raise ValueError("Unexpected new due date")

        if administration_id is not None and action != "complete":
            raise ValueError("Unexpected administration reference")

        identifier = new_id()

        with self._write():
            plan = self.state(farm_id, plan_id)

            if plan["status"] in {"completed", "cancelled"}:
                raise ValueError("Preventive plan closed")

            if (
                plan["status"] == "inactive_livestock"
                and action != "cancel"
            ):
                raise ValueError("Livestock inactive")

            if event_date < plan["last_event_date"]:
                raise ValueError("Preventive event chronology")

            if action == "complete":
                if (
                    plan["category"] in MEDICATION_CATEGORIES
                    and administration_id is None
                ):
                    raise ValueError("Administration reference required")

                if administration_id is not None:
                    row = self.db.execute(
                        """SELECT a.*, t.livestock_id
                           FROM medication_administrations a
                           JOIN treatments t
                             ON t.farm_id=a.farm_id
                            AND t.id=a.treatment_id
                           WHERE a.farm_id=? AND a.id=?""",
                        (farm_id, administration_id),
                    ).fetchone()

                    if row is None:
                        raise ValueError("Administration unavailable")

                    if row["livestock_id"] != plan["livestock_id"]:
                        raise ValueError("Administration livestock mismatch")

                    if row["administered_date"] != event_date:
                        raise ValueError("Administration date mismatch")

            self.db.execute(
                """INSERT INTO preventive_events(
                    id, farm_id, plan_id, code,
                    event_date, action, new_due_date,
                    recorded_by, professional, notes,
                    administration_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    identifier, farm_id, plan_id, code,
                    event_date, action, new_due_date,
                    recorded_by, professional, notes,
                    administration_id,
                ),
            )

        return identifier

    def reschedule(
        self, farm_id, plan_id, code, event_date,
        new_due_date, professional, recorded_by, reason,
    ):
        return self._event(
            farm_id, plan_id, code, event_date,
            "reschedule", recorded_by, reason,
            new_due_date=new_due_date,
            professional=professional,
        )

    def complete(
        self, farm_id, plan_id, code, event_date,
        recorded_by, notes, administration_id=None,
    ):
        return self._event(
            farm_id, plan_id, code, event_date,
            "complete", recorded_by, notes,
            administration_id=administration_id,
        )

    def cancel(
        self, farm_id, plan_id, code, event_date,
        recorded_by, reason,
    ):
        return self._event(
            farm_id, plan_id, code, event_date,
            "cancel", recorded_by, reason,
        )