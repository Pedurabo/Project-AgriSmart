# AGRI-06D: Accounting periods and financial closing

Schema V012 introduces farm-scoped accounting periods and
separate immutable closure records.

## Rules

- Inclusive canonical calendar dates.
- No overlapping periods within the same farm.
- Owner-only creation, retrieval and closing.
- Closing records retain actor, reason and timestamp.
- Period definitions and closure records are immutable.
- Duplicate closure is prohibited.
- Database triggers reject posting into closed periods.
- Reversals follow the same posting-date restrictions.
- Failed posting rolls back the complete journal transaction.
- Existing journal entries and account definitions are preserved.
- Historical trial balances remain available.
- Unconfigured dates remain postable for compatibility.

## HTTP endpoints

Prefix: /api/v1/farms/{farm_id}/accounting

| Method | Route | Success |
|---|---|---|
| POST | /periods | 201 |
| GET | /periods | 200 |
| GET | /periods/{period_id} | 200 |
| POST | /periods/{period_id}/close | 200 |

Creation requires starts_on and ends_on.
Closing requires a nonempty reason.

The existing authenticated farm-owner security boundary applies.

## Limitations

This milestone provides an operational posting lock, not
statutory year-end closing or tax accounting.

No automatic retained-earnings transfer, opening balance,
depreciation or accrual is generated.

Mandatory period coverage and future-period closing restrictions
are not implemented.

Database triggers protect ordinary SQL operations, not a
privileged administrator able to change the database schema.

Production migration requires a separately approved backup
and deployment procedure.
