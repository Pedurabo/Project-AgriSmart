"""Authenticated, farm-scoped feed analytics HTTP endpoints."""

from contextlib import closing
from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from agri_core.database import open_database
from agri_core.feed_analytics import FeedAnalytics


PREFIX = "/api/v1/farms/{farm_id}/feed/analytics"

ANALYTICS_READ_ROUTES = frozenset({
    PREFIX + "/expenditure",
    PREFIX + "/inventory",
    PREFIX + "/items/{item_id}/forecast",
    PREFIX + "/items/{item_id}/consumption",
})


def validate_date(value):
    try:
        parsed = date.fromisoformat(value)

        if parsed.isoformat() != value:
            raise ValueError("Noncanonical date")

        return value

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=422,
            detail="Date must use YYYY-MM-DD",
        ) from None


def create_feed_analytics_router(database_path):
    router = APIRouter(
        prefix=PREFIX,
        tags=["feed-analytics"],
    )

    def execute(farm_id, operation, item_id=None):
        farm = str(farm_id)

        with closing(open_database(database_path)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")

            try:
                exists = db.execute(
                    "SELECT 1 FROM farms WHERE id=?",
                    (farm,),
                ).fetchone()

                if exists is None:
                    raise HTTPException(404, "Farm not found")

                if item_id is not None:
                    exists = db.execute(
                        """SELECT 1 FROM feed_items
                           WHERE farm_id=? AND id=?""",
                        (farm, str(item_id)),
                    ).fetchone()

                    if exists is None:
                        raise HTTPException(
                            404, "Feed item not found"
                        )

                analytics = FeedAnalytics(db)

                return operation(analytics, farm)

            except (ValueError, OverflowError):
                raise HTTPException(
                    status_code=422,
                    detail="Invalid analytics parameters",
                ) from None

            finally:
                db.rollback()

    @router.get("/expenditure")
    def expenditure(
        farm_id: UUID,
        start_date: str = Query(...),
        end_date: str = Query(...),
    ):
        start = validate_date(start_date)
        end = validate_date(end_date)

        return execute(
            farm_id,
            lambda analytics, farm: analytics.expenditure(
                farm, start, end
            ),
        )

    @router.get("/inventory")
    def inventory(farm_id: UUID):
        return execute(
            farm_id,
            lambda analytics, farm: analytics.inventory(farm),
        )

    @router.get("/items/{item_id}/forecast")
    def forecast(
        farm_id: UUID,
        item_id: UUID,
        as_of_date: str = Query(...),
        lookback_days: int = Query(30, ge=7, le=365),
        reorder_days: int = Query(7, ge=1, le=90),
    ):
        as_of = validate_date(as_of_date)

        return execute(
            farm_id,
            lambda analytics, farm: analytics.forecast(
                farm,
                str(item_id),
                as_of,
                lookback_days=lookback_days,
                reorder_days=reorder_days,
            ),
            item_id=item_id,
        )

    @router.get("/items/{item_id}/consumption")
    def consumption(
        farm_id: UUID,
        item_id: UUID,
        start_date: str = Query(...),
        end_date: str = Query(...),
    ):
        start = validate_date(start_date)
        end = validate_date(end_date)

        return execute(
            farm_id,
            lambda analytics, farm: analytics.daily_consumption(
                farm,
                str(item_id),
                start,
                end,
            ),
            item_id=item_id,
        )

    return router