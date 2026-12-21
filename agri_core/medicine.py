"""Farm-scoped medication inventory and recorded acquisition costs."""

from contextlib import contextmanager
from datetime import date, timedelta

from agri_core.health import integer, text
from agri_core.registry import new_id


UNITS = frozenset({
    "microlitre", "milligram", "tablet", "capsule", "unit"
})


def canonical_date(value):
    if not isinstance(value, str):
        raise ValueError("ISO date required")
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ValueError("Invalid ISO date") from None
    if parsed.isoformat() != value:
        raise ValueError("Canonical ISO date required")
    return value


class MedicineRegistry:

    def __init__(self, db):
        self.db = db

    @contextmanager
    def _write(self):
        if self.db.in_transaction:
            raise RuntimeError("Independent transaction required")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield

    def _farm(self, farm_id):
        row = self.db.execute(
            "SELECT 1 FROM farms WHERE id=?",
            (farm_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Farm unavailable")

    def _medicine(self, farm_id, medicine_id):
        row = self.db.execute(
            """SELECT * FROM medicines
               WHERE farm_id=? AND id=?""",
            (farm_id, medicine_id),
        ).fetchone()
        if row is None:
            raise ValueError("Medicine unavailable")
        return row

    def _supplier(self, farm_id, supplier_id):
        row = self.db.execute(
            """SELECT * FROM medicine_suppliers
               WHERE farm_id=? AND id=?""",
            (farm_id, supplier_id),
        ).fetchone()
        if row is None:
            raise ValueError("Supplier unavailable")
        return row

    def register_medicine(
        self, farm_id, code, name, strength,
        formulation, unit,
    ):
        code = text(code, 100).upper()
        name = text(name, 200)
        strength = text(strength, 200)
        formulation = text(formulation, 100)

        if not isinstance(unit, str) or unit not in UNITS:
            raise ValueError("Unsupported measurement unit")

        identifier = new_id()

        with self._write():
            self._farm(farm_id)
            self.db.execute(
                """INSERT INTO medicines(
                    id, farm_id, code, name, strength,
                    formulation, unit
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (identifier, farm_id, code, name,
                 strength, formulation, unit),
            )

        return identifier

    def register_supplier(self, farm_id, name):
        name = text(name, 200)
        identifier = new_id()

        with self._write():
            self._farm(farm_id)
            self.db.execute(
                """INSERT INTO medicine_suppliers(
                    id, farm_id, name
                ) VALUES (?, ?, ?)""",
                (identifier, farm_id, name),
            )

        return identifier

    def receive(
        self, farm_id, medicine_id, supplier_id,
        receipt_code, batch_number, received_date,
        expiry_date, quantity, total_ugx,
    ):
        receipt_code = text(receipt_code, 100).upper()
        batch_number = text(batch_number, 100)
        received_date = canonical_date(received_date)
        expiry_date = canonical_date(expiry_date)
        quantity = integer(quantity, 1)
        total_ugx = integer(total_ugx)

        if expiry_date < received_date:
            raise ValueError("Receipt contains expired medicine")

        identifier = new_id()

        with self._write():
            self._medicine(farm_id, medicine_id)
            self._supplier(farm_id, supplier_id)

            conflicting = self.db.execute(
                """SELECT 1 FROM medicine_receipts
                   WHERE farm_id=? AND medicine_id=?
                     AND batch_number=? AND expiry_date<>?
                   LIMIT 1""",
                (farm_id, medicine_id,
                 batch_number, expiry_date),
            ).fetchone()

            if conflicting:
                raise ValueError("Conflicting batch expiry date")

            self.db.execute(
                """INSERT INTO medicine_receipts(
                    id, farm_id, medicine_id, supplier_id,
                    receipt_code, batch_number, received_date,
                    expiry_date, quantity, total_ugx
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (identifier, farm_id, medicine_id, supplier_id,
                 receipt_code, batch_number, received_date,
                 expiry_date, quantity, total_ugx),
            )

        return identifier

    def list_medicines(self, farm_id):
        self._farm(farm_id)
        return [
            dict(row) for row in self.db.execute(
                """SELECT * FROM medicines
                   WHERE farm_id=? ORDER BY code""",
                (farm_id,),
            )
        ]

    def list_suppliers(self, farm_id):
        self._farm(farm_id)
        return [
            dict(row) for row in self.db.execute(
                """SELECT * FROM medicine_suppliers
                   WHERE farm_id=? ORDER BY name""",
                (farm_id,),
            )
        ]

    def receipts(self, farm_id, medicine_id):
        self._medicine(farm_id, medicine_id)
        return [
            dict(row) for row in self.db.execute(
                """SELECT * FROM medicine_receipts
                   WHERE farm_id=? AND medicine_id=?
                   ORDER BY received_date, rowid""",
                (farm_id, medicine_id),
            )
        ]

    def receipt_balance(self, farm_id, receipt_id, as_of_date):
        as_of_date = canonical_date(as_of_date)

        receipt = self.db.execute(
            """SELECT * FROM medicine_receipts
               WHERE farm_id=? AND id=?""",
            (farm_id, receipt_id),
        ).fetchone()

        if receipt is None:
            raise ValueError("Medication receipt unavailable")

        if receipt["received_date"] > as_of_date:
            return {
                "remaining_quantity": 0,
                "remaining_value_ugx": 0,
                "administered_quantity": 0,
                "administered_cost_ugx": 0,
            }

        used = self.db.execute(
            """SELECT
                   COALESCE(SUM(quantity),0) AS quantity,
                   COALESCE(SUM(cost_ugx),0) AS cost
               FROM medication_administrations
               WHERE farm_id=? AND receipt_id=?
                 AND administered_date<=?""",
            (farm_id, receipt_id, as_of_date),
        ).fetchone()

        remaining = receipt["quantity"] - used["quantity"]
        value = receipt["total_ugx"] - used["cost"]

        if remaining < 0 or value < 0:
            raise RuntimeError("Medication ledger inconsistent")

        return {
            "remaining_quantity": remaining,
            "remaining_value_ugx": value,
            "administered_quantity": used["quantity"],
            "administered_cost_ugx": used["cost"],
        }

    def inventory(self, farm_id, medicine_id, as_of_date):
        medicine = self._medicine(farm_id, medicine_id)
        as_of_date = canonical_date(as_of_date)

        result = {
            "farm_id": farm_id,
            "medicine_id": medicine_id,
            "unit": medicine["unit"],
            "as_of_date": as_of_date,
            "received_quantity": 0,
            "unexpired_quantity": 0,
            "expired_quantity": 0,
            "received_value_ugx": 0,
            "unexpired_value_ugx": 0,
            "expired_value_ugx": 0,
            "remaining_quantity": 0,
            "remaining_value_ugx": 0,
            "administered_quantity": 0,
            "administered_cost_ugx": 0,
        }

        for row in self.receipts(farm_id, medicine_id):
            if row["received_date"] > as_of_date:
                continue

            quantity = row["quantity"]
            cost = row["total_ugx"]

            result["received_quantity"] += quantity
            result["received_value_ugx"] += cost

            # Conservative policy: quarantine on expiry date.
            prefix = (
                "expired" if row["expiry_date"] <= as_of_date
                else "unexpired"
            )

            balance = self.receipt_balance(
                farm_id, row["id"], as_of_date
            )

            for key, value in balance.items():
                result[key] += value

            result[prefix + "_quantity"] += (
                balance["remaining_quantity"]
            )
            result[prefix + "_value_ugx"] += (
                balance["remaining_value_ugx"]
            )

        return result

    def expiry_report(self, farm_id, as_of_date, horizon_days=30):
        self._farm(farm_id)
        as_of_date = canonical_date(as_of_date)
        horizon_days = integer(horizon_days)

        if horizon_days > 365:
            raise ValueError("Expiry horizon exceeds 365 days")

        try:
            cutoff = (
                date.fromisoformat(as_of_date)
                + timedelta(days=horizon_days)
            ).isoformat()
        except OverflowError:
            raise ValueError("Expiry horizon outside date range") from None

        rows = self.db.execute(
            """SELECT r.*, m.name AS medicine_name, m.unit
               FROM medicine_receipts r
               JOIN medicines m
                 ON m.farm_id=r.farm_id AND m.id=r.medicine_id
               WHERE r.farm_id=?
                 AND r.received_date<=?
                 AND r.expiry_date<=?
               ORDER BY r.expiry_date, r.received_date, r.rowid""",
            (farm_id, as_of_date, cutoff),
        )

        result = []

        for row in rows:
            item = dict(row)
            item["expiry_status"] = (
                "expired"
                if item["expiry_date"] <= as_of_date
                else "expiring"
            )
            balance = self.receipt_balance(
                farm_id, item["id"], as_of_date
            )

            if balance["remaining_quantity"] == 0:
                continue

            item.update(balance)
            result.append(item)

        return result

    def expenditure(self, farm_id, start_date, end_date):
        self._farm(farm_id)
        start_date = canonical_date(start_date)
        end_date = canonical_date(end_date)

        if end_date < start_date:
            raise ValueError("Invalid expenditure date range")

        rows = self.db.execute(
            """SELECT medicine_id, total_ugx
               FROM medicine_receipts
               WHERE farm_id=?
                 AND received_date BETWEEN ? AND ?
               ORDER BY medicine_id""",
            (farm_id, start_date, end_date),
        )

        totals = {}

        for row in rows:
            identifier = row["medicine_id"]
            totals[identifier] = (
                totals.get(identifier, 0) + row["total_ugx"]
            )

        return {
            "farm_id": farm_id,
            "currency": "UGX",
            "start_date": start_date,
            "end_date": end_date,
            "purchase_expenditure_ugx": sum(totals.values()),
            "items": [
                {
                    "medicine_id": identifier,
                    "purchase_expenditure_ugx": value,
                }
                for identifier, value in totals.items()
            ],
        }