# Feed Management Integrated Acceptance

Milestone: AGRI-04E1
Database schema: V006

## Scope

The integrated acceptance suite connects the existing
inventory, recipe production, correction and analytics
registries with authenticated loopback analytics HTTP requests.

All quantities and costs are synthetic test fixtures.

## Financial scenario

| Activity | Quantity (grams) | Cost (UGX) |
|---|---:|---:|
| Maize purchase | 100000 | 200000 |
| Bran purchase | 50000 | 50000 |
| Production inputs | 30000 | 50000 |
| Production output | 28000 | 50000 |
| Production mass loss | 2000 | Capitalized in output |
| Feeding | 14000 | 25000 |
| Waste | 2800 | 5000 |
| Physical shortage | 2800 | 5000 |
| Remaining inventory | 128400 | 215000 |

Financial conservation:

250000 = 215000 + 25000 + 5000 + 5000

Quantity conservation:

150000 = 128400 + 2000 + 14000 + 2800 + 2800

Production transfers are not additional purchases.
Production mass loss is not charged twice because
the input cost remains capitalized in the mixed output.

## Forecast scenario

Observation period: 10 days.
Distinct feeding days: 3.
Recorded feeding quantity: 14000 grams.
Average daily depletion: 1400 grams.
Remaining mixed feed: 8400 grams.
Estimated stock coverage: 6 days.
Reorder threshold: 7 days.

The expected reorder alert is true.

## Integrated verification

- Financial conservation
- Quantity conservation
- Production transfer classification
- Stock coverage forecasting
- Domain and HTTP expenditure parity
- Domain and HTTP inventory parity
- Domain and HTTP forecast parity
- Domain and HTTP daily consumption parity
- Farm isolation and authentication
- Failed transaction preservation
- Persistence after reopening
- Read-only behavior and database integrity

## Acceptance boundary

The lifecycle is constructed through existing domain
registries and read back through authenticated HTTP endpoints.
Individual write endpoints are covered by the existing
feed HTTP acceptance suite.

This is synthetic-data acceptance, not validation against
a live commercial farm.

The acceptance target is 211 passing tests, comprising
199 previously verified tests and 12 integrated tests.

Git publication remains a separate controlled step.
No live database migration or deployment is authorized.