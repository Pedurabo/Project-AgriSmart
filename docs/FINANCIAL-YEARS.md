# Financial year foundation

## Schema V014

Financial years are explicit farm-specific date ranges.

Definitions are immutable. Inclusive date ranges cannot overlap
within a farm. Adjacent financial years are permitted.

The FinancialYears domain service uses the existing Ledger owner
authorization and farm validation.

Supported domain operations:

- create(starts_on, ends_on)
- get(identifier)
- list(limit, offset)
- containing(when)

No financial years are generated automatically during migration.
Existing journals, accounting periods and provenance are preserved.

This milestone does not finalize financial years, reopen accounting
periods, create closing journals, expose new HTTP endpoints or
transfer balances into retained earnings.

Statutory compliance is not established by this foundation.


## Domain acceptance and referential integrity

Financial year records reference registered farms through a
database foreign key. Unknown farm identifiers cannot be used
to create orphan financial years through direct SQL when
foreign key enforcement is enabled.

Domain acceptance covers owner authorization, farm isolation,
creation, retrieval, pagination, date boundaries, transaction
atomicity, persistence and V013 migration preservation.

V014 remains a development migration until the complete
financial closing implementation is accepted and published.
