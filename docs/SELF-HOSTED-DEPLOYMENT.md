# Self-hosted Deployment Requirements

## Initial infrastructure

- Approximately 20 initial users.
- One existing Windows host.
- No paid cloud hosting.
- No mandatory commercial runtime services.
- Modular monolith architecture.
- Shared Jarvis intelligence service.
- Dedicated AgriSmart data ownership.

## Android

- Kotlin and Jetpack Compose.
- Room and SQLite.
- Signed APK distributed directly to authorised devices.
- Offline-first records and local reminders.
- Durable outbox and versioned synchronisation.
- Conflict handling and duplicate prevention.

## Backend

- Python and FastAPI.
- SQLite for local development.
- PostgreSQL for central deployment.
- Versioned database migrations.
- Authenticated and encrypted communication.

## Service operation

Essential services must operate independently of an
open development terminal.

Required before production activation:

- Least-privilege background service identities.
- Automatic startup and controlled recovery.
- Health checks and dependency supervision.
- Restart and resource limits.
- Verified backups and restore testing.
- Local storage quotas and monitoring.
- Signed Android releases and rollback planning.

## Availability

Continuous availability is an engineering objective,
not an unconditional guarantee.

Offline Android operations must remain available when
the central server or internet connection is unavailable.

Remote connectivity and public storefront exposure
require separately approved network validation.

## Scalability

Scale according to measured CPU, memory, storage,
concurrency, latency and network utilisation.

Do not introduce additional servers, containers or
distributed infrastructure without a demonstrated need.

## Dependency governance

Maintain an inventory of dependencies, versions and
licences. Prefer suitable open-source components.

Review third-party models and weights separately.

No dependency installation or service activation is
authorised by this document.