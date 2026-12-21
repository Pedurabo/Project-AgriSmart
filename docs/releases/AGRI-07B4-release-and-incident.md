# AGRI-07B.4 - Debt collection and supplier payments

Release: 0.4.0-dev3
Version code: 7
Database version: 7
Release date: 2026-12-21

## Implemented functionality

- Customer receivables and supplier payables.
- Subsequent partial payments and full settlement.
- Automatic cumulative payment and outstanding balance calculation.
- Payment history, dates, references and notes.
- Farm-scoped payment access.
- Duplicate request and overpayment protection.
- Transactional offline persistence.
- Append-only payment ledger.
- Non-destructive database migration from version 6 to version 7.
- Payment operations do not change livestock population.

## Validation

- 55 distinct automated regression tests passed across multiple runs.
- Samsung physical acceptance: 8 of 8 checks passed.
- Second physical Android device: 5 of 5 final checks passed.
- Both production installations verified at database version 7.
- Original protected database records preserved during migration.
- Database integrity checks passed.
- No foreign key violations reported.

## Historical contact incident

Incident identifier: AGRI-INC-001
Status: OPEN - UNRESOLVED

Previously registered customer and supplier records were reported
missing by the application user.

Investigation included:

- 76 historical database files representing 22 distinct snapshots.
- Historical development scripts and command history.
- Targeted inspection of potentially destructive operations.
- Additional backup candidate inspection.
- Historical QA and instrumentation package assignment verification.

No recoverable historical contact records were identified in the
inspected backups.

The historical cleanup command was associated with isolated QA and
instrumentation package variables. Individual command execution
and production impact could not be conclusively established.

The root cause of the reported missing contacts remains unknown.
The investigation does not establish that the contacts never existed,
nor does it rule out an earlier production data-loss event.

The latest version 6 to version 7 migrations preserved all records
contained in the protected pre-upgrade database snapshots.

No historical contacts were recovered or restored.

## Release disposition

Publication of the validated payment functionality was explicitly
authorized with the historical contact incident documented as
unresolved.

This authorization does not close the incident or represent recovery
of missing records.

Private database backups, raw investigation evidence, personal
contact information and local command histories are retained
outside the public repository.

## Known validation limitations

- Full backup restoration has not been tested.
- No artificial financial transactions were submitted to production.
- Production payment constraint behavior was not retested during
  the database migration.
- The regression results comprise multiple test runs.
- The installed APK is development-signed.
- Independent exact source-to-APK reproducibility was not established.
- Historical contact recovery remains outstanding.

## Continuing safeguards

- Preserve production data before device testing and upgrades.
- Keep automated testing isolated from production packages.
- Never clear or uninstall production applications as test cleanup.
- Verify migrations against protected original records.
- Investigate future contact discrepancies without replacing live data.
- Retain historical incident evidence for any new recovery leads.