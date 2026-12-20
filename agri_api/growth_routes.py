"""Authenticated lifecycle and analytics HTTP endpoints."""

import sqlite3

from contextlib import closing
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    conint,
    constr,
    field_validator,
)

from agri_api.breeding_routes import ensure_animal, ensure_farm
from agri_core.breeding import iso_date
from agri_core.database import open_database
from agri_core.growth import GrowthRegistry
from agri_core.analytics import FarmAnalytics


class DateInput(BaseModel):

    model_config = ConfigDict(extra="forbid")

    event_date: str

    @field_validator("event_date")
    @classmethod
    def validate_date(cls, value):
        return iso_date(value)


class WeightInput(DateInput):

    average_weight_grams: conint(
        strict=True, gt=0, le=10000000
    )

    sample_quantity: conint(
        strict=True, gt=0, le=1000000
    ) = 1


class TransferInput(DateInput):

    individual_code: constr(
        strip_whitespace=True,
        min_length=1,
        max_length=120,
    )

    sex: Literal["male", "female", "unknown"] = "unknown"


class ReadinessInput(DateInput):

    ready: StrictBool

    notes: constr(max_length=1000) = ""


def apply_change(operation, *args):

    try:

        return operation(*args)

    except (ValueError, sqlite3.IntegrityError):

        raise HTTPException(
            409, "Lifecycle operation rejected"
        ) from None


def create_growth_router(database_path):

    router = APIRouter(
        prefix="/api/v1/farms/{farm_id}",
        tags=["lifecycle"],
    )

    @router.post(
        "/livestock/{livestock_id}/weaning", status_code=201
    )
    def record_weaning(
        farm_id: UUID, livestock_id: UUID, data: DateInput
    ):

        farm, animal = str(farm_id), str(livestock_id)

        with closing(open_database(database_path)) as db:

            ensure_animal(db, farm, animal)

            identifier = apply_change(
                GrowthRegistry(db).record_weaning,
                farm, animal, data.event_date,
            )

        return {"id": identifier}

    @router.get("/livestock/{livestock_id}/weaning")
    def weaning_status(farm_id: UUID, livestock_id: UUID):

        farm, animal = str(farm_id), str(livestock_id)

        with closing(open_database(database_path)) as db:

            ensure_animal(db, farm, animal)

            return GrowthRegistry(db).weaning_status(
                farm, animal
            )

    @router.post(
        "/livestock/{livestock_id}/weights", status_code=201
    )
    def record_weight(
        farm_id: UUID, livestock_id: UUID, data: WeightInput
    ):

        farm, animal = str(farm_id), str(livestock_id)

        with closing(open_database(database_path)) as db:

            ensure_animal(db, farm, animal)

            identifier = apply_change(
                GrowthRegistry(db).record_weight,
                farm, animal, data.event_date,
                data.average_weight_grams, data.sample_quantity,
            )

        return {"id": identifier}

    @router.get("/livestock/{livestock_id}/weights")
    def weight_history(farm_id: UUID, livestock_id: UUID):

        farm, animal = str(farm_id), str(livestock_id)

        with closing(open_database(database_path)) as db:

            ensure_animal(db, farm, animal)

            return {
                "items": GrowthRegistry(db).weight_history(
                    farm, animal
                )
            }

    @router.post(
        "/livestock/{livestock_id}/transfers", status_code=201
    )
    def transfer_one(
        farm_id: UUID, livestock_id: UUID, data: TransferInput
    ):

        farm, animal = str(farm_id), str(livestock_id)

        with closing(open_database(database_path)) as db:

            ensure_animal(db, farm, animal)

            identifier = apply_change(
                GrowthRegistry(db).transfer_one,
                farm, animal,
                data.individual_code,
                data.event_date,
                data.sex,
            )

        return {"individual_id": identifier}

    @router.get("/livestock/{livestock_id}/transfers")
    def transfer_history(farm_id: UUID, livestock_id: UUID):

        farm, animal = str(farm_id), str(livestock_id)

        with closing(open_database(database_path)) as db:

            ensure_animal(db, farm, animal)

            return {
                "items": GrowthRegistry(db).transfer_history(
                    farm, animal
                )
            }

    @router.get("/livestock/{livestock_id}/age")
    def age(farm_id: UUID, livestock_id: UUID, as_of: str):

        farm, animal = str(farm_id), str(livestock_id)

        with closing(open_database(database_path)) as db:

            ensure_animal(db, farm, animal)

            try:

                days = GrowthRegistry(db).age_days(
                    farm, animal, as_of
                )

            except ValueError:

                raise HTTPException(
                    422, "Invalid age reference date"
                ) from None

        return {"age_days": days, "as_of": as_of}

    @router.post(
        "/livestock/{livestock_id}/market-readiness",
        status_code=201,
    )
    def market_readiness(
        farm_id: UUID, livestock_id: UUID, data: ReadinessInput
    ):

        farm, animal = str(farm_id), str(livestock_id)

        with closing(open_database(database_path)) as db:

            ensure_animal(db, farm, animal)

            identifier = apply_change(
                GrowthRegistry(db).record_market_readiness,
                farm, animal, data.event_date,
                data.ready, data.notes,
            )

        return {"id": identifier}

    @router.get("/livestock/{livestock_id}/market-readiness")
    def market_status(farm_id: UUID, livestock_id: UUID):

        farm, animal = str(farm_id), str(livestock_id)

        with closing(open_database(database_path)) as db:

            ensure_animal(db, farm, animal)

            return GrowthRegistry(db).market_status(
                farm, animal
            )

    @router.get("/analytics/reproduction")
    def reproduction(farm_id: UUID):

        farm = str(farm_id)

        with closing(open_database(database_path)) as db:

            db.execute("BEGIN")

            ensure_farm(db, farm)

            return FarmAnalytics(db).reproduction(farm)

    return router