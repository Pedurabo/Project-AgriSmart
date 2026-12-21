# Animal Health HTTP API

Milestone: AGRI-05F-B
Database schema: V010

## Resource prefix

/api/v1/farms/{farm_id}/livestock/{livestock_id}/health

## Operations

| Method | Suffix | Purpose |
|---|---|---|
| GET | /visits | Veterinary visit history |
| POST | /visits | Record veterinary visit |
| GET | /observations | Health observation history |
| POST | /observations | Record health observation |
| GET | /isolation | Isolation event history |
| POST | /isolation | Record isolate or release |
| GET | /isolation/status | Current recorded isolation status |
| GET | /mortality | Mortality documentation history |
| POST | /mortality | Document existing death event |

## Security

The existing secure application factory provides session
authentication, exact route allowlists, role authorization,
farm scoping and access audit records.

Owners and workers may read and write. Viewers may read.
Maintainers have no automatic farm access.

Resource lookups are constrained by farm and livestock identity.
Foreign livestock identifiers are not disclosed.

GET handlers use query-only database snapshots after the
existing database-opening routine. The security audit database
continues recording access decisions.

## Input contracts

Visits:
- visit_date
- professional
- observations
- cost_ugx (nonnegative integer, default zero)

Observations:
- observed_date
- symptoms
- recorded_by
- affected_quantity (positive integer, default one)

Isolation:
- event_date
- action (isolate or release)
- reason

Mortality:
- death_event_id
- recorded_date
- cause
- confirmation_status (unknown, suspected or confirmed)
- recorded_by
- professional (required by domain for confirmed status)

Dates use canonical YYYY-MM-DD. Resource identifiers use UUIDs.
Unknown body fields are rejected. Integer inputs are strict.

## Responses

Successful POST: HTTP 201 with record id.
History GET: HTTP 200 with items array.
Isolation status GET: HTTP 200 with domain status object.

401: missing or invalid session.
403: insufficient role or farm authorization.
404: unavailable scoped resource.
409: sanitized domain conflict.
422: invalid request input.

## Clinical and operational limitations

Records are descriptive, not automated veterinary diagnoses.
Professional and recorded-by names are supplied record fields,
not verified professional credentials or authenticated identities.

Isolation records do not operate physical equipment or prove
physical segregation. Mortality documentation references an
existing death event and does not deduct livestock twice.

Existing domain restrictions on chronology, active livestock,
immutable records and mortality confirmation remain enforced.

Medication, treatment, preventive care, reminder HTTP endpoints,
production identity provisioning and client integration are
outside this implementation batch.
