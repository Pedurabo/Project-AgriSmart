# Revised AgriSmart Development Roadmap

Existing milestone identifiers remain stable.

## Foundation and livestock

- AGRI-01: Repository foundation
- AGRI-01E: NEXUS and self-hosted architecture
- AGRI-ARCH-02: [Local-first intelligence and persistence decision](ADR-002-LOCAL-FIRST-INTELLIGENCE.md); documentation only
- AGRI-02: Livestock database and API
- AGRI-03: Breeding and reproduction
- AGRI-04: Feeding and inventory
- AGRI-05: Animal health and veterinary records
- AGRI-06: Farm accounting

## Applications and business operations

- AGRI-07: Standalone Android application
- AGRI-07A: Local durable outbox, synchronisation and recovery
- AGRI-07B: Private guided onboarding and early pilot
- AGRI-07C: Local domain parity, disconnected operations and migration
- AGRI-08: Farm management web dashboard
- AGRI-08A: Public online storefront
- AGRI-08B: Orders and livestock reservations
- AGRI-08C: Customer and supplier management
- AGRI-08D: Approved external commerce integration

## Agriculture and infrastructure

- AGRI-09: Fodder production and plantation management
- AGRI-10: IoT and irrigation
- AGRI-11: Authorised farm security and surveillance
- AGRI-12: Jarvis agriculture adapter
- AGRI-12A: Agricultural decision-support knowledge
- AGRI-12B: Data-driven forecasting and model evaluation
- AGRI-12C: NEXUS operational integration
- AGRI-12D: Service health and maintenance automation
- AGRI-12E: Backup, recovery and security assurance
- AGRI-12F: Versioned offline agricultural knowledge library; provenance, licensing, scope and expiry metadata.
- AGRI-12G: Local rule and statistical engine; record-grounded answers and deterministic reminders.
- AGRI-12H: Local farm query interpreter, structured intents and safe read-only queries; no unrestricted generated SQL.
- AGRI-12I: Lightweight forecasting/classification with evaluated accuracy and uncertainty.
- AGRI-12J: Optional on-device image assistance; validate on representative inputs; no autonomous diagnosis.
- AGRI-12K: Optional quantized model inference, bounded RAM and storage, load on demand; deterministic fallback.
- AGRI-12L: Offline voice feasibility and language/accessibility evaluation; manual text fallback.
- AGRI-12M: Physical low-memory handset performance, battery, storage, crash recovery and airplane-mode acceptance.
- AGRI-12N: Unified offline intelligence/Jarvis routing; explicit consent for remote data, no core dependency.
- AGRI-12O: Planned shared NEXUS Identity and Data Centre integration contracts

## Real-world acceptance

- AGRI-13: Farm pilot and physical device testing
- AGRI-14: Self-hosted production deployment
- AGRI-14A: Continuous operational measurement

## Acceptance rules

No milestone is complete without implementation,
tests and verifiable acceptance evidence.

Use synthetic data during development.

No real farm records, camera footage, access credentials
or private device information in public Git history.
