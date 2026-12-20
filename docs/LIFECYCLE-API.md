# AgriSmart Lifecycle API and Analytics

Milestone: AGRI-03D
Database schema: V003

## Lifecycle routes

Under /api/v1/farms/{farm_id}/livestock/{livestock_id}:

- GET and POST /weaning
- GET and POST /weights
- GET and POST /transfers
- GET and POST /market-readiness
- GET /age?as_of=YYYY-MM-DD

## Analytics route

GET /api/v1/farms/{farm_id}/analytics/reproduction

Provides whole-history descriptive statistics for pigs,
cattle and goats, including:

- Current population.
- Pregnancy status.
- Recorded live births and stillbirths.
- Recorded livestock arrivals.
- Batch-to-individual transfer counts.

Transferred animal registrations are excluded from
new-arrival statistics to prevent double counting.

## Permissions

Owners and workers can read and write.
Viewers have read access only.
Maintainers cannot access farm records.

## Limitations

These statistics describe recorded history.
They do not predict biological outcomes, establish veterinary
fitness, or certify animals as eligible for sale.

Production TLS, device enrolment, offline synchronization,
Android integration and Jarvis analytics remain pending.