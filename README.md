# Project AgriSmart

<!-- AGRI-05H-STATUS-START -->

## Current engineering status

| Component | Status |
| --- | --- |
| Feed management backend | Accepted and published |
| Animal health backend | Accepted locally |
| Medication inventory | Accepted locally |
| Treatment administration | Accepted locally |
| Preventive care | Accepted locally |
| Health reminders | Accepted locally |
| Veterinary HTTP operations | 32 |
| Database schema | V010 |
| Regression acceptance | 433/433 passed |
| AGRI-05 Git publication | Pending verification |

The veterinary backend supports authenticated,
farm-scoped records and descriptive reporting.

The project retains its local-first architecture.

Android delivery, production deployment and automatic
notification delivery remain separate milestones.

### Engineering documentation

- [AGRI-04 completion](docs/AGRI-04-COMPLETION.md)
- [AGRI-05 completion](docs/AGRI-05-COMPLETION.md)
- [Veterinary acceptance](docs/VETERINARY-INTEGRATED-ACCEPTANCE.md)
- [Master development roadmap](docs/MASTER-DEVELOPMENT-ROADMAP.md)
- [Long-term vision board](docs/LONG-TERM-VISION-BOARD.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Security contract](docs/SECURITY-CONTRACT.md)

Earlier project planning references are retained for context.

<!-- AGRI-05H-STATUS-END -->


Local-first agricultural intelligence, livestock management and digital commerce for smallholder farmers, beginning in Uganda.

## Mission

Protect productive farm assets, improve animal welfare, reduce avoidable losses, reconcile operating costs, and enable sustainable enterprise growth. Daily farm management must remain usable without internet, NEXUS, Jarvis or a central server.

## Status — development, not production

- Verified published implementation: AGRI-04E2-R2, database V006, 211/211 automated tests reported by the owner.
- Livestock, reproduction, offspring lifecycle and descriptive analytics backends implemented.
- Feed inventory, FIFO costing, production, corrections, forecasting and 19 secure feed API operations implemented and published.
- Outstanding feed extensions remain tracked in the master roadmap.
- Next major subsystem: AGRI-05 animal health and veterinary management.
- Android, PostgreSQL, marketplace, offline intelligence, IoT, surveillance and live NEXUS/Jarvis integration are planned, not deployed.

## Product scope

| Workstream | Planned capabilities |
|---|---|
| Livestock and reproduction | Pigs, cattle, goats; individual/batch records, breeding, birth, growth, transfers and sales |
| Animal health | Veterinary records, professional-supplied care reminders, mortality and alerts |
| Feed and fodder | Inventory, FIFO costs, ingredient mixing, wastage, fodder plots, harvest and irrigation records |
| Finance | Revenue, expenses, operating surplus, assets, liabilities and enterprise analytics |
| AgriSmart Intelligence | Local agricultural reference library, structured questions, rules, statistical analytics, optional evaluated ML and voice/image assistance |
| Business platform | Storefront, listings, reservations, orders, customers and approved external integrations |
| Infrastructure | Secure synchronization, encrypted backups, recovery, authorized surveillance and optional automation |
| NEXUS | Shared identity and operational oversight; optional Jarvis intelligence and scoped Data Centre services |

## Architecture

- Kotlin/Jetpack Compose Android application with Room/SQLite as the primary local operational store.
- Python/FastAPI backend; existing SQLite development schema, planned PostgreSQL server store for synchronized data and shared services.
- React/TypeScript web dashboard and separate public marketplace.
- Offline-first core, durable outbox, conflict reconciliation, secure recovery and physical low-memory-device tests.
- Local deterministic reasoning and vetted knowledge first; optional model inference and remote Jarvis with appropriate authorization.
- Existing self-hosted Windows infrastructure initially; no paid dependency or hardware procurement without approval.

## Business and commercial prospects

Future options include farmer subscriptions, cooperative and enterprise licensing, authorized integrations, marketplace fees and support services. The initial family-farm use is not dependent on subscription payment. The project owner states he owns AgriSmart; commercial terms, legal/economic rights and any wider ownership arrangements are not independently verified.

The development replacement-cost scenario is **USD 110,000–300,000** (UGX 440 million–1.2 billion using an illustrative UGX 4,000/USD), conditional on full scope and estimated professional effort. This is not an appraised market value, revenue forecast or guarantee. See the [concept prospectus](docs/PROSPECTUS.md) for assumptions, calculations, risks and references.

## Documentation

- [Concept prospectus](docs/PROSPECTUS.md)
- [Master development roadmap](docs/MASTER-DEVELOPMENT-ROADMAP.md)
- [Long-term vision board](docs/LONG-TERM-VISION-BOARD.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Local-first architecture decision](docs/ADR-002-LOCAL-FIRST-INTELLIGENCE.md)
- [Revised roadmap](docs/REVISED-ROADMAP.md)
- [Engineering standards](docs/ENGINEERING-STANDARDS.md)

## Development and safety

VS Code and local PowerShell automation; synthetic tests, verified backups, scoped modifications, evidence-based milestone acceptance and explicit publication/deployment approval. No GitHub Actions. No private farm records, device details, credentials, footage, secrets or databases in Git. AI is decision support, not independent veterinary diagnosis, treatment prescription, financial decision-making or equipment control. Public source access does not settle software licensing or ownership; review rights before commercialization.
