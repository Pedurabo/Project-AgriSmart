"""Recorded veterinary instructions and medication consumption."""

from agri_core.health import HealthRegistry, integer, text
from agri_core.medicine import MedicineRegistry, canonical_date
from agri_core.registry import new_id


class TreatmentRegistry(MedicineRegistry):

    def _treatment(self, farm_id, treatment_id):
        row = self.db.execute(
            """SELECT * FROM treatments
               WHERE farm_id=? AND id=?""",
            (farm_id, treatment_id),
        ).fetchone()

        if row is None:
            raise ValueError("Treatment unavailable")

        return row

    def _receipt(self, farm_id, receipt_id):
        row = self.db.execute(
            """SELECT * FROM medicine_receipts
               WHERE farm_id=? AND id=?""",
            (farm_id, receipt_id),
        ).fetchone()

        if row is None:
            raise ValueError("Medication receipt unavailable")

        return row

    def register_treatment(
        self, farm_id, livestock_id, medicine_id,
        code, treatment_date, professional,
        instructions, reason,
    ):
        code = text(code, 100).upper()
        treatment_date = canonical_date(treatment_date)
        professional = text(professional, 200)
        instructions = text(instructions)
        reason = text(reason)

        identifier = new_id()

        with self._write():
            health = HealthRegistry(self.db)

            health._animal(farm_id, livestock_id)
            health._date(farm_id, livestock_id, treatment_date)

            self._medicine(farm_id, medicine_id)

            self.db.execute(
                """INSERT INTO treatments(
                    id, farm_id, livestock_id, medicine_id,
                    code, treatment_date, professional,
                    instructions, reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    identifier, farm_id, livestock_id,
                    medicine_id, code, treatment_date,
                    professional, instructions, reason,
                ),
            )

        return identifier

    def administer(
        self, farm_id, treatment_id, receipt_id,
        code, administered_date, quantity,
        affected_quantity, administered_by,
        withdrawal_instructions,
        meat_withdrawal_until=None,
        milk_withdrawal_until=None,
        egg_withdrawal_until=None,
    ):
        code = text(code, 100).upper()
        administered_date = canonical_date(administered_date)
        quantity = integer(quantity, 1)
        affected_quantity = integer(affected_quantity, 1)
        administered_by = text(administered_by, 200)
        withdrawal_instructions = text(withdrawal_instructions)

        restrictions = []

        for value in (
            meat_withdrawal_until,
            milk_withdrawal_until,
            egg_withdrawal_until,
        ):
            if value is not None:
                value = canonical_date(value)

                if value < administered_date:
                    raise ValueError(
                        "Withdrawal date precedes administration"
                    )

            restrictions.append(value)

        identifier = new_id()

        with self._write():
            treatment = self._treatment(farm_id, treatment_id)
            receipt = self._receipt(farm_id, receipt_id)

            if treatment["medicine_id"] != receipt["medicine_id"]:
                raise ValueError("Medication does not match treatment")

            health = HealthRegistry(self.db)

            animal = health._animal(
                farm_id, treatment["livestock_id"]
            )

            health._date(
                farm_id,
                treatment["livestock_id"],
                administered_date,
            )

            if affected_quantity > animal["remaining_quantity"]:
                raise ValueError("Affected population exceeds stock")

            if administered_date < treatment["treatment_date"]:
                raise ValueError("Administration precedes treatment")

            if administered_date < receipt["received_date"]:
                raise ValueError("Administration precedes receipt")

            if administered_date >= receipt["expiry_date"]:
                raise ValueError("Medication expired")

            previous = self.db.execute(
                """SELECT
                       COALESCE(SUM(quantity),0) AS used,
                       COALESCE(SUM(cost_ugx),0) AS cost,
                       MAX(administered_date) AS latest
                   FROM medication_administrations
                   WHERE farm_id=? AND receipt_id=?""",
                (farm_id, receipt_id),
            ).fetchone()

            if (
                previous["latest"] is not None
                and administered_date < previous["latest"]
            ):
                raise ValueError("Administration chronology conflict")

            used = previous["used"]
            original_quantity = receipt["quantity"]
            original_cost = receipt["total_ugx"]

            if quantity > original_quantity - used:
                raise ValueError("Insufficient medication stock")

            expected_previous_cost = (
                original_cost * used // original_quantity
            )

            if previous["cost"] != expected_previous_cost:
                raise RuntimeError("Medication cost ledger inconsistent")

            cumulative_cost = (
                original_cost * (used + quantity)
                // original_quantity
            )

            cost = cumulative_cost - expected_previous_cost

            self.db.execute(
                """INSERT INTO medication_administrations(
                    id, farm_id, treatment_id, receipt_id,
                    code, administered_date, quantity,
                    affected_quantity, cost_ugx,
                    administered_by, withdrawal_instructions,
                    meat_withdrawal_until,
                    milk_withdrawal_until,
                    egg_withdrawal_until
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )""",
                (
                    identifier, farm_id, treatment_id,
                    receipt_id, code, administered_date,
                    quantity, affected_quantity, cost,
                    administered_by, withdrawal_instructions,
                    *restrictions,
                ),
            )

        return {
            "id": identifier,
            "quantity": quantity,
            "cost_ugx": cost,
            "receipt_id": receipt_id,
            "remaining_quantity": original_quantity - used - quantity,
        }

    def treatments(self, farm_id, livestock_id):
        HealthRegistry(self.db)._animal(
            farm_id, livestock_id, active=False
        )

        return [
            dict(row) for row in self.db.execute(
                """SELECT * FROM treatments
                   WHERE farm_id=? AND livestock_id=?
                   ORDER BY treatment_date, rowid""",
                (farm_id, livestock_id),
            )
        ]

    def administrations(self, farm_id, treatment_id):
        self._treatment(farm_id, treatment_id)

        return [
            dict(row) for row in self.db.execute(
                """SELECT * FROM medication_administrations
                   WHERE farm_id=? AND treatment_id=?
                   ORDER BY administered_date, rowid""",
                (farm_id, treatment_id),
            )
        ]

    def treatment_expenditure(
        self, farm_id, start_date, end_date
    ):
        self._farm(farm_id)

        start_date = canonical_date(start_date)
        end_date = canonical_date(end_date)

        if end_date < start_date:
            raise ValueError("Invalid expenditure range")

        rows = self.db.execute(
            """SELECT a.cost_ugx, t.medicine_id
               FROM medication_administrations a
               JOIN treatments t
                 ON t.farm_id=a.farm_id
                AND t.id=a.treatment_id
               WHERE a.farm_id=?
                 AND a.administered_date BETWEEN ? AND ?""",
            (farm_id, start_date, end_date),
        )

        totals = {}

        for row in rows:
            key = row["medicine_id"]
            totals[key] = totals.get(key, 0) + row["cost_ugx"]

        return {
            "farm_id": farm_id,
            "currency": "UGX",
            "start_date": start_date,
            "end_date": end_date,
            "medication_consumption_cost_ugx": sum(totals.values()),
            "items": [
                {
                    "medicine_id": key,
                    "medication_consumption_cost_ugx": totals[key],
                }
                for key in sorted(totals)
            ],
        }

    def withdrawal_records(self, farm_id, livestock_id):
        HealthRegistry(self.db)._animal(
            farm_id, livestock_id, active=False
        )

        return [
            dict(row) for row in self.db.execute(
                """SELECT
                       a.id, a.administered_date,
                       a.withdrawal_instructions,
                       a.meat_withdrawal_until,
                       a.milk_withdrawal_until,
                       a.egg_withdrawal_until,
                       t.professional, t.medicine_id
                   FROM medication_administrations a
                   JOIN treatments t
                     ON t.farm_id=a.farm_id
                    AND t.id=a.treatment_id
                   WHERE a.farm_id=? AND t.livestock_id=?
                   ORDER BY a.administered_date, a.rowid""",
                (farm_id, livestock_id),
            )
        ]