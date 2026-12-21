"""Farm-scoped authenticated feed management API."""

import sqlite3
from contextlib import closing
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, conint, constr, field_validator

from agri_core.adjustment import AdjustmentRegistry
from agri_core.database import open_database
from agri_core.feed import MAX_INT, day


PREFIX = "/api/v1/farms/{farm_id}/feed"

READ_SUFFIXES = (
    "/items",
    "/suppliers",
    "/items/{item_id}/stock",
    "/items/{item_id}/receipts",
    "/items/{item_id}/issues",
    "/recipes",
    "/batches",
    "/items/{item_id}/corrections",
)

WRITE_SUFFIXES = (
    "/items",
    "/suppliers",
    "/items/{item_id}/receipts",
    "/items/{item_id}/issues",
    "/recipes",
    "/batches",
    "/items/{item_id}/corrections",
)

FEED_READ_ROUTES = frozenset(PREFIX + path for path in READ_SUFFIXES)
FEED_WRITE_ROUTES = frozenset(PREFIX + path for path in WRITE_SUFFIXES)

Positive = conint(strict=True, ge=1, le=MAX_INT)
NonNegative = conint(strict=True, ge=0, le=MAX_INT)
Name = constr(strip_whitespace=True, min_length=1, max_length=120)
Reason = constr(strip_whitespace=True, min_length=1, max_length=1000)
Notes = constr(max_length=1000)


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ItemInput(StrictInput):
    code: Name
    name: Name
    low_stock_grams: NonNegative = 0


class SupplierInput(StrictInput):
    name: Name


class ReceiptInput(StrictInput):
    received_date: str
    quantity_grams: Positive
    total_ugx: NonNegative
    source: Literal["purchase", "opening", "harvest"] = "purchase"
    supplier_id: Optional[UUID] = None

    @field_validator("received_date")
    @classmethod
    def validate_date(cls, value):
        return day(value)


class IssueInput(StrictInput):
    issue_date: str
    quantity_grams: Positive
    purpose: Literal["feeding", "waste"] = "feeding"
    notes: Notes = ""

    @field_validator("issue_date")
    @classmethod
    def validate_date(cls, value):
        return day(value)


class RecipeInput(StrictInput):
    name: Name
    output_item_id: UUID
    ingredients: dict[UUID, Positive]

    @field_validator("ingredients")
    @classmethod
    def validate_ingredients(cls, value):
        if not value:
            raise ValueError("At least one ingredient is required")
        return value


class BatchInput(StrictInput):
    recipe_id: UUID
    code: Name
    mix_date: str
    output_grams: Positive
    multiplier: Positive = 1

    @field_validator("mix_date")
    @classmethod
    def validate_date(cls, value):
        return day(value)


class CorrectionInput(StrictInput):
    code: Name
    counted_date: str
    expected_grams: NonNegative
    observed_grams: NonNegative
    reason: Reason
    gain_value_ugx: Optional[NonNegative] = None

    @field_validator("counted_date")
    @classmethod
    def validate_date(cls, value):
        return day(value)


def ensure_farm(db, farm):
    if db.execute(
        "SELECT 1 FROM farms WHERE id=?",
        (farm,),
    ).fetchone() is None:
        raise HTTPException(404, "Farm not found")


def ensure_resource(db, farm, identifier, kind):
    queries = {
        "item": "SELECT 1 FROM feed_items WHERE farm_id=? AND id=?",
        "supplier": "SELECT 1 FROM feed_suppliers WHERE farm_id=? AND id=?",
        "recipe": "SELECT 1 FROM feed_recipes WHERE farm_id=? AND id=?",
    }

    if db.execute(
        queries[kind],
        (farm, str(identifier)),
    ).fetchone() is None:
        raise HTTPException(404, "Feed resource not found")


