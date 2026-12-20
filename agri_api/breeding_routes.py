"""Authenticated breeding HTTP API."""

import sqlite3

from contextlib import closing
from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import (
    BaseModel,
    ConfigDict,
    conint,
    constr,
    field_validator,
)

from agri_core.database import open_database
from agri_core.breeding import BreedingRegistry


Count = conint(strict=True, ge=0, le=1000000)

Code = constr(
    strip_whitespace=True,
    min_length=1,
    max_length=120,
)


def calendar_date(value):

    if value is None:
        return None

    parsed = date.fromisoformat(value)

    if parsed.isoformat() != value:
        raise ValueError("Use YYYY-MM-DD")

    return value


class PregnancyInput(BaseModel):

    model_config = ConfigDict(extra="forbid")

    dam_id: UUID
    sire_id: Optional[UUID] = None
    breeding_date: str
    expected_date: Optional[str] = None

    @field_validator("breeding_date", "expected_date")
    @classmethod
    def validate_date(cls, value):
        return calendar_date(value)


class BirthInput(BaseModel):

    model_config = ConfigDict(extra="forbid")

    birth_date: str
    live_quantity: Count
    stillborn_quantity: Count = 0
    batch_code: Optional[Code] = None

    @field_validator("birth_date")
    @classmethod
    def validate_date(cls, value):
        return calendar_date(value)


class ClosureInput(BaseModel):

    model_config = ConfigDict(extra="forbid")

    closure_date: str

    @field_validator("closure_date")
    @classmethod
    def validate_date(cls, value):
        return calendar_date(value)


def ensure_farm(db, farm_id):

    if not db.execute(
        "SELECT id FROM farms WHERE id = ?",
        (farm_id,),
    ).fetchone():

        raise HTTPException(404, "Farm not found")


def ensure_animal(db, farm_id, animal_id):

    if not db.execute(
        """
        SELECT id FROM livestock
        WHERE farm_id = ? AND id = ?
        """,
        (farm_id, animal_id),
    ).fetchone():

        raise HTTPException(404, "Livestock not found")


def ensure_pregnancy(db, farm_id, pregnancy_id):

    if not db.execute(
        """
        SELECT id FROM pregnancies
        WHERE farm_id = ? AND id = ?
        """,
        (farm_id, pregnancy_id),
    ).fetchone():

        raise HTTPException(404, "Pregnancy not found")


def create_breeding_router(database_path):

    router = APIRouter(
        prefix="/api/v1/farms/{farm_id}",
        tags=["breeding"],
    )

    @router.post("/pregnancies", status_code=201)
    def register_pregnancy(farm_id: UUID, data: PregnancyInput):

        farm = str(farm_id)
        dam = str(data.dam_id)
        sire = str(data.sire_id) if data.sire_id else None

        with closing(open_database(database_path)) as db:

            ensure_farm(db, farm)
            ensure_animal(db, farm, dam)

            if sire:
                ensure_animal(db, farm, sire)

            try:

                identifier = BreedingRegistry(db).register_pregnancy(
                    farm_id=farm,
                    dam_id=dam,
                    sire_id=sire,
                    breeding_date=data.breeding_date,
                    expected_date=data.expected_date,
                )

            except (ValueError, sqlite3.IntegrityError):

                raise HTTPException(
                    409, "Pregnancy registration rejected"
                ) from None

        return {"id": identifier}

    @router.get("/pregnancies")
    def list_pregnancies(farm_id: UUID):

        with closing(open_database(database_path)) as db:

            ensure_farm(db, str(farm_id))

            return {
                "items": BreedingRegistry(db).list_pregnancies(
                    str(farm_id)
                )
            }

    @router.post(
        "/pregnancies/{pregnancy_id}/birth",
        status_code=201,
    )
    def record_birth(
        farm_id: UUID,
        pregnancy_id: UUID,
        data: BirthInput,
    ):

        farm = str(farm_id)
        pregnancy = str(pregnancy_id)

        if data.live_quantity + data.stillborn_quantity == 0:
            raise HTTPException(422, "Offspring quantity required")

        if data.live_quantity and not data.batch_code:
            raise HTTPException(422, "Batch code required")

        if not data.live_quantity and data.batch_code:
            raise HTTPException(422, "No live offspring for batch")

        with closing(open_database(database_path)) as db:

            ensure_farm(db, farm)
            ensure_pregnancy(db, farm, pregnancy)

            try:

                return BreedingRegistry(db).record_birth(
                    farm_id=farm,
                    pregnancy_id=pregnancy,
                    birth_date=data.birth_date,
                    live_quantity=data.live_quantity,
                    stillborn_quantity=data.stillborn_quantity,
                    batch_code=data.batch_code,
                )

            except (ValueError, sqlite3.IntegrityError):

                raise HTTPException(
                    409, "Birth registration rejected"
                ) from None

    @router.post("/pregnancies/{pregnancy_id}/end")
    def end_pregnancy(
        farm_id: UUID,
        pregnancy_id: UUID,
        data: ClosureInput,
    ):

        farm = str(farm_id)
        pregnancy = str(pregnancy_id)

        with closing(open_database(database_path)) as db:

            ensure_farm(db, farm)
            ensure_pregnancy(db, farm, pregnancy)

            try:

                BreedingRegistry(db).end_pregnancy(
                    farm_id=farm,
                    pregnancy_id=pregnancy,
                    closure_date=data.closure_date,
                )

            except (ValueError, sqlite3.IntegrityError):

                raise HTTPException(
                    409, "Pregnancy closure rejected"
                ) from None

        return {"status": "recorded"}

    @router.get("/births")
    def list_births(farm_id: UUID):

        with closing(open_database(database_path)) as db:

            ensure_farm(db, str(farm_id))

            return {
                "items": BreedingRegistry(db).list_births(
                    str(farm_id)
                )
            }

    return router