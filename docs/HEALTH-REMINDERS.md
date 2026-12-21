# Health Reminder and Alert Engine

## Scope

AGRI-05E2 introduces a read-only descriptive reminder engine
using the accepted V010 animal health, medication, treatment
and preventive care records.

No additional database migration is required.

## Interface

HealthReminderEngine(db).report(
    farm_id,
    as_of_date,
    horizon_days=30,
    observation_days=7
)

Dates must use canonical YYYY-MM-DD notation.

Both configurable windows accept integers from zero to 365.
These are reporting preferences, not clinical schedules.

The engine returns deterministic farm-scoped alert identifiers,
source record references, categories, statuses, dates and counts.

## Preventive care

Supported categories:

- Vaccination.
- Deworming.
- Veterinary follow-up.
- Health check.

Only professionally attributed recorded schedules are used.

Due dates before the report date are overdue.
Due dates equal to the report date are due.
Future due dates within the inclusive horizon are upcoming.

Completed and cancelled plans are excluded when their terminal
events occur on or before the report date.

Future plans and future lifecycle events are excluded.

Rescheduling uses the latest applicable recorded event.

Inactive livestock suppress preventive reminders.
Farm-level plans remain supported.

## Medication expiry

The existing medication expiry report is reused.

Only receipts recorded by the report date are considered.
Remaining quantity and acquisition value account for medication
administrations recorded by that date.

Exhausted receipts do not produce expiry alerts.

Expiry on the report date is classified as expired, following
the existing conservative inventory policy.

## Withdrawal records

Every recorded administration is reviewed separately.

Null withdrawal dates remain unknown.
A recorded date equal to or after the report date is classified
as a recorded active restriction.
An elapsed date requires review and is never clearance.

V010 does not explicitly distinguish unknown from not applicable
for each animal product. All three existing product fields are
preserved without inferring applicability from livestock species.

Withdrawal records remain visible after livestock exit.

No record or report establishes food safety, legal compliance,
or permission to sell or consume animal products.

## Isolation

The latest isolation event on or before the report date is used.

A recorded isolation without a subsequent applicable release
produces an alert for currently active livestock.

The alert describes a recorded state, not a verified physical
location or clinical isolation requirement.

## Health observations

Recorded observations inside the inclusive date window produce
review alerts for currently active livestock.

The observation window is a lookback offset, so a seven-day
offset includes the report date and the preceding seven dates.

Symptoms are preserved as recorded. No diagnosis or urgency
classification is generated.

The existing schema has no observation-resolution workflow.
An observation alert therefore does not prove that symptoms
remain present or that treatment is required.

## Historical limitations

Event and inventory calculations use recorded effective dates.

Livestock activity uses the current recorded population because
a complete historical population reconstruction is unavailable.

Reports are not historical audit snapshots of what was known
on the selected date. Backdated records may change results.

## Safety and security

The engine performs no writes and does not administer medication,
alter livestock records, prescribe treatment, generate clinical
schedules, or authorize food consumption.

Farm scoping is enforced at the domain layer. Authentication
and role authorization remain the responsibility of AGRI-05F.

Professional names are recorded attribution, not verified
professional credentials.

No notification is sent by this engine.

## Remaining work

- Secure veterinary HTTP APIs.
- Descriptive health and expenditure analytics.
- Integrated acceptance and approved publication.
- Android and web reminder presentation.
- Notification delivery and user preferences.
- Explicit product applicability and withdrawal verification.
- Observation resolution and record amendments.
- Historical population reconstruction.
