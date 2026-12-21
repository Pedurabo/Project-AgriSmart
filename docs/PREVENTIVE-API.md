# Preventive care and reminder HTTP API

## Scope

The preventive care API exposes authenticated scheduling,
recorded completion, cancellation, history and descriptive reminders.

Schema version remains V010.

## Base path

`/api/v1/farms/{farm_id}/veterinary/preventive`

## Authorization

| Role | Read | Write |
| --- | --- | --- |
| Owner | Yes | Yes |
| Worker | Yes | Yes |
| Viewer | Yes | No |
| Maintainer | No | No |

All operations require a valid farm-scoped session.

## Operations

| Method | Path | Purpose |
| --- | --- | --- |
| GET | /plans | List preventive plans |
| POST | /plans | Register a plan |
| GET | /plans/{plan_id} | Retrieve current state |
| GET | /plans/{plan_id}/history | Retrieve event history |
| POST | /plans/{plan_id}/reschedule | Record a revised date |
| POST | /plans/{plan_id}/complete | Record completion |
| POST | /plans/{plan_id}/cancel | Record cancellation |
| GET | /reminders | Generate a descriptive reminder report |

## Plan registration

Required fields include code, category, title, planned_date,
due_date, professional and instructions.

The livestock_id field is optional for eligible farm-level activities.

Supported categories include:

- vaccination
- deworming
- veterinary_followup
- health_check

Vaccination and deworming require livestock identity.

## Lifecycle events

Every event records code, event_date and recorded_by.

Rescheduling also records new_due_date, professional and reason.

Cancellation records the reason.

Completion records notes and any required administration_id.

The recorded name is supplied by the caller.
Session authentication is maintained independently.

Medication-related completion requires an existing qualifying
administration for the same farm, animal and event date.

Completion does not deduct medication inventory a second time.

Closed plans reject subsequent lifecycle events.

## Reminder reporting

The as_of_date parameter is required.

| Parameter | Default | Range |
| --- | --- | --- |
| horizon_days | 30 | 0-365 |
| observation_days | 7 | 0-365 |

All dates use YYYY-MM-DD.

The report uses current recorded livestock populations and
events through the supplied reporting date.

Reminder statuses include upcoming, due and overdue.

Completed and cancelled preventive activities are excluded
from applicable subsequent reminders.

## Response codes

| HTTP status | Meaning |
| --- | --- |
| 200 | Read successful |
| 201 | Record created |
| 401 | Authentication required |
| 403 | Access denied |
| 404 | Scoped resource unavailable |
| 409 | Conflicting domain record |
| 422 | Invalid request |

## Operational limitations

The API provides descriptive farm records.

It does not issue veterinary diagnoses, prescriptions,
food safety clearance or automatic notification delivery.

All reminder calculations remain local.

## Acceptance

The HTTP acceptance suite uses isolated synthetic databases
and authenticated loopback requests.

The implementation retains schema V010 and existing domain
transaction boundaries.