def create_feed_router(database_path):
    router = APIRouter(prefix=PREFIX, tags=["feed"])

    def execute(farm_id, operation):
        farm = str(farm_id)

        with closing(open_database(database_path)) as db:
            ensure_farm(db, farm)
            registry = AdjustmentRegistry(db)

            try:
                return operation(db, registry, farm)
            except (ValueError, sqlite3.IntegrityError):
                raise HTTPException(
                    409, "Feed operation rejected"
                ) from None

    def item_execute(farm_id, item_id, operation):
        def run(db, registry, farm):
            ensure_resource(db, farm, item_id, "item")
            return operation(
                db, registry, farm, str(item_id)
            )

        return execute(farm_id, run)

    @router.get("/items")
    def list_items(farm_id: UUID):
        return execute(
            farm_id,
            lambda db, r, f: {"items": r.list_items(f)},
        )

    @router.post("/items", status_code=201)
    def register_item(farm_id: UUID, data: ItemInput):
        return execute(
            farm_id,
            lambda db, r, f: {
                "id": r.register_item(
                    f, data.code, data.name, data.low_stock_grams
                )
            },
        )

    @router.get("/suppliers")
    def list_suppliers(farm_id: UUID):
        return execute(
            farm_id,
            lambda db, r, f: {"items": r.list_suppliers(f)},
        )

    @router.post("/suppliers", status_code=201)
    def register_supplier(farm_id: UUID, data: SupplierInput):
        return execute(
            farm_id,
            lambda db, r, f: {
                "id": r.register_supplier(f, data.name)
            },
        )

    @router.get("/items/{item_id}/stock")
    def stock(farm_id: UUID, item_id: UUID):
        return item_execute(
            farm_id, item_id,
            lambda db, r, f, i: r.stock(f, i),
        )

    @router.get("/items/{item_id}/receipts")
    def receipts(farm_id: UUID, item_id: UUID):
        return item_execute(
            farm_id, item_id,
            lambda db, r, f, i: {"items": r.receipts(f, i)},
        )

    @router.post("/items/{item_id}/receipts", status_code=201)
    def receive(farm_id: UUID, item_id: UUID, data: ReceiptInput):
        def run(db, r, f, i):
            supplier = None

            if data.supplier_id is not None:
                supplier = str(data.supplier_id)
                ensure_resource(db, f, supplier, "supplier")

            return {
                "id": r.receive(
                    f, i,
                    data.received_date,
                    data.quantity_grams,
                    data.total_ugx,
                    data.source,
                    supplier,
                )
            }

        return item_execute(farm_id, item_id, run)

    @router.get("/items/{item_id}/issues")
    def issues(farm_id: UUID, item_id: UUID):
        return item_execute(
            farm_id, item_id,
            lambda db, r, f, i: {"items": r.history(f, i)},
        )

    @router.post("/items/{item_id}/issues", status_code=201)
    def issue(farm_id: UUID, item_id: UUID, data: IssueInput):
        return item_execute(
            farm_id, item_id,
            lambda db, r, f, i: r.issue(
                f, i,
                data.issue_date,
                data.quantity_grams,
                data.purpose,
                data.notes,
            ),
        )

    @router.get("/recipes")
    def recipes(farm_id: UUID):
        def run(db, r, f):
            db.execute("BEGIN")
            rows = db.execute(
                """SELECT * FROM feed_recipes
                   WHERE farm_id=? ORDER BY name,id""",
                (f,),
            ).fetchall()

            result = []

            for row in rows:
                record = dict(row)
                record["ingredients"] = {
                    line["item_id"]: line["grams"]
                    for line in db.execute(
                        """SELECT item_id,grams
                           FROM feed_recipe_lines
                           WHERE farm_id=? AND recipe_id=?
                           ORDER BY item_id""",
                        (f, row["id"]),
                    )
                }
                result.append(record)

            db.commit()
            return {"items": result}

        return execute(farm_id, run)

    @router.post("/recipes", status_code=201)
    def register_recipe(farm_id: UUID, data: RecipeInput):
        def run(db, r, f):
            output = str(data.output_item_id)
            ensure_resource(db, f, output, "item")

            ingredients = {
                str(key): grams
                for key, grams in data.ingredients.items()
            }

            for identifier in ingredients:
                ensure_resource(db, f, identifier, "item")

            return {
                "id": r.register_recipe(
                    f, data.name, output, ingredients
                )
            }

        return execute(farm_id, run)

    @router.get("/batches")
    def batches(farm_id: UUID):
        return execute(
            farm_id,
            lambda db, r, f: {"items": r.batches(f)},
        )

    @router.post("/batches", status_code=201)
    def mix(farm_id: UUID, data: BatchInput):
        def run(db, r, f):
            recipe = str(data.recipe_id)
            ensure_resource(db, f, recipe, "recipe")

            return r.mix(
                f, recipe, data.code,
                data.mix_date,
                data.output_grams,
                data.multiplier,
            )

        return execute(farm_id, run)

    @router.get("/items/{item_id}/corrections")
    def corrections(farm_id: UUID, item_id: UUID):
        return item_execute(
            farm_id, item_id,
            lambda db, r, f, i: {
                "items": r.corrections(f, i)
            },
        )

    @router.post("/items/{item_id}/corrections", status_code=201)
    def correct(farm_id: UUID, item_id: UUID, data: CorrectionInput):
        return item_execute(
            farm_id, item_id,
            lambda db, r, f, i: r.correct_count(
                f, i,
                data.code,
                data.counted_date,
                data.expected_grams,
                data.observed_grams,
                data.reason,
                data.gain_value_ugx,
            ),
        )

    return router