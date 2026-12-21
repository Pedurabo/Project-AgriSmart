"""Secure farm-scoped medication and treatment records."""

import sqlite3
from contextlib import closing
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import (
    BaseModel, ConfigDict, conint, constr, field_validator,
)

from agri_api.breeding_routes import ensure_farm, ensure_animal
from agri_core.database import open_database
from agri_core.health import MAX_INT
from agri_core.medicine import MedicineRegistry, canonical_date
from agri_core.treatment import TreatmentRegistry


PREFIX = "/api/v1/farms/{farm_id}/veterinary"

READ_SUFFIXES = (
    "/medicines",
    "/suppliers",
    "/medicines/{medicine_id}/receipts",
    "/medicines/{medicine_id}/inventory",
    "/expiry",
    "/livestock/{livestock_id}/treatments",
    "/treatments/{treatment_id}/administrations",
    "/livestock/{livestock_id}/withdrawals",
    "/expenditure",
    "/treatment-expenditure",
)

WRITE_SUFFIXES = (
    "/medicines",
    "/suppliers",
    "/medicines/{medicine_id}/receipts",
    "/livestock/{livestock_id}/treatments",
    "/treatments/{treatment_id}/administrations",
)

MEDICINE_READ_ROUTES = frozenset(
    PREFIX + suffix for suffix in READ_SUFFIXES
)

MEDICINE_WRITE_ROUTES = frozenset(
    PREFIX + suffix for suffix in WRITE_SUFFIXES
)

Code = constr(strip_whitespace=True, min_length=1, max_length=100)
Name = constr(strip_whitespace=True, min_length=1, max_length=200)
Description = constr(
    strip_whitespace=True, min_length=1, max_length=2000
)
Positive = conint(strict=True, ge=1, le=MAX_INT)
NonNegative = conint(strict=True, ge=0, le=MAX_INT)


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MedicineInput(StrictInput):
    code: Code
    name: Name
    strength: Name
    formulation: Code
    unit: Literal[
        "microlitre", "milligram", "tablet", "capsule", "unit"
    ]


class SupplierInput(StrictInput):
    name: Name


class ReceiptInput(StrictInput):
    supplier_id: UUID
    receipt_code: Code
    batch_number: Code
    received_date: str
    expiry_date: str
    quantity: Positive
    total_ugx: NonNegative

    @field_validator("received_date", "expiry_date")
    @classmethod
    def validate_date(cls, value):
        return canonical_date(value)


class TreatmentInput(StrictInput):
    medicine_id: UUID
    code: Code
    treatment_date: str
    professional: Name
    instructions: Description
    reason: Description

    @field_validator("treatment_date")
    @classmethod
    def validate_date(cls, value):
        return canonical_date(value)


class AdministrationInput(StrictInput):
    receipt_id: UUID
    code: Code
    administered_date: str
    quantity: Positive
    affected_quantity: Positive
    administered_by: Name
    withdrawal_instructions: Description
    meat_withdrawal_until: Optional[str] = None
    milk_withdrawal_until: Optional[str] = None
    egg_withdrawal_until: Optional[str] = None

    @field_validator(
        "administered_date",
        "meat_withdrawal_until",
        "milk_withdrawal_until",
        "egg_withdrawal_until",
    )
    @classmethod
    def validate_date(cls, value):
        return None if value is None else canonical_date(value)


def query_date(value):
    try:
        return canonical_date(value)
    except ValueError:
        raise HTTPException(422, "Invalid calendar date") from None


def query_range(start_date, end_date):
    start = query_date(start_date)
    end = query_date(end_date)

    if end < start:
        raise HTTPException(422, "Invalid date range")

    return start, end


def scoped_resource(db, table, farm_id, resource_id):
    # Table identifiers are selected exclusively by internal callers.
    if table not in (
        "medicines", "medicine_suppliers",
        "medicine_receipts", "treatments",
    ):
        raise RuntimeError("Unsupported resource type")

    row = db.execute(
        f"SELECT 1 FROM {table} WHERE farm_id=? AND id=?",
        (farm_id, str(resource_id)),
    ).fetchone()

    if row is None:
        raise HTTPException(404, "Resource not found")


