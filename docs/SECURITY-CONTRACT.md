# AgriSmart Security Contract V001

## Development scope

This checkpoint implements local session validation,
farm-scoped permissions and access-decision auditing.

## Safeguards

- Fail-closed application factory
- Random opaque session identifiers
- Hashed session storage
- Session expiry and revocation
- Explicit read/write route permissions
- Farm-specific access restrictions
- No automatic NEXUS maintainer access
- No public session-issuance endpoint
- No public farm provisioning endpoint

Unauthenticated application construction is available
only through an explicit development-test option.

## Production prerequisites

- Approved identity and device enrolment.
- HTTPS or validated authenticated private transport.
- Android secure credential storage.
- Sign-in, logout and session renewal workflows.
- Administrative provisioning and permission review.
- Protected database permissions.
- Audit retention and mutation-level accountability.
- Dependency and licence review.
- Security and load testing.
- Backup and restoration acceptance.

The local session fixture is not a complete
production identity management system.

Do not expose this development service publicly.

No real credentials or farm records are committed.