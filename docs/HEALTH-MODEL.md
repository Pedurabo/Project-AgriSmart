# AgriSmart Animal Health Model V007

## Development scope

- Farm-scoped veterinary visits and recorded costs in UGX.
- Recorded symptoms and affected livestock quantities.
- Isolation and release history.
- Mortality documentation linked to existing death events.
- Immutable health records and transactional writes.
- Existing livestock identities and population accounting.

## Boundaries

Health observations are descriptive, not automated diagnoses.

Professional names are supplied by the record creator;
they are not independently verified professional credentials.

Isolation applies to the complete registered livestock
identity, including a batch when a batch is selected.
It does not physically move animals or activate hardware.

An exhausted livestock identity is no longer actively
isolated, but its historical isolation events remain.

Mortality documentation does not create another death
event or deduct livestock quantities. One documentation
record is permitted per existing death event.

Known birth dates constrain health record dates.
Mortality documentation cannot precede the stored death
event's creation date, which is not necessarily the
actual biological date of death.

Historical amendments, partial-batch isolation, individual
attribution within batches and subsequent confirmation
revisions require explicit future workflows.

## Pending implementation

- Medication inventory and treatment records.
- Professional-supplied preventive care schedules.
- Authenticated veterinary HTTP routes.
- Descriptive health and expenditure analytics.
- Integrated acceptance and publication.

No live migration or production deployment is established
by this development milestone.