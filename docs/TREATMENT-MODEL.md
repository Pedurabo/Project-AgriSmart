# Veterinary Treatment and Administration V009

## Treatment records

A treatment identifies one farm, livestock identity,
medicine and recorded professional instructions.

Professional names and instructions are supplied by
users. They are not independently credential-verified.

AgriSmart does not diagnose disease, prescribe medicine,
calculate clinical doses or recommend treatment.

## Administration

Each administration records a unique farm-scoped code,
treatment, specific receipt, date, actual quantity,
affected population and responsible person.

The receipt must belong to the same farm and medicine.
Administration cannot precede acquisition or treatment.
Expired stock and insufficient stock are rejected.

Administration history for a receipt is chronological.
Duplicate codes are rejected.

Batch livestock treatment records identify the batch
and affected quantity, not individual animals within it.

## Inventory and accounting

Remaining inventory is derived from immutable receipts
minus immutable medication administration records.

Cumulative integer cost allocation conserves acquisition
cost exactly when a receipt is fully consumed.

Purchase expenditure and medication consumption cost
are separate measures and must not be added together
as if they were independent cash expenditures.

Historical balances include administrations recorded
on or before the requested date.

Expiry reports exclude fully consumed receipts.

## Withdrawal documentation

Meat, milk and egg withdrawal dates may be recorded
from authoritative instructions or qualified professionals.

Missing dates mean unknown or not recorded, never
automatic clearance.

Withdrawal records do not certify food safety or
authorize slaughter, sale or consumption.

## Remaining requirements

- Veterinary instruction verification and provenance.
- Explicit administration timestamps and idempotency keys.
- Treatment amendments and inventory corrections.
- Medicine disposal and storage-condition records.
- Individual attribution within livestock batches.
- Product-specific withdrawal validation and enforcement.
- Secure HTTP APIs, preventive care and health analytics.

The V009 migration is tested with synthetic databases.
No live migration or clinical operation is authorized.