# AgriSmart — Master Development Roadmap

<!-- AGRI-05H-STATUS-START -->

## Current delivery status - AGRI-05

**Animal health and veterinary management backend accepted.**

The accepted implementation contains 32 authenticated
veterinary HTTP operations and uses database schema V010.

The full regression suite passed 433/433 tests,
including seven integrated veterinary acceptance scenarios.

| Capability | Current status |
| --- | --- |
| Animal health records | Backend accepted |
| Medication inventory | Backend accepted |
| Treatment administration | Backend accepted |
| Preventive care scheduling | Backend accepted |
| Descriptive health reminders | Backend accepted |
| Veterinary HTTP access | Backend accepted |
| Integrated veterinary acceptance | Passed |
| Git publication | Pending verification |
| Production deployment | Pending |
| Android veterinary workflows | Future implementation |

The AGRI-04 feed management backend remains accepted
and published.

Existing roadmap priorities and future development
commitments remain in effect.

Earlier AGRI-05 planning references below describe the
original plan. This delivery record provides the current
implementation status.

See [AGRI-05 completion](AGRI-05-COMPLETION.md).

<!-- AGRI-05H-STATUS-END -->


**Project:** AgriSmart, for smallholder farming in Uganda
**Last verified checkpoint:** 21 December 2026, Africa/Kampala
**Document status:** Living public engineering plan, revision 1.2
**Repository:** https://github.com/Pedurabo/Project-AgriSmart

> Mission: Build a reliable, accessible, progressively self-sustaining farm enterprise platform that helps the family protect assets, improve productivity, understand profitability and pursue lasting prosperity. Technology supports decisions; it cannot guarantee wealth.

## 1. Project handover — resume here

| Field | Current verified state |
|---|---|
| Published milestone | AGRI-04E2-R2: accepted feed management backend |
| Branch | main |
| Published commit | 3daea28c4c86a69bc29420d55fcdf444c37c63d5 |
| Local / remote match | Yes, verified by owner execution report |
| Database schema | V006 |
| Tests | 211/211 passed |
| Publication | Local and remote commits matched; clean working tree at checkpoint |
| Production | Not activated |
| Next action | AGRI-05 animal health and veterinary management; retain outstanding feed extensions |
| Server host | Existing self-hosted Windows computer; initial small pilot |
| NEXUS and Jarvis | Planned integration; NEXUS integration document publication previously blocked by divergent repository history; no live integration proven |
| Budget | Target UGX 0 incremental software expenditure; hardware and paid services deferred until affordable and explicitly approved |

Source: owner execution reports, AGRI-04 completion record and verified AGRI-04E2-R2 publication. Acceptance is development-level, not production deployment.

### Completed engineering checkpoints

- [x] AGRI-01 / 01E: project foundation, extended architecture and deployment planning. AgriSmart documentation published; separate NEXUS publication unresolved.
- [x] AGRI-02A: livestock registry V001, 19 cumulative tests.
- [x] AGRI-02B: local API, 29 cumulative tests.
- [x] AGRI-02C: session and farm access control, 43 cumulative tests.
- [x] AGRI-02D: backend publication, commit 9463543e74ff38ccc96d6e73423137efb9beecb3.
- [x] AGRI-03A: V002 breeding domain, 56 cumulative tests.
- [x] AGRI-03B / R1: authenticated breeding API, 71 cumulative tests.
- [x] AGRI-03C: V003 offspring lifecycle, 86 cumulative tests.
- [x] AGRI-03D: lifecycle API and descriptive analytics, 106 cumulative tests.
- [x] AGRI-03E: integrated acceptance and publication, commit a513a04c52b1eae77ca9eadd5b23e70df1f6b57f.
- [x] AGRI-04A: feed inventory and FIFO costing.
- [x] AGRI-04B1/B2: feed production and inventory corrections; 144 cumulative tests.
- [x] AGRI-04C-R2: secure feed API; 159 cumulative tests.
- [x] AGRI-04D1: feed analytics engine; 179 cumulative tests.
- [x] AGRI-04D2-R2: secure analytics API; 199 cumulative tests.
- [x] AGRI-04E1: integrated acceptance; 211 cumulative tests.
- [x] AGRI-04E2-R2: publication verified, commit 3daea28c4c86a69bc29420d55fcdf444c37c63d5.

