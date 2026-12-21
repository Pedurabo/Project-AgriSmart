from contextlib import closing
from typing import Literal, Optional
from uuid import UUID

import sqlite3

from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, constr, conint

from agri_core.database import open_database
from agri_api.breeding_routes import create_breeding_router
from agri_api.growth_routes import create_growth_router
from agri_api.feed_routes import create_feed_router
from agri_api.feed_analytics_routes import create_feed_analytics_router
from agri_api.health_routes import create_health_router
from agri_api.medicine_routes import create_medicine_router
from agri_api.preventive_routes import create_preventive_router
from agri_api.accounting_routes import create_accounting_router
from agri_core.registry import LivestockRegistry


Name = constr(
    strip_whitespace=True,
    min_length=1,
    max_length=120,
)

Quantity = conint(
    strict=True,
    gt=0,
    le=1000000,
)


class FarmInput(BaseModel):
    name: Name


class HousingInput(BaseModel):
    name: Name


class LivestockInput(BaseModel):

    code: Name
    species: Literal["pig", "cattle", "goat"]
    registration_type: Literal["individual", "batch"] = "individual"
    quantity: Quantity = 1
    sex: Literal["male", "female", "mixed", "unknown"] = "unknown"
    housing_id: Optional[UUID] = None


class ExitInput(BaseModel):
    quantity: Quantity
    event_type: Literal["sale", "death"]


def create_app(
    database_path,
    *,
    access_guard=None,
    allow_insecure_development=False,
):

    if access_guard is None and allow_insecure_development is not True:
        raise RuntimeError("An explicit access-control policy is required")

    app = FastAPI(
        title="AgriSmart Local API",
        dependencies=[Depends(access_guard)] if access_guard else [],
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    with closing(open_database(database_path)):
        pass

    def ensure_farm(db, farm_id):

        found = db.execute(
            "SELECT id FROM farms WHERE id = ?",
            (str(farm_id),),
        ).fetchone()

        if not found:
            raise HTTPException(
                status_code=404,
                detail="Farm not found",
            )

    def ensure_stock(db, farm_id, livestock_id):

        row = db.execute(
            """
            SELECT id
            FROM livestock
            WHERE farm_id = ?
              AND id = ?
            """,
            (str(farm_id), str(livestock_id)),
        ).fetchone()

        if not row:
            raise HTTPException(
                status_code=404,
                detail="Livestock not found",
            )

    @app.get("/health")
    def health():

        with closing(open_database(database_path)) as db:

            db.execute("SELECT 1")

            version = db.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

        return {
            "status": "ok",
            "service": "agrismart",
            "schema_version": version,
            "mode": "local-development",
        }

    @app.post("/api/v1/farms", status_code=201)
    def register_farm(data: FarmInput):

        with closing(open_database(database_path)) as db:

            identifier = LivestockRegistry(db).register_farm(
                data.name
            )

        return {"id": identifier}

    @app.post("/api/v1/farms/{farm_id}/housing", status_code=201)
    def register_housing(farm_id: UUID, data: HousingInput):

        with closing(open_database(database_path)) as db:

            ensure_farm(db, farm_id)

            try:
                identifier = LivestockRegistry(db).register_housing(
                    str(farm_id), data.name
                )

            except sqlite3.IntegrityError:
                raise HTTPException(
                    status_code=409,
                    detail="Housing registration conflict",
                )

        return {"id": identifier}

    @app.post("/api/v1/farms/{farm_id}/livestock", status_code=201)
    def register_livestock(
        farm_id: UUID,
        data: LivestockInput,
    ):

        if (
            data.registration_type == "individual"
            and (data.quantity != 1 or data.sex == "mixed")
        ):
            raise HTTPException(
                status_code=422,
                detail="Invalid individual registration",
            )

        with closing(open_database(database_path)) as db:

            ensure_farm(db, farm_id)

            try:

                identifier = LivestockRegistry(db).register(
                    farm_id=str(farm_id),
                    code=data.code,
                    species=data.species,
                    registration_type=data.registration_type,
                    quantity=data.quantity,
                    sex=data.sex,
                    housing_id=(
                        str(data.housing_id)
                        if data.housing_id else None
                    ),
                )

            except (ValueError, sqlite3.IntegrityError):

                raise HTTPException(
                    status_code=409,
                    detail="Livestock registration conflict",
                )

        return {"id": identifier}

    @app.get("/api/v1/farms/{farm_id}/livestock")
    def list_livestock(farm_id: UUID):

        with closing(open_database(database_path)) as db:

            ensure_farm(db, farm_id)

            return {
                "items": LivestockRegistry(db).list_livestock(
                    str(farm_id)
                )
            }

    @app.get("/api/v1/farms/{farm_id}/population")
    def population(farm_id: UUID):

        with closing(open_database(database_path)) as db:

            ensure_farm(db, farm_id)

            return LivestockRegistry(db).population(
                str(farm_id)
            )

    @app.post(
        "/api/v1/farms/{farm_id}/livestock/{livestock_id}/exit"
    )
    def record_exit(
        farm_id: UUID,
        livestock_id: UUID,
        data: ExitInput,
    ):

        with closing(open_database(database_path)) as db:

            ensure_stock(db, farm_id, livestock_id)

            try:

                LivestockRegistry(db).record_exit(
                    str(farm_id),
                    str(livestock_id),
                    data.quantity,
                    data.event_type,
                )

            except ValueError:

                raise HTTPException(
                    status_code=409,
                    detail="Insufficient available livestock",
                )

        return {"status": "recorded"}

    @app.get(
        "/api/v1/farms/{farm_id}/livestock/{livestock_id}/history"
    )
    def history(farm_id: UUID, livestock_id: UUID):

        with closing(open_database(database_path)) as db:

            ensure_stock(db, farm_id, livestock_id)

            return {
                "items": LivestockRegistry(db).history(
                    str(farm_id),
                    str(livestock_id),
                )
            }

    app.include_router(create_breeding_router(database_path))
    app.include_router(create_growth_router(database_path))
    app.include_router(create_feed_router(database_path))
    app.include_router(create_feed_analytics_router(database_path))
    app.include_router(create_health_router(database_path))
    app.include_router(create_medicine_router(database_path))
    app.include_router(create_preventive_router(database_path))
    app.include_router(create_accounting_router(database_path))

    return app