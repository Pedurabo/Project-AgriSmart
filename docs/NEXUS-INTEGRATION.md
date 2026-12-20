# AgriSmart and NEXUS Integration

## Product ownership

AgriSmart is an independently usable farming and
business management application.

NEXUS provides authorised administration, diagnostics,
maintenance, health monitoring and shared intelligence.

NEXUS is not required for offline farm operations.

## Jarvis

Reuse the existing Jarvis intelligence engine through
a versioned adapter.

Do not copy private Jarvis source code into the public
AgriSmart repository.

Do not create a duplicate intelligence runtime unless
an evidence-based architectural review requires it.

Existing NEXUS conversation and intelligence routes
must be inspected and tested before integration.

## Trust boundaries

- Farm owner controls access to farm records.
- Administrative permissions are explicitly granted.
- Customer accounts cannot access internal records.
- Surveillance is restricted to authorised farm areas.
- Public storefront and private administration are separate.
- No unrestricted cross-project data sharing.
- Every privileged operation requires an audit record.

## Failure isolation

- Jarvis failure must not block livestock registration.
- NEXUS failure must not block offline farm operations.
- Synchronisation uses durable local pending records.
- Failed requests use bounded retry and backoff.
- No direct cross-project database access.
- No automatic network reconfiguration.

Integration status: proposed; runtime validation pending.