# Secure Feed Management API

Milestone: AGRI-04C
Database schema: V006

Base path: /api/v1/farms/{farm_id}/feed

## Operations

| Path | GET | POST |
|---|---|---|
| /items | List items | Register item |
| /suppliers | List suppliers | Register supplier |
| /items/{item_id}/stock | Stock and valuation | None |
| /items/{item_id}/receipts | Receipt history | Receive stock |
| /items/{item_id}/issues | Issue history | Issue stock |
| /recipes | Recipes and ingredients | Register recipe |
| /batches | Production history | Record production |
| /items/{item_id}/corrections | Correction history | Correct stock |

## Request contracts

Item: code, name, low_stock_grams.
Supplier: name.
Receipt: received_date, quantity_grams, total_ugx, source, supplier_id.
Issue: issue_date, quantity_grams, purpose, notes.
Recipe: name, output_item_id, ingredients.
Batch: recipe_id, code, mix_date, output_grams, multiplier.
Correction: code, counted_date, expected_grams, observed_grams,
reason, gain_value_ugx.

Ingredient mappings use item UUID keys and positive integer grams.
Dates use YYYY-MM-DD.
All quantities use integer grams.
All costs use integer UGX.
Unexpected fields are rejected.

Receipt sources: purchase, opening, harvest.
Issue purposes: feeding, waste.

Internal mix and adjustment operations cannot be forged through
ordinary receipt or issue endpoints.

## Access policy

Existing farm-scoped bearer sessions and access auditing apply.

Owner: read and write.
Worker: read and write.
Viewer: read only.
Maintainer: no automatic farm access.

Explicit route allowlists contain eight reads and seven writes.
Cross-farm identifiers are rejected.

## Responses

200: successful read.
201: successful creation.
401: authentication required.
403: access denied.
404: farm-scoped resource not found.
409: domain operation rejected.
422: invalid request.

FIFO allocation, transaction atomicity, stock correction history
and production costing remain implemented in the core registries.

## Deployment boundary

Local-development API only.
No public production deployment is authorized by this milestone.
Production identity, transport security, request limits, pagination
and mutation-level actor accountability require further acceptance.