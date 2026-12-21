# AGRI-06C Financial HTTP API

## Scope

Owner-only financial accounting over the existing
AgriSmart authenticated HTTP application.

Schema V011 and the published accounting engine are
preserved.

## Authentication

All financial endpoints require a valid bearer session
with the owner role and matching farm scope.

Actor identity is obtained from the authorized session.
Clients cannot supply or override actor, role or farm scope
through journal request bodies.

Workers, viewers, maintainers and owners of other farms
cannot access financial records.

Financial routes fail closed in insecure development mode.

## Endpoints

Prefix: /api/v1/farms/{farm_id}/accounting

| Method | Path | Success |
|---|---|---|
| GET | /accounts | 200 |
| GET | /journals | 200 |
| GET | /journals/{journal_id} | 200 |
| POST | /journals | 201 |
| POST | /journals/{journal_id}/reverse | 201 |
| GET | /trial-balance | 200 |

## Journal creation

Required fields:

- day: canonical YYYY-MM-DD
- source: unique farm-scoped reference
- memo: nonempty description
- lines: between 2 and 30 account lines

Each line contains code and amount_ugx.

Amounts are strict nonzero integers.
Positive amounts represent debits.
Negative amounts represent credits.
Account codes must be distinct and recognized.
The complete journal must balance.

Example JSON request:

    {
      "day": "2026-01-01",
      "source": "capital:1",
      "memo": "Owner capital contribution",
      "lines": [
        {"code": "1000", "amount_ugx": 100000},
        {"code": "3000", "amount_ugx": -100000}
      ]
    }

## Journal history

Listing supports limit and offset.

Default limit: 50.
Maximum limit: 200.
Default offset: 0.

Results include items, total, limit and offset.
Ordering is descending journal day and identifier.

## Reversal

Required fields: day, source and reason.

Reversal lines are derived from the original journal.
The existing engine enforces reversal integrity.

Posted records are not edited or deleted.

## Trial balance

Required query parameter: through=YYYY-MM-DD.

Returns currency, through, debit_ugx, credit_ugx
and balances for all 30 standard accounts.

## Errors

- 401: missing, invalid, expired or revoked authentication
- 403: unauthorized role or farm scope
- 404: missing farm-scoped resource
- 409: accounting integrity conflict
- 422: invalid request or accounting parameters

## Verification

Live HTTP tests use localhost Uvicorn servers and
temporary synthetic SQLite databases.

Production data, services and network configuration
are not modified by the acceptance workflow.

Accounting periods, financial closing, automatic
operational journals, historical backfill and integrated
client reporting remain subsequent milestones.

## V012 accounting periods

Four owner-only period management endpoints extend the
original six financial HTTP endpoints.

See [Accounting periods](ACCOUNTING-PERIODS.md) for the
closing rules, endpoints and deployment limitations.

## Structured financial provenance

See [ACCOUNTING-PROVENANCE.md](ACCOUNTING-PROVENANCE.md) for V013 source verification and provenance endpoints.
