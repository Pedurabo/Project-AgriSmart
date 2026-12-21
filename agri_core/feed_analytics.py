"""Read-only feed financial analytics and stock forecasting."""

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from agri_core.adjustment import AdjustmentRegistry
from agri_core.feed import day


MAX_REPORT_DAYS = 3660
MAX_FORECAST_DAYS = 365
MIN_FORECAST_DAYS = 7
MIN_ACTIVE_DAYS = 3


def canonical_date(value):
    return date.fromisoformat(day(value))


def date_range(start_date, end_date):
    start = canonical_date(start_date)
    end = canonical_date(end_date)

    if end < start:
        raise ValueError("End date precedes start date")

    days = (end - start).days + 1

    if days > MAX_REPORT_DAYS:
        raise ValueError("Reporting period exceeds supported limit")

    return start, end, days


def rounded(value):
    return float(
        Decimal(value).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    )


class FeedAnalytics:
    def __init__(self, db):
        self.db = db
        self.registry = AdjustmentRegistry(db)

    def _ensure_farm(self, farm_id):
        row = self.db.execute(
            "SELECT 1 FROM farms WHERE id=?",
            (farm_id,),
        ).fetchone()

        if row is None:
            raise ValueError("Farm not found")

    def _ensure_item(self, farm_id, item_id):
        row = self.db.execute(
            """SELECT * FROM feed_items
               WHERE farm_id=? AND id=?""",
            (farm_id, item_id),
        ).fetchone()

        if row is None:
            raise ValueError("Feed item not found")

        return dict(row)

    def expenditure(self, farm_id, start_date, end_date):
        start, end, days = date_range(start_date, end_date)
        self._ensure_farm(farm_id)

        start_text = start.isoformat()
        end_text = end.isoformat()

        totals = {
            "purchase_expenditure_ugx": 0,
            "feeding_cost_ugx": 0,
            "waste_cost_ugx": 0,
            "production_transfer_cost_ugx": 0,
            "inventory_loss_ugx": 0,
            "inventory_gain_ugx": 0,
            "feeding_grams": 0,
            "waste_grams": 0,
            "production_input_grams": 0,
            "production_output_grams": 0,
            "production_loss_grams": 0,
        }

        items = []

        for item in self.registry.list_items(farm_id):
            identifier = item["id"]

            report = {
                "item_id": identifier,
                "code": item["code"],
                "name": item["name"],
                "purchase_expenditure_ugx": 0,
                "feeding_cost_ugx": 0,
                "waste_cost_ugx": 0,
                "inventory_loss_ugx": 0,
                "inventory_gain_ugx": 0,
                "feeding_grams": 0,
                "waste_grams": 0,
            }

            for receipt in self.registry.receipts(
                farm_id, identifier
            ):
                if not (
                    start_text <= receipt["received_date"] <= end_text
                ):
                    continue

                if receipt["source"] == "purchase":
                    report["purchase_expenditure_ugx"] += (
                        receipt["total_ugx"]
                    )

            for issue in self.registry.history(
                farm_id, identifier
            ):
                if not (
                    start_text <= issue["issue_date"] <= end_text
                ):
                    continue

                if issue["purpose"] == "feeding":
                    report["feeding_grams"] += issue["quantity_grams"]
                    report["feeding_cost_ugx"] += issue["cost_ugx"]

                elif issue["purpose"] == "waste":
                    report["waste_grams"] += issue["quantity_grams"]
                    report["waste_cost_ugx"] += issue["cost_ugx"]

            for correction in self.registry.corrections(
                farm_id, identifier
            ):
                if not (
                    start_text <= correction["counted_date"] <= end_text
                ):
                    continue

                if correction["delta_grams"] < 0:
                    report["inventory_loss_ugx"] += (
                        correction["cost_ugx"]
                    )
                else:
                    report["inventory_gain_ugx"] += (
                        correction["cost_ugx"]
                    )

            for key in totals:
                if key in report:
                    totals[key] += report[key]

            items.append(report)

        for batch in self.registry.batches(farm_id):
            if not (
                start_text <= batch["mix_date"] <= end_text
            ):
                continue

            totals["production_transfer_cost_ugx"] += (
                batch["cost_ugx"]
            )

            totals["production_input_grams"] += batch["input_grams"]
            totals["production_output_grams"] += batch["output_grams"]
            totals["production_loss_grams"] += batch["loss_grams"]

        totals["recorded_depletion_cost_ugx"] = (
            totals["feeding_cost_ugx"]
            + totals["waste_cost_ugx"]
            + totals["inventory_loss_ugx"]
        )

        return {
            "farm_id": farm_id,
            "start_date": start_text,
            "end_date": end_text,
            "period_days": days,
            "currency": "UGX",
            "totals": totals,
            "items": items,
        }

    def inventory(self, farm_id):
        self._ensure_farm(farm_id)

        items = []
        total_value = 0
        low_stock_count = 0

        for item in self.registry.list_items(farm_id):
            stock = self.registry.stock(farm_id, item["id"])

            total_value += stock["value_ugx"]

            if stock["low_stock"]:
                low_stock_count += 1

            items.append({
                "item_id": item["id"],
                "code": item["code"],
                "name": item["name"],
                "low_stock_grams": item["low_stock_grams"],
                **stock,
            })

        return {
            "farm_id": farm_id,
            "currency": "UGX",
            "item_count": len(items),
            "low_stock_count": low_stock_count,
            "inventory_value_ugx": total_value,
            "items": items,
        }

    def forecast(
        self,
        farm_id,
        item_id,
        as_of_date,
        lookback_days=30,
        reorder_days=7,
    ):
        self._ensure_farm(farm_id)
        item = self._ensure_item(farm_id, item_id)
        as_of = canonical_date(as_of_date)

        if (
            type(lookback_days) is not int
            or not MIN_FORECAST_DAYS <= lookback_days <= MAX_FORECAST_DAYS
        ):
            raise ValueError("Invalid forecast lookback")

        if (
            type(reorder_days) is not int
            or not 1 <= reorder_days <= 90
        ):
            raise ValueError("Invalid reorder horizon")

        start = as_of - timedelta(days=lookback_days - 1)
        start_text = start.isoformat()
        end_text = as_of.isoformat()

        receipts = self.registry.receipts(farm_id, item_id)
        issues = self.registry.history(farm_id, item_id)

        # Current inventory cannot be used to reconstruct an
        # earlier historical forecast if later movements exist.
        if any(
            row["received_date"] > end_text for row in receipts
        ) or any(
            row["issue_date"] > end_text for row in issues
        ):
            raise ValueError(
                "Forecast date precedes recorded stock movements"
            )

        stock = self.registry.stock(farm_id, item_id)

        feeding_grams = 0
        mixing_grams = 0
        active_dates = set()

        for issue in issues:
            issue_date = issue["issue_date"]

            if not start_text <= issue_date <= end_text:
                continue

            if issue["purpose"] == "feeding":
                feeding_grams += issue["quantity_grams"]
                active_dates.add(issue_date)

            elif issue["purpose"] == "mix":
                mixing_grams += issue["quantity_grams"]
                active_dates.add(issue_date)

        depletion = feeding_grams + mixing_grams

        first_receipt = min(
            (row["received_date"] for row in receipts),
            default=None,
        )

        observed_days = 0

        if first_receipt is not None:
            observation_start = max(
                start,
                canonical_date(first_receipt),
            )

            observed_days = max(
                0,
                (as_of - observation_start).days + 1,
            )

        result = {
            "farm_id": farm_id,
            "item_id": item_id,
            "name": item["name"],
            "as_of_date": end_text,
            "lookback_days": lookback_days,
            "observed_days": observed_days,
            "active_consumption_days": len(active_dates),
            "feeding_grams": feeding_grams,
            "mixing_grams": mixing_grams,
            "recorded_depletion_grams": depletion,
            "stock_grams": stock["quantity_grams"],
            "stock_value_ugx": stock["value_ugx"],
            "low_stock": stock["low_stock"],
            "average_daily_depletion_grams": None,
            "estimated_days_remaining": None,
            "forecast_status": "insufficient_history",
            "reorder_days": reorder_days,
            "reorder_alert": stock["low_stock"],
        }

        if observed_days < MIN_FORECAST_DAYS:
            return result

        if depletion == 0:
            result["forecast_status"] = "no_recorded_consumption"
            return result

        if len(active_dates) < MIN_ACTIVE_DAYS:
            return result

        rate = Decimal(depletion) / Decimal(observed_days)
        coverage = Decimal(stock["quantity_grams"]) / rate

        result.update(
            average_daily_depletion_grams=rounded(rate),
            estimated_days_remaining=rounded(coverage),
            forecast_status="estimated",
            reorder_alert=(
                stock["low_stock"]
                or coverage <= Decimal(reorder_days)
            ),
        )

        return result

    def daily_consumption(
        self,
        farm_id,
        item_id,
        start_date,
        end_date,
    ):
        self._ensure_farm(farm_id)
        self._ensure_item(farm_id, item_id)

        start, end, days = date_range(start_date, end_date)

        records = {}

        for offset in range(days):
            current = (start + timedelta(days=offset)).isoformat()

            records[current] = {
                "date": current,
                "feeding_grams": 0,
                "feeding_cost_ugx": 0,
                "mixing_grams": 0,
                "waste_grams": 0,
                "waste_cost_ugx": 0,
            }

        for issue in self.registry.history(farm_id, item_id):
            current = issue["issue_date"]

            if current not in records:
                continue

            row = records[current]
            purpose = issue["purpose"]

            if purpose == "feeding":
                row["feeding_grams"] += issue["quantity_grams"]
                row["feeding_cost_ugx"] += issue["cost_ugx"]

            elif purpose == "mix":
                row["mixing_grams"] += issue["quantity_grams"]

            elif purpose == "waste":
                row["waste_grams"] += issue["quantity_grams"]
                row["waste_cost_ugx"] += issue["cost_ugx"]

        return {
            "farm_id": farm_id,
            "item_id": item_id,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "period_days": days,
            "items": list(records.values()),
        }