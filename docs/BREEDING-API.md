# AgriSmart Breeding API

Milestone: AGRI-03B

## Endpoints

- POST /api/v1/farms/{farm_id}/pregnancies
- GET /api/v1/farms/{farm_id}/pregnancies
- POST /api/v1/farms/{farm_id}/pregnancies/{pregnancy_id}/birth
- POST /api/v1/farms/{farm_id}/pregnancies/{pregnancy_id}/end
- GET /api/v1/farms/{farm_id}/births

## Access control

Owners and workers can read and write.
Viewers have read-only access.
Maintainers have no farm-data access.

All operations are farm-scoped.

## Acceptance

Synthetic data and authenticated loopback HTTP tests.

Production deployment, device enrolment, encrypted
transport and offline synchronization remain pending.