## 2. Farm discovery and privacy

Support mixed livestock farms, zero grazing, feed management, fodder cultivation, animal health and loss prevention. During private onboarding, confirm actual animal counts, livestock codes, infrastructure, supplier invoices, feeding quantities and units, health records, labour costs, sales, land area, accessibility, device capabilities, connectivity and permissions. Store actual farm records only in a private authenticated database; never publish them in Git.

## 3. Engineering and cost charter

- Work locally in VS Code and Windows PowerShell 5.1; provide one consolidated copy/paste batch per milestone. No GitHub Actions.
- Preserve prior successful checkpoints; read and verify source, test baseline, back up modified files with SHA-256, check collisions, make scoped changes, rerun regressions, retain evidence, roll back only the files owned by that batch if tests fail.
- No force-push, destructive reset, credential disclosure, or repository-wide changes without authorization. Commit/push only after explicit PUBLISH confirmation; check remote and local hashes and file allowlists.
- Never publish animal records, family details, financial records, tokens, camera footage, private device information or databases to public Git.
- Protect existing NEXUS, Jarvis and PrivateGate services; no network/gateway changes, unnecessary service restarts, or live hardware activation without explicit approval.
- Target zero additional software fees using existing resources and open source. No paid commercial product, paid cloud, subscriptions, new equipment or spending until funding and approval exist.
- Distinguish software cost from electricity, connectivity, maintenance, storage and hardware costs. Design for replaceable adapters and incremental scale.
- Prioritize farmer-friendly accessibility: large controls, clear terminology, minimal typing, understandable UGX and weight units, offline access, language preferences confirmed during pilot.
- AI is a decision-support layer, not autonomous veterinary care, financial decision-maker or hardware controller. Show data provenance, uncertainty, and limitations. Require user confirmation for consequential actions.

## 4. Target architecture

| Layer | Plan |
|---|---|
| Farm mobile | Standalone Kotlin + Jetpack Compose Android application, direct signed APK, Room/SQLite primary operational store, local domain rules and durable event outbox; APK updates and data migration tested |
| Core | Python/FastAPI, existing local SQLite V006 progressing via versioned migrations; planned PostgreSQL server store for synchronized records and business services; transition only after migration acceptance |
| Synchronization | Durable outbox, stable record IDs, idempotent operations, conflict handling, audit, recovery and offline testing; no data loss on reconnect |
| Web / business | React + TypeScript responsive farm management, private account dashboard and separate public storefront |
| Access | Farm-scoped roles; explicit enrollment, bounded offline unlock, encrypted transport, Android Keystore-backed key protection, audit and least privilege; NEXUS Identity planned separately |
| Intelligence | Offline knowledge retrieval and deterministic reasoning, lightweight evaluated models where feasible, optional Jarvis extension via scoped read-only data tools |
| Control plane | NEXUS admin, health, version visibility, deployment and monitoring with farm-data access explicitly restricted |
| Deployment | Existing Windows server first; loopback development, intentionally approved remote connectivity, no new cloud cost without approval |
| Hardware | Optional ESP32/MQTT, local sensors, cameras and irrigation; mock or simulated devices first; manual override and failsafe design |
| Continuity | Data export, encrypted backups, verified restores, service recovery, health checks, power and connectivity risk controls |

Existing local NEXUS/Jarvis endpoint discovery is not evidence of a production integration. Offline operation must remain useful when internet or the server is unavailable. No claim of uninterrupted or infinite uptime is justified.

## 5. Implementation roadmap

Status key: [x] verified backend milestone / [ ] pending. Submilestones are planning identifiers. Published top-level milestone identifiers follow docs/REVISED-ROADMAP.md. Any additional scope below is an extension, not a renumbering.

### Architecture decision

- [x] AGRI-ARCH-02: ADR-002 documentation published in commit 7a581e9; runtime implementation remains pending.

### Phase A — Farm operational core

