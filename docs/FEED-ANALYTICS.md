# Feed Expenditure Analytics and Stock Forecasting

Milestone: AGRI-04D1
Schema: V006

## Financial classification

Purchase expenditure includes purchase receipts only.
Opening stock, harvests, mixed feed and inventory gains
are not purchases.

Feeding and waste costs use existing FIFO issue valuations.

Production batch costs are internal inventory transfers.
They must not be added to purchase expenditure or
recorded depletion costs.

Physical shortages and gains are reported separately.

Recorded depletion cost comprises feeding, waste and
physical inventory shortage costs.

Purchase expenditure represents recorded acquisition cost,
not confirmed cash settlement or supplier payment.

## Inventory

Current inventory valuation uses remaining lot values.
Stock alerts use the existing configured item thresholds.

## Forecasting

Forecasts use recorded feeding and mixing quantities.
Waste and physical corrections are excluded from normal
consumption forecasts.

Default lookback: 30 calendar days.
Supported lookback: 7 to 365 days.
Minimum observation period: 7 days.
Minimum distinct consumption days: 3.
Default reorder coverage: 7 days.

Average daily depletion equals recorded feeding and
mixing grams divided by observed calendar days.

Estimated coverage equals current stock divided by
average daily depletion.

No consumption or insufficient history produces a null
coverage estimate rather than a fabricated forecast.

The observation period begins no earlier than the first
recorded receipt.

Forecasts are estimates, not guaranteed stockout dates.
Stockout periods, seasonal demand, incomplete records,
future purchases and changing livestock requirements
may affect reliability.

Historical forecast dates preceding recorded movements
are rejected because current stock is not historical stock.

## Daily reporting

Daily consumption reports include dates with zero recorded
activity and distinguish feeding, mixing and waste.

Date ranges are inclusive and limited to 3660 days.

## Security and deployment

The analytics engine performs read-only farm-scoped queries.

Authenticated HTTP integration is implemented under AGRI-04D2-R2.
All analytics endpoints use the existing farm-scoped bearer
session policy and explicit read-route allowlist.

No schema migration, production deployment, dependency
installation or live database modification is required.

## Authenticated HTTP API

Base path:

/api/v1/farms/{farm_id}/feed/analytics

All four endpoints use GET.

| Endpoint | Query parameters |
|---|---|
| /expenditure | start_date, end_date |
| /inventory | None |
| /items/{item_id}/forecast | as_of_date, lookback_days, reorder_days |
| /items/{item_id}/consumption | start_date, end_date |

Forecast lookback defaults to 30 days.
Reorder coverage defaults to 7 days.

Dates must use canonical YYYY-MM-DD format.
Farm and item identifiers must be UUIDs.

### Access policy

Owners, workers and viewers may read authorized farm analytics.
Maintainers receive no automatic farm access.
Missing, invalid, expired and revoked sessions are rejected.
Foreign farm and item identifiers are rejected.

### HTTP responses

200: successful analytics response.
401: missing or invalid authentication.
403: authorization denied.
404: farm-scoped resource not found.
422: invalid analytics parameters.

### Read consistency

Analytics queries execute within a database read transaction.
SQLite query-only mode is enabled before analytics execution.
The transaction is closed after each request.

No analytics mutation routes are registered.

Database opening continues to use the existing application
database initialization contract. The analytics query-only
boundary applies after that initialization.

### Route contracts

The original feed management contract contains 15 operations:
eight GET routes and seven POST routes.

The analytics contract contains four additional GET routes.

The combined feed API contains exactly 19 operations:
12 GET routes and seven POST routes.

Independent and combined route-contract tests verify these
boundaries without removing existing security assertions.

### Acceptance

AGRI-04D2-R2 requires live loopback HTTP tests and the complete
existing regression suite to pass using isolated synthetic
databases.

No production database migration or deployment is authorized.