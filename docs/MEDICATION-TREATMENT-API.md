# Medication and Treatment HTTP API

Milestone: AGRI-05F-C
Database schema: V010

## Resource prefix

/api/v1/farms/{farm_id}/veterinary

## Operations

| Method | Suffix |
|---|---|
| GET | /medicines |
| POST | /medicines |
| GET | /suppliers |
| POST | /suppliers |
| GET | /medicines/{medicine_id}/receipts |
| POST | /medicines/{medicine_id}/receipts |
| GET | /medicines/{medicine_id}/inventory |
| GET | /expiry |
| GET | /livestock/{livestock_id}/treatments |
| POST | /livestock/{livestock_id}/treatments |
| GET | /treatments/{treatment_id}/administrations |
| POST | /treatments/{treatment_id}/administrations |
| GET | /livestock/{livestock_id}/withdrawals |
| GET | /expenditure |
| GET | /treatment-expenditure |

## Request fields

Medicine:
code, name, strength, formulation, unit.

Supplier:
name.

Receipt:
supplier_id, receipt_code, batch_number, received_date,
expiry_date, quantity, total_ugx.

Treatment:
medicine_id, code, treatment_date, professional,
instructions, reason.

Administration:
receipt_id, code, administered_date, quantity,
affected_quantity, administered_by, withdrawal_instructions,
and optional meat_withdrawal_until, milk_withdrawal_until,
egg_withdrawal_until.

Inventory requires as_of_date.
Expiry requires as_of_date and accepts horizon_days (0-365).
Expenditure reports require start_date and end_date.

All dates use canonical YYYY-MM-DD notation.
Body quantities and monetary values use strict integers.
Unknown request body fields are rejected.

## Authorization

Existing session authentication and exact route allowlists
apply to all operations.

Owners and workers may perform authorized writes.
Viewers are read-only. Maintainers receive no automatic
farm access.

Referenced medicines, suppliers, receipts, treatments and
livestock are scoped to the authenticated farm.

## Responses

Successful creation returns HTTP 201.
Successful retrieval returns HTTP 200.
Missing or invalid sessions return HTTP 401.
Unauthorized farm or role access returns HTTP 403.
Unavailable scoped resources return HTTP 404.
Domain conflicts return sanitized HTTP 409.
Invalid request input returns HTTP 422.

GET handlers use query-only transactions after the existing
database-opening routine. Security access auditing remains
separate from the veterinary domain database.

## Inventory and expenditure

The existing domain layer remains responsible for expiry
restrictions, stock conservation, immutable records and
cumulative integer acquisition-cost allocation.

Purchase expenditure and medication consumption cost are
separate measures and must not be added as independent
cash expenses.

## Clinical limitations

The API records existing professional instructions and
administrations. It does not prescribe medication, calculate
dosages or recommend treatment.

Withdrawal dates may be unknown. Recorded dates and elapsed
dates do not establish food safety or legal clearance.

Product applicability is not verified by the current schema.
Professional names are supplied attribution, not verified
professional credentials.

Preventive care APIs, reminder APIs, production identity
provisioning and client integration remain separate milestones.
