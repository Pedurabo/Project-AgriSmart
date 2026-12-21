# Medication Inventory Foundation V008

## Scope

AGRI-05D1 establishes farm-scoped medicine registration,
suppliers, immutable receipts, batch identification,
expiry reporting and recorded purchase expenditure.

## Measurement

Each medicine has one inventory measurement unit:
microlitre, milligram, tablet, capsule or unit.

Quantities and UGX costs use integers. Strength and
formulation are recorded label information, not dosage
recommendations. No automatic strength conversions
or treatment calculations are implemented.

## Expiry policy

Receipts with an expiry date before acquisition are
rejected. Stock is conservatively classified as expired
on its recorded expiry date.

Expiry reports include received batches that are
expired or approaching expiry within a selected horizon.

Expiry classification alone does not establish whether
a medicine is safe or suitable for administration.

## Accounting

Purchase expenditure records acquisition costs once.
Expired inventory retains its recorded acquisition
value until a future disposal or write-off workflow.

V009 extends the accepted V008 inventory foundation
with immutable administration deductions, historical
remaining balances and exact acquisition-cost allocation.

No aggregate quantity is calculated across medicines
with incompatible measurement units.

## Implemented in AGRI-05D2 (V009)

- Treatment instructions supplied by professionals.
- Actual medication administration.
- Batch-specific stock deduction and cost allocation.
- Prevention of expired-stock administration.
- Duplicate administration prevention.
- Withdrawal period documentation.
- Remaining-stock and treatment-cost reconciliation.

Inventory corrections, disposal, storage-condition
tracking and record amendments remain explicit future
requirements.

This development migration is tested using synthetic
databases only. It does not authorize live migration,
automated diagnosis, prescribing or medicine use.

See TREATMENT-MODEL.md for administration constraints,
withdrawal documentation and outstanding requirements.