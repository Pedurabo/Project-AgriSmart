# AgriSmart Livestock Data Model V001

## Implemented entities

- Farms
- Housing
- Individual livestock
- Livestock batches
- Livestock event history

## Engineering safeguards

- UUID-based record identifiers
- Unique livestock codes within each farm
- Transactional stock movements
- Non-negative livestock quantities
- Foreign-key integrity
- Farm-scoped records
- Persisted event history
- Versioned schema

## Registration policy

Individual animals cannot also be counted as members
of a registered batch.

Automated batch-to-individual transfer is not yet
implemented.

## Pending extensions

- Breeding and pregnancy
- Birth and lineage
- Feed expenditure
- Veterinary records
- Commercial orders
- User authorisation
- Remote synchronisation
- FastAPI integration

Synthetic development records only.