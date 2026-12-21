"""Farm-scoped descriptive animal health HTTP API."""

import sqlite3
from contextlib import closing
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import (
    BaseModel, ConfigDict, conint, constr, field_validator,
)

from agri_api.breeding_routes import ensure_farm, ensure_animal
from agri_core.breeding import iso_date
from agri_core.database import open_database
from agri_core.health import HealthRegistry, MAX_INT


PREFIX = "/api/v1/farms/{farm_id}/livestock/{livestock_id}/health"

WRITE_SUFFIXES = (
    "/visits",
    "/observations",
    "/isolation",
    "/mortality",
)

READ_SUFFIXES = WRITE_SUFFIXES + ("/isolation/status",)

HEALTH_READ_ROUTES = frozenset(
    PREFIX + path for path in READ_SUFFIXES
)

HEALTH_WRITE_ROUTES = frozenset(
    PREFIX + path for path in WRITE_SUFFIXES
)

Name = constr(
    strip_whitespace=True, min_length=1, max_length=200
)

Description = constr(
    strip_whitespace=True, min_length=1, max_length=2000
)

Positive = conint(strict=True, ge=1, le=MAX_INT)
NonNegative = conint(strict=True, ge=0, le=MAX_INT)


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VisitInput(StrictInput):
    visit_date: str
    professional: Name
    observations: Description
    cost_ugx: NonNegative = 0

    @field_validator("visit_date")
    @classmethod
    def validate_date(cls, value):
        return iso_date(value)


class ObservationInput(StrictInput):
    observed_date: str
    symptoms: Description
    recorded_by: Name
    affected_quantity: Positive = 1

    @field_validator("observed_date")
    @classmethod
    def validate_date(cls, value):
        return iso_date(value)


class IsolationInput(StrictInput):
    event_date: str
    action: Literal["isolate", "release"]
    reason: Description

    @field_validator("event_date")
    @classmethod
    def validate_date(cls, value):
        return iso_date(value)


class MortalityInput(StrictInput):
    death_event_id: UUID
    recorded_date: str
    cause: Description
    confirmation_status: Literal[
        "unknown", "suspected", "confirmed"
    ]
    recorded_by: Name
    professional: Optional[Name] = None

    @field_validator("recorded_date")
    @classmethod
    def validate_date(cls, value):
        return iso_date(value)


def create_health_router(database_path):
    router = APIRouter(prefix=PREFIX, tags=["animal-health"])

    def execute(farm_id, livestock_id, operation, read=False):
        farm = str(farm_id)
        animal = str(livestock_id)

        with closing(open_database(database_path)) as db:
            if read:
                db.execute("PRAGMA query_only = ON")
                db.execute("BEGIN")

            try:
                ensure_farm(db, farm)
                ensure_animal(db, farm, animal)

                return operation(
                    db, HealthRegistry(db), farm, animal
                )

            except (ValueError, sqlite3.IntegrityError):
                raise HTTPException(
                    409, "Health operation rejected"
                ) from None

            finally:
                if read and db.in_transaction:
                    db.rollback()

    @router.get("/visits")
    def visits(farm_id: UUID, livestock_id: UUID):
        return execute(
            farm_id, livestock_id,
            lambda db, r, f, a: {"items": r.visits(f, a)},
            read=True,
        )

    @router.post("/visits", status_code=201)
    def record_visit(
        farm_id: UUID, livestock_id: UUID, data: VisitInput
    ):
        return execute(
            farm_id, livestock_id,
            lambda db, r, f, a: {
                "id": r.record_visit(
                    f, a, data.visit_date,
                    data.professional, data.observations,
                    data.cost_ugx,
                )
            },
        )

    @router.get("/observations")
    def observations(farm_id: UUID, livestock_id: UUID):
        return execute(
            farm_id, livestock_id,
            lambda db, r, f, a: {
                "items": r.observations(f, a)
            },
            read=True,
        )

    @router.post("/observations", status_code=201)
    def record_observation(
        farm_id: UUID,
        livestock_id: UUID,
        data: ObservationInput,
    ):
        return execute(
            farm_id, livestock_id,
            lambda db, r, f, a: {
                "id": r.record_observation(
                    f, a, data.observed_date,
                    data.symptoms, data.recorded_by,
                    data.affected_quantity,
                )
            },
        )

    @router.get("/isolation")
    def isolation_history(farm_id: UUID, livestock_id: UUID):
        return execute(
            farm_id, livestock_id,
            lambda db, r, f, a: {
                "items": r.isolation_history(f, a)
            },
            read=True,
        )

    @router.post("/isolation", status_code=201)
    def record_isolation(
        farm_id: UUID,
        livestock_id: UUID,
        data: IsolationInput,
    ):
        return execute(
            farm_id, livestock_id,
            lambda db, r, f, a: {
                "id": r.record_isolation(
                    f, a, data.event_date,
                    data.action, data.reason,
                )
            },
        )

    @router.get("/isolation/status")
    def isolation_status(farm_id: UUID, livestock_id: UUID):
        return execute(
            farm_id, livestock_id,
            lambda db, r, f, a: r.isolation_status(f, a),
            read=True,
        )

    @router.get("/mortality")
    def mortality_history(farm_id: UUID, livestock_id: UUID):
        return execute(
            farm_id, livestock_id,
            lambda db, r, f, a: {
                "items": r.mortality_history(f, a)
            },
            read=True,
        )

    @router.post("/mortality", status_code=201)
    def document_mortality(
        farm_id: UUID,
        livestock_id: UUID,
        data: MortalityInput,
    ):
        def run(db, r, f, a):
            death_id = str(data.death_event_id)

            if db.execute(
                """SELECT 1 FROM livestock_events
                   WHERE id=? AND livestock_id=?
                     AND event_type='death'""",
                (death_id, a),
            ).fetchone() is None:
                raise HTTPException(404, "Death event not found")

            return {
                "id": r.document_mortality(
                    f, a, death_id, data.recorded_date,
                    data.cause, data.confirmation_status,
                    data.recorded_by, data.professional,
                )
            }

        return execute(farm_id, livestock_id, run)

    return router
