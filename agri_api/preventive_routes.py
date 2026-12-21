"""Preventive records and on-demand reminders."""

import sqlite3

from contextlib import closing, contextmanager
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    StringConstraints,
)

from agri_api.breeding_routes import ensure_animal, ensure_farm
from agri_core.database import open_database
from agri_core.health_reminders import HealthReminderEngine
from agri_core.medicine import canonical_date
from agri_core.preventive import PreventiveRegistry


BASE = "/api/v1/farms/{farm_id}/veterinary/preventive"

PLANS = BASE + "/plans"
PLAN = PLANS + "/{plan_id}"

PREVENTIVE_READ_ROUTES = {
    PLANS,
    PLAN,
    PLAN + "/history",
    BASE + "/reminders",
}

PREVENTIVE_WRITE_ROUTES = {
    PLANS,
    PLAN + "/reschedule",
    PLAN + "/complete",
    PLAN + "/cancel",
}


Day = Annotated[
    str,
    AfterValidator(canonical_date),
]

Window = Annotated[
    int,
    Query(ge=0, le=365),
]


def bounded(limit):
    return Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=limit,
        ),
    ]


Code = bounded(100)
Name = bounded(200)
Notes = bounded(2000)


class Record(BaseModel):

    model_config = ConfigDict(extra="forbid")

    code: Code


class NewPlan(Record):

    category: Literal[
        "vaccination",
        "deworming",
        "veterinary_followup",
        "health_check",
    ]

    title: Name
    planned_date: Day
    due_date: Day
    professional: Name
    instructions: Notes
    livestock_id: UUID | None = None


class Event(Record):

    event_date: Day
    recorded_by: Name


class Cancellation(Event):

    reason: Notes


class Reschedule(Cancellation):

    new_due_date: Day
    professional: Name


class Completion(Event):

    notes: Notes
    administration_id: UUID | None = None


def create_preventive_router(database_path):

    router = APIRouter(
        tags=["Preventive care"],
    )

    @contextmanager
    def session(farm, plan=None, write=False):

        with closing(open_database(database_path)) as db:

            if not write:
                db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN")

            ensure_farm(db, farm)

            if plan and not db.execute(
                """
                SELECT 1 FROM preventive_plans
                WHERE farm_id=? AND id=?
                """,
                (farm, plan),
            ).fetchone():

                raise HTTPException(
                    404,
                    "Plan unavailable",
                )

            try:
                yield db

            except (ValueError, sqlite3.IntegrityError):

                raise HTTPException(
                    409 if write else 422,
                    "Invalid preventive record or request",
                ) from None

    @router.post(PLANS, status_code=201)
    def register_plan(
        farm_id: UUID,
        body: NewPlan,
    ):

        farm = str(farm_id)

        with session(farm, write=True) as db:

            if body.livestock_id:
                ensure_animal(
                    db,
                    farm,
                    str(body.livestock_id),
                )

            identifier = PreventiveRegistry(db).register_plan(
                farm,
                **body.model_dump(mode="json"),
            )

            return {"id": identifier}

    @router.get(PLANS)
    def list_plans(
        farm_id: UUID,
        livestock_id: UUID | None = None,
    ):

        farm = str(farm_id)

        animal = (
            str(livestock_id)
            if livestock_id else None
        )

        with session(farm) as db:

            if animal:
                ensure_animal(db, farm, animal)

            return PreventiveRegistry(db).list_plans(
                farm,
                animal,
            )

    @router.get(PLAN)
    def plan_state(
        farm_id: UUID,
        plan_id: UUID,
    ):

        farm = str(farm_id)
        plan = str(plan_id)

        with session(farm, plan) as db:

            return PreventiveRegistry(db).state(
                farm,
                plan,
            )

    @router.get(PLAN + "/history")
    def plan_history(
        farm_id: UUID,
        plan_id: UUID,
    ):

        farm = str(farm_id)
        plan = str(plan_id)

        with session(farm, plan) as db:

            return PreventiveRegistry(db).history(
                farm,
                plan,
            )

    def record(farm_id, plan_id, body, operation):

        farm = str(farm_id)
        plan = str(plan_id)

        values = body.model_dump(mode="json")

        with session(farm, plan, write=True) as db:

            if values.get("administration_id"):

                administration = db.execute(
                    """
                    SELECT 1
                    FROM medication_administrations
                    WHERE farm_id=? AND id=?
                    """,
                    (
                        farm,
                        values["administration_id"],
                    ),
                ).fetchone()

                if not administration:

                    raise HTTPException(
                        404,
                        "Administration unavailable",
                    )

            identifier = operation(
                PreventiveRegistry(db),
                farm,
                plan,
                **values,
            )

            return {"id": identifier}

    @router.post(
        PLAN + "/reschedule",
        status_code=201,
    )
    def reschedule_plan(
        farm_id: UUID,
        plan_id: UUID,
        body: Reschedule,
    ):

        return record(
            farm_id,
            plan_id,
            body,
            PreventiveRegistry.reschedule,
        )

    @router.post(
        PLAN + "/cancel",
        status_code=201,
    )
    def cancel_plan(
        farm_id: UUID,
        plan_id: UUID,
        body: Cancellation,
    ):

        return record(
            farm_id,
            plan_id,
            body,
            PreventiveRegistry.cancel,
        )

    @router.post(
        PLAN + "/complete",
        status_code=201,
    )
    def complete_plan(
        farm_id: UUID,
        plan_id: UUID,
        body: Completion,
    ):

        return record(
            farm_id,
            plan_id,
            body,
            PreventiveRegistry.complete,
        )

    @router.get(BASE + "/reminders")
    def reminders(
        farm_id: UUID,
        as_of_date: Day,
        horizon_days: Window = 30,
        observation_days: Window = 7,
    ):

        farm = str(farm_id)

        with session(farm) as db:

            return HealthReminderEngine(db).report(
                farm,
                as_of_date,
                horizon_days,
                observation_days,
            )

    return router
