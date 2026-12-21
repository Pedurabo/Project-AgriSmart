# Preventive Care Foundation V010

## Purpose

AGRI-05E1 records professionally supplied preventive
healthcare schedules and their lifecycle.

Supported categories:

- Vaccination.
- Deworming.
- Veterinary follow-up.
- Routine health examination.

AgriSmart does not generate clinical schedules,
recommend medicines, prescribe doses or establish
appropriate treatment intervals.

## Plan scope

Vaccination and deworming require a registered
livestock identity. Follow-ups and health checks
may also be recorded at farm level.

Professional names and instructions are supplied
by users and are not independently verified.

## Lifecycle

Plans are immutable. Changes are represented by
append-only reschedule, completion or cancellation
events.

Rescheduling requires a recorded professional,
new due date and documented reason.

Completed and cancelled plans are terminal.

Inactive livestock plans are excluded from active
care status but may be explicitly cancelled.

## Medication integration

Vaccination and deworming completion requires a
reference to an existing medication administration.

The administration must belong to the same farm
and livestock identity and have the same event date.

An administration may be linked to only one
preventive completion.

Linking an administration does not deduct inventory
again or create another medication expenditure.

The link documents a user-reported association.
It does not independently establish that the medicine
was clinically appropriate for the preventive activity.

Batch completion does not establish individual
coverage of every animal within the batch.

## Remaining requirements

- AGRI-05E2 reminder and alert calculations.
- Secure HTTP endpoints.
- Farmer-facing notification delivery.
- Professional identity and instruction verification.
- Individual attribution within livestock batches.
- Explicit partial completion and multi-administration
  preventive treatment workflows.
- Corrections and amendments.
- Historical livestock population reconstruction.
- Offline synchronization idempotency.

All migration and acceptance tests use synthetic
databases. No live migration is authorized.