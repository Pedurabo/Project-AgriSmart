# ADR-002 — Local-first intelligence and persistence

**Decision:** agreed design direction; implementation, security review and physical-device acceptance pending. Supersedes any interpretation of offline-first that requires a server for routine farm workflows. Existing milestone identifiers and verified V003 backend are retained.

## Operational data and service boundaries

- Android Kotlin/Compose and Room/SQLite: primary local operational store for routine livestock, feed, reproduction, health, accounting, fodder and customer records; local validation, calculations, reminders, reports, listing drafts and local intelligence. The user must be able to continue after network loss and server failure.
- Local domain code must enforce equivalent validation and conservation rules to the backend. Use cross-platform synthetic test vectors for quantities, costs, dates and migrations; no assumption that Python runs on the handset.
- Existing Python/FastAPI and SQLite backend stays intact until a validated migration. Planned self-hosted PostgreSQL server holds synchronized records and centralized marketplace, order allocation, identity, audit and remote backup data. Separate farm and NEXUS project access scopes. Online transactions needing global consistency must show pending/unconfirmed status offline.
- Public storefront, external markets, server analytics and remote administration require connectivity. Private records must not become public listings. Authorized surveillance has separate retention and access controls, not continuous video replication to the phone.
- NEXUS and Jarvis enhance the local application; they must not be required for local unlock or essential daily use.

## Synchronization and recovery

Atomically commit local domain updates and durable outbox entries. Use stable IDs, versioned operations, idempotency keys, authenticated transport and bounded retries with acknowledgement. Retain pending edits through process death, reboot and interrupted sync. Treat device time as informational, not a trusted global ordering mechanism. Use server revision and explicit conflict metadata. Never automatically overwrite conflicting financial, health or stock changes using last-writer-wins; reconcile with an authorized user and audit adjustments. For multi-device inventory and reservations, enforce server-side commitments and surface pending/conflicting offline operations honestly.

Use encrypted protected local storage with Android Keystore-backed keys where supported, bounded offline unlock policy and enrollment, explicit revocation on reconnect, and safe recovery/export. Remote revocation cannot take immediate effect on an offline device. Version and authenticate backups; support encrypted manual export and tested restoration to a replacement handset. Show last successful backup/sync and pending records. The phone may contain unsynchronized data lost if destroyed before backup; never promise zero loss or unlimited uptime.

## On-device agricultural intelligence

Versioned, locally stored agricultural references with sources, attribution, license, region and update date; no unsupported claims. Retrieve from authorized local farm records and vetted references, show source and uncertainty, and offer safe escalation. Deterministic reasoning and local analytics first, then evaluated optional classifiers, forecasting, lightweight vision, and optional quantized language/voice models if measured feasible. Use structured read-only operations by default; no arbitrary generated SQL or arbitrary execution. Consequential writes need confirmation; no independent veterinary diagnosis, medication prescriptions, financial decisions or physical actuator control.

Keep downloaded knowledge and models in app-managed storage, with integrity/version checks and user-approved updates. Avoid always-on model processes. No mandatory external AI provider, commercial SDK or network transfer; optional Jarvis processing must disclose remote transfer, require appropriate authorization, and minimize data. Offline fallback stays functional when remote services fail.

## Device and cost acceptance

Target affordable, low-memory Android handsets. Measure actual memory, storage, latency, battery use, cold start and stability on the farmer's physical device; do not impose unverified device-specific numbers in public source. Establish a private resource budget before model selection. Test normal operations with airplane mode, process death, reboot, intermittent connectivity, duplicate retries, conflicts, interrupted migrations, low storage and backup recovery. No model or voice feature is accepted merely because it downloads or launches.

Target zero new software licensing expenditure. Defer equipment and paid services until funded and authorized. Existing power, data, hosting and maintenance costs remain real.

## Shared NEXUS services

Plan a separately accepted NEXUS Identity service with standard authentication/authorization protocols, reviewed security libraries and scoped sessions; no custom cryptographic primitives. Plan NEXUS Data Centre as a least-privilege administrative layer over mature databases, with explicit approvals for destructive operations, audit and restore tests. No direct production activation, NEXUS changes, network changes or migrations are authorized by this document.

## Release gates

AGRI-ARCH-02 is documentation acceptance only. Preserve V003 and the reported 106/106 backend checkpoint. AGRI-04A remains pending local acceptance even though 122 tests passed in isolated development review. Android, PostgreSQL, synchronization, intelligence and shared infrastructure are planned until each is implemented and independently tested.