- [x] AGRI-01: repository foundation and architecture.
- [x] AGRI-02: livestock registry, event history and farm-scoped backend.
- [x] AGRI-03: reproduction, offspring growth, weight, weaning, transfers and descriptive analytics backend.
- [x] AGRI-04A: feed item/supplier registry, purchases, opening/harvest stock, FIFO and low-stock detection.
- [x] AGRI-04B: recipe mixing, production yields, cost conservation, waste and controlled inventory corrections.
- [x] AGRI-04C: authenticated feed API, validation, permissions and HTTP acceptance.
- [x] AGRI-04D: accepted expenditure, inventory, consumption and stock forecasting analytics.
- [ ] AGRI-04 extension: animal-group and per-animal feed costing, consumption/growth correlation without causality claims, supplier price comparison.
- [ ] AGRI-04/07 extension: farmer-facing kilogram and bag conversions and explicit spoilage workflows where not already covered by waste recording.
- [x] AGRI-04E: 211-test regression acceptance, documentation and verified publication.
- [ ] AGRI-05: veterinary visits, vaccination/deworming reminders supplied by professionals, symptoms, treatment records, medication/expiry inventory, isolation, mortality causes, health alerts and costs.
  - AGRI-05A: roadmap discovery completed.
  - AGRI-05B: documentation alignment; acceptance pending.
  - AGRI-05C: animal health domain and versioned database.
  - AGRI-05D: medication inventory and treatment records.
  - AGRI-05E: preventive care and professional-supplied reminders.
  - AGRI-05F: secure veterinary HTTP API.
  - AGRI-05G: descriptive health and expenditure analytics.
  - AGRI-05H: integrated acceptance and approved publication.
- [ ] AGRI-06: cash receipts, expenses, sales, invoices, balances, supplier payments, debts, assets/liabilities, operating surplus, profitability by species/group, net worth and capital tracking; scenario forecasting with assumptions and no guarantees.

**Phase A exit:** correct inventory and money reconciliation, no double-counting, migration preservation, role isolation, audit, representative synthetic user journeys and approved source publication.

### Phase B — Usable application and early pilot

- [ ] AGRI-07: Android owner/worker interfaces, accessible navigation, photos and individual QR IDs, livestock, feeding, health, financial dashboards, notifications.
- [ ] AGRI-07A: offline-first write and durable outbox, stable IDs, retries, idempotency, explicit conflict resolution, protected local storage, snapshots/export/restore and secure direct APK install/update.
- [ ] AGRI-07C (extension): local domain parity and database migrations; acceptance with network and server unavailable, process death, reboot and full reconciliation.
- [ ] AGRI-07B (extension): guided private farm onboarding and a limited supervised early pilot; use a physical Android device for engineering acceptance and test the farmer's actual phone before handing over. Confirm device and language requirements, avoid real data until access/backup controls meet the pilot gate.
- [ ] AGRI-08: responsive management web dashboard.
- [ ] AGRI-08A: public storefront with approved photos/prices and stock availability; do not expose private farm records.
- [ ] AGRI-08B: orders, reservations, stock allocation, order status and cancellation consistency.
- [ ] AGRI-08C: customer and supplier CRM, consent and privacy controls, contact history.
- [ ] AGRI-08D: approved external commerce integrations and WhatsApp listing sharing; no paid integration without approval, use manual/export alternatives.

**Phase B exit:** signed APK installed, actual devices tested, offline and reconnect acceptance, accessible interaction, owner approval, no leaked private data.

### Phase C — Farm operations, infrastructure and intelligence