def create_medicine_router(database_path):
    router = APIRouter(
        prefix=PREFIX, tags=["medication-and-treatment"]
    )

    def execute(farm_id, operation, read=False):
        farm = str(farm_id)

        with closing(open_database(database_path)) as db:
            if read:
                db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN")

            try:
                ensure_farm(db, farm)

                return operation(
                    db, MedicineRegistry(db),
                    TreatmentRegistry(db), farm
                )

            except (ValueError, sqlite3.IntegrityError):
                raise HTTPException(
                    409, "Veterinary operation rejected"
                ) from None

            finally:
                if read and db.in_transaction:
                    db.rollback()

    @router.get("/medicines")
    def medicines(farm_id: UUID):
        return execute(
            farm_id,
            lambda db, m, t, f: {
                "items": m.list_medicines(f)
            },
            read=True,
        )

    @router.post("/medicines", status_code=201)
    def register_medicine(farm_id: UUID, data: MedicineInput):
        return execute(
            farm_id,
            lambda db, m, t, f: {
                "id": m.register_medicine(
                    f, data.code, data.name, data.strength,
                    data.formulation, data.unit,
                )
            },
        )

    @router.get("/suppliers")
    def suppliers(farm_id: UUID):
        return execute(
            farm_id,
            lambda db, m, t, f: {
                "items": m.list_suppliers(f)
            },
            read=True,
        )

    @router.post("/suppliers", status_code=201)
    def register_supplier(farm_id: UUID, data: SupplierInput):
        return execute(
            farm_id,
            lambda db, m, t, f: {
                "id": m.register_supplier(f, data.name)
            },
        )

    @router.get("/medicines/{medicine_id}/receipts")
    def receipts(farm_id: UUID, medicine_id: UUID):
        def run(db, m, t, f):
            scoped_resource(db, "medicines", f, medicine_id)
            return {
                "items": m.receipts(f, str(medicine_id))
            }

        return execute(farm_id, run, read=True)

    @router.post(
        "/medicines/{medicine_id}/receipts", status_code=201
    )
    def receive(
        farm_id: UUID, medicine_id: UUID, data: ReceiptInput
    ):
        def run(db, m, t, f):
            scoped_resource(db, "medicines", f, medicine_id)
            scoped_resource(
                db, "medicine_suppliers", f, data.supplier_id
            )

            return {
                "id": m.receive(
                    f, str(medicine_id), str(data.supplier_id),
                    data.receipt_code, data.batch_number,
                    data.received_date, data.expiry_date,
                    data.quantity, data.total_ugx,
                )
            }

        return execute(farm_id, run)

    @router.get("/medicines/{medicine_id}/inventory")
    def inventory(
        farm_id: UUID, medicine_id: UUID, as_of_date: str
    ):
        day = query_date(as_of_date)

        def run(db, m, t, f):
            scoped_resource(db, "medicines", f, medicine_id)
            return m.inventory(f, str(medicine_id), day)

        return execute(farm_id, run, read=True)

    @router.get("/expiry")
    def expiry(
        farm_id: UUID,
        as_of_date: str,
        horizon_days: int = Query(30, ge=0, le=365),
    ):
        day = query_date(as_of_date)

        def run(db, m, t, f):
            try:
                return {
                    "items": m.expiry_report(
                        f, day, horizon_days
                    )
                }
            except OverflowError:
                raise HTTPException(
                    422, "Date range outside supported calendar"
                ) from None

        return execute(farm_id, run, read=True)

    @router.get("/livestock/{livestock_id}/treatments")
    def treatments(farm_id: UUID, livestock_id: UUID):
        def run(db, m, t, f):
            ensure_animal(db, f, str(livestock_id))
            return {
                "items": t.treatments(f, str(livestock_id))
            }

        return execute(farm_id, run, read=True)

    @router.post(
        "/livestock/{livestock_id}/treatments", status_code=201
    )
    def register_treatment(
        farm_id: UUID, livestock_id: UUID, data: TreatmentInput
    ):
        def run(db, m, t, f):
            ensure_animal(db, f, str(livestock_id))
            scoped_resource(db, "medicines", f, data.medicine_id)

            return {
                "id": t.register_treatment(
                    f, str(livestock_id), str(data.medicine_id),
                    data.code, data.treatment_date,
                    data.professional, data.instructions,
                    data.reason,
                )
            }

        return execute(farm_id, run)

    @router.get("/treatments/{treatment_id}/administrations")
    def administrations(farm_id: UUID, treatment_id: UUID):
        def run(db, m, t, f):
            scoped_resource(db, "treatments", f, treatment_id)

            return {
                "items": t.administrations(f, str(treatment_id))
            }

        return execute(farm_id, run, read=True)

    @router.post(
        "/treatments/{treatment_id}/administrations",
        status_code=201,
    )
    def administer(
        farm_id: UUID,
        treatment_id: UUID,
        data: AdministrationInput,
    ):
        def run(db, m, t, f):
            scoped_resource(db, "treatments", f, treatment_id)
            scoped_resource(
                db, "medicine_receipts", f, data.receipt_id
            )

            return t.administer(
                f, str(treatment_id), str(data.receipt_id),
                data.code, data.administered_date,
                data.quantity, data.affected_quantity,
                data.administered_by,
                data.withdrawal_instructions,
                data.meat_withdrawal_until,
                data.milk_withdrawal_until,
                data.egg_withdrawal_until,
            )

        return execute(farm_id, run)

    @router.get("/livestock/{livestock_id}/withdrawals")
    def withdrawals(farm_id: UUID, livestock_id: UUID):
        def run(db, m, t, f):
            ensure_animal(db, f, str(livestock_id))

            return {
                "items": t.withdrawal_records(
                    f, str(livestock_id)
                ),
                "food_safety_clearance": False,
                "product_applicability_verified": False,
            }

        return execute(farm_id, run, read=True)

    @router.get("/expenditure")
    def expenditure(
        farm_id: UUID, start_date: str, end_date: str
    ):
        start, end = query_range(start_date, end_date)

        return execute(
            farm_id,
            lambda db, m, t, f: m.expenditure(f, start, end),
            read=True,
        )

    @router.get("/treatment-expenditure")
    def treatment_expenditure(
        farm_id: UUID, start_date: str, end_date: str
    ):
        start, end = query_range(start_date, end_date)

        return execute(
            farm_id,
            lambda db, m, t, f: t.treatment_expenditure(
                f, start, end
            ),
            read=True,
        )

    return router