- [ ] AGRI-09: fodder plot register, planting/weeding/harvest, yield and labour cost, inventory transfer from harvest, irrigation records.
- [ ] AGRI-10: IoT/irrigation adapter and simulated sensors; only then funded actual sensors, water tank levels, moisture, automation, safe manual override and failure tests.
- [ ] AGRI-11: security risk register, authorized camera monitoring, local retention, motion alerts, authorized predator detection if validated, camera health, no unapproved surveillance.
- [ ] AGRI-12: reuse Jarvis adapter; farm-aware natural-language queries and briefings grounded in authorized records, offline deterministic fallback.
- [ ] AGRI-12A: curated agricultural decision-support knowledge, citations and escalation to qualified professionals.
- [ ] AGRI-12B: data quality, forecasts with intervals, model evaluation, backtesting and drift; no training on personal farm data without approval.
- [ ] AGRI-12C: NEXUS operational integration with scoped permissions, read-only health by default; reconcile NEXUS repository divergence separately before publishing.
- [ ] AGRI-12D: automatic service health, maintenance, startup recovery and alerts; do not disrupt other services.
- [ ] AGRI-12E: encrypted backups, tested restores, credential/key lifecycle, threat model and isolation assurance.

- [ ] AGRI-12F: Versioned offline agricultural knowledge library; provenance, licensing, scope and expiry metadata.
- [ ] AGRI-12G: Local rule and statistical engine; record-grounded answers and deterministic reminders.
- [ ] AGRI-12H: Local farm query interpreter, structured intents and safe read-only queries; no unrestricted generated SQL.
- [ ] AGRI-12I: Lightweight forecasting/classification with evaluated accuracy and uncertainty.
- [ ] AGRI-12J: Optional on-device image assistance; validate on representative inputs; no autonomous diagnosis.
- [ ] AGRI-12K: Optional quantized model inference, bounded RAM and storage, load on demand; deterministic fallback.
- [ ] AGRI-12L: Offline voice feasibility and language/accessibility evaluation; manual text fallback.
- [ ] AGRI-12M: Physical low-memory handset performance, battery, storage, crash recovery and airplane-mode acceptance.
- [ ] AGRI-12N: Unified offline intelligence/Jarvis routing; explicit consent for remote data, no core dependency.
- [ ] AGRI-12O (extension): separate NEXUS Identity and Data Centre integration contracts, farm isolation, standard authentication and scoped administration; no NEXUS repository/runtime changes in AGRI-ARCH-02.

**Phase C exit:** integration contract tests, device and network safety, consent, reproducible model evidence, backup restore and operational monitoring. Hardware stages may remain deferred while software stages proceed.

### Phase D — Production and sustainability

- [ ] AGRI-13: formal real-farm pilot, mother/worker feedback, actual physical devices, privacy review, record reconciliation, accessibility and adoption.
- [ ] AGRI-14: production deployment only after approval, secure transport/enrollment, authorized remote access, startup and recovery, backup/restore rehearsal, runbook.
- [ ] AGRI-14A: continuous operational measurements (uptime, restore success, errors, data completeness, usability, operating cost).
- [ ] AGRI-15 (long-term extension): scale only when measured load, availability, finances or growth justify it; possible additional server, power redundancy, vetted larger database or business features.

## 6. Funding gates

| Gate | Rule |
|---|---|
| Software first | Existing PC/phones, open-source libraries, synthetic tests, simulated sensors; target UGX 0 new software spend |
| Essential equipment | Confirm financial availability, real problem, alternatives, total ownership cost and approval before procurement |
| Optional automation | Build interfaces and mock devices first; activate actual equipment only with safety checks and owner approval |
| Infrastructure growth | Measure workload, availability, storage and recovery before proposing new costs; no subscription by default |

No date or expected price is assigned to deferred purchases. Cost estimates must be researched at the time of decision and approved by the owner.

## 7. Acceptance and change record template

For each milestone record:
- Milestone ID and exact scope.
- Starting commit/schema version; source allowlist.
- Backup directory and SHA-256 manifest.
- Baseline and new test results, actual physical-device/HTTP evidence as applicable.
- Limitations, unresolved defects, decisions and cost impact.
- Explicit approval for publication/deployment/hardware where required.
- Commit, remote verification and working-tree status.
- Next milestone and rollback/recovery reference.

Mark a milestone complete only when all applicable conditions pass. A completed backend is not a completed mobile application or deployed production service. Update this public roadmap and the vision board after each accepted checkpoint; keep technical public documentation synchronized through the normal approved Git process.

Commercial planning reference: [Concept prospectus](PROSPECTUS.md). Replacement cost and commercial scenarios are illustrative, not verified enterprise value or achieved revenue.
