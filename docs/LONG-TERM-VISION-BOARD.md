# AgriSmart — Long-Term Vision Board

<!-- AGRI-05H-STATUS-START -->

## Delivered foundation - Animal health management

AGRI-05 establishes the accepted local backend foundation
for veterinary records and preventive care.

The foundation includes medicine inventory, treatment
administration, veterinary expenditure records,
preventive schedules and descriptive reminders.

Acceptance evidence includes 433/433 regression tests
and 32 authenticated veterinary HTTP operations.

This foundation supports the long-term objective of
accessible farm management for family farms and
authorized farm workers.

### Retained development objectives

- Offline-first Android veterinary record entry.
- Simple preventive care dashboards for farmers.
- Local notifications and reminder delivery.
- Integration with farm financial reporting.
- Historical livestock health reporting.
- Controlled device synchronization.
- Veterinary professional collaboration.
- Privacy-preserving management integration.

The current backend provides descriptive record keeping.
Automated diagnosis, prescriptions and food safety
clearance remain outside its accepted capabilities.

The objectives below retain their original long-term scope.

See [AGRI-05 completion](AGRI-05-COMPLETION.md).

<!-- AGRI-05H-STATUS-END -->


**Revision 1.2 · 21 December 2026 · Public living milestone board**

> Build the digital foundation of a family agricultural enterprise: protect the farm, improve animal welfare and operational decisions, understand real profitability, expand responsibly, and build a lasting business that can support future generations.

## North star

A reliable, affordable, easy-to-use farm platform providing useful information to the farmer every day, independently on her phone even when the internet is unavailable. It should help protect productive assets, reduce avoidable losses, and enable informed long-term business decisions. Wealth is an aspiration, not a guaranteed outcome.

### Current verified position

| Indicator | Status |
|---|---|
| Project foundation | Complete |
| Livestock backend | Complete |
| Accepted feed management backend | Complete; extensions remain tracked |
| Breeding, offspring lifecycle and descriptive analytics backend | Complete |
| Automated tests | 211/211 |
| Published commit | 3daea28c4c86a69bc29420d55fcdf444c37c63d5 |
| Database schema | V006 |
| Next milestone | AGRI-05 animal health and veterinary management |
| Android app, marketplace, Jarvis integration and production | Not yet complete |
| Funding principle | Minimum cost; defer paid development until affordable and approved |

## Vision 1 — Protect the foundation

**Outcome:** Know what the farm owns, what is happening and what needs attention.

- [x] Verifiable livestock registry backend (AGRI-02)
- [x] Pregnancy, birth and mortality event records backend (AGRI-03 / 02)
- [x] Offspring weight, weaning and population-preserving transfers backend (AGRI-03)
- [ ] Simple, accessible farmer interfaces and individual animal identity (AGRI-07)
- [ ] Veterinary treatment, vaccination, deworming and medicine records (AGRI-05)
- [ ] Reminders and escalation to a veterinarian where appropriate (AGRI-05/07)
- [ ] Authorized farm camera monitoring and predator alerts where validated (AGRI-11)
- [ ] Backup and recover farm records; protect physical and digital assets (AGRI-12E/14)

Measure: confirmed headcount, mortality and loss records, record completeness, missed care reminders, recovery tests and actual incident response. Establish baseline from private pilot data before setting targets.

## Vision 2 — Reduce operating costs without compromising welfare

**Outcome:** Know where the money and feed go.

- [x] Feed inventory and supplier registry backend (AGRI-04)
- [ ] Farmer-facing gram/kilogram/bag conversions (AGRI-04/07)
- [x] Purchase costs, FIFO consumption, stock value and low-stock detection backend (AGRI-04)
- [ ] Farmer-facing low-stock notifications (AGRI-07)
- [x] Feed mixing, ingredient batches, wastage and inventory corrections backend (AGRI-04)
- [ ] Explicit spoilage workflow where not covered by waste recording (AGRI-04 extension)
- [ ] Accurate feed costs by livestock group and date (AGRI-04)
- [ ] Feed-cost and growth trends, with limitations (AGRI-04/12)
- [ ] Fodder plot records, elephant grass planting/weeding, harvest and yield (AGRI-09)
- [ ] Water availability and irrigation records (AGRI-09/10)
- [ ] Funded, safe automation where it demonstrably helps (AGRI-10)

Measure: actual feed purchased/used/lost, costs in UGX, stock-count variance, labour and water use where measured. No automated ration prescriptions.

## Vision 3 — Understand profitability and build lasting value

**Outcome:** Separate cash inflows from genuine profitability, and track the value of the enterprise over time.

- [ ] Income, expenses, receipts, invoices, cash-flow reports (AGRI-06)
- [ ] Outstanding customer and supplier balances (AGRI-06/08C)
- [ ] Profitability by animal type or group; distinguish feed purchase and consumption costs (AGRI-06)
- [ ] Assets, liabilities, net worth, capital and emergency reserve records (AGRI-06)
- [ ] Scenario tools for expansion costs, capital needs and risks (AGRI-06/12B)
- [ ] Historical financial dashboards with reconciled records (AGRI-06/08)
- [ ] Documented operations and ownership continuity, with professional input when needed (AGRI-13/15)

Measure: reconciled operating cash flow, operating surplus, inventory value, net worth, debt obligations and record accuracy. No wealth or return targets without confirmed data and explicit decisions; simulations are not predictions or advice.

## Vision 4 — Build market access and customer relationships

**Outcome:** Give the farmer a convenient way to reach buyers and manage sales.

- [x] Manual livestock market-readiness records backend (AGRI-03)
- [ ] Public farm storefront and approved livestock listings (AGRI-08A)
- [ ] Photos, prices in UGX, stock availability and listing controls (AGRI-08A)
- [ ] Orders, reservations, cancellations and sales reconciliation (AGRI-08B)
- [ ] Customer directory, repeat sales and supplier records (AGRI-08C)
- [ ] WhatsApp listing sharing and approved external marketplace integration (AGRI-08D)
- [ ] Business reporting by channel and recorded customer activity (AGRI-06/08)

Measure: verified completed sales, fulfilled orders, repeat customers, cancellations, customer satisfaction and market channel costs.

## Vision 5 — Make technology accessible and independent

**Outcome:** The farmer can use AgriSmart without needing a computer scientist beside her.

- [ ] Standalone signed native Android APK with primary Room/SQLite operational database (AGRI-07)
- [ ] Large controls, clear navigation, accessible labels; validate language and voice needs (AGRI-07)
- [ ] Offline record entry, local reminders, durable outbox, sync/retry and explicit conflict resolution (AGRI-07A/07C)
- [ ] Independent core workflows with server and network unavailable (AGRI-07C)
- [ ] Encrypted export, backup and verified restore to a replacement device (AGRI-12E)
- [ ] Physical Android device and farmer's actual handset acceptance (AGRI-07B/13)
- [ ] Secure updates, device enrollment/revocation and protected credentials (AGRI-07/14)
- [ ] Responsive farm management web dashboard (AGRI-08)
- [ ] Training and owner-approved user journeys (AGRI-13)

Measure: task completion, offline reliability, data sync accuracy, usability feedback, installation/update success and weekly use as appropriate.

## Vision 6 — Local AgriSmart Intelligence, extended by Jarvis

**Outcome:** Answers based on real, authorized farm records, with uncertainty explained.

- [x] Descriptive reproductive/lifecycle analytics backend (AGRI-03D)
- [ ] Jarvis integration with scoped, auditable farm data tools (AGRI-12)
- [ ] Voice/text questions, context-aware reports and daily briefings (AGRI-12)
- [ ] Credible agricultural knowledge and escalation for high-stakes questions (AGRI-12A)
- [ ] Data-driven forecasts, validation and uncertainty (AGRI-12B)
- [ ] Model performance and data-quality monitoring; no autonomous treatment decisions (AGRI-12B)
- [ ] NEXUS oversight, maintenance, version visibility and service monitoring (AGRI-12C/D)

- [ ] AGRI-12F: Versioned offline agricultural knowledge library; provenance, licensing, scope and expiry metadata.
- [ ] AGRI-12G: Local rule and statistical engine; record-grounded answers and deterministic reminders.
- [ ] AGRI-12H: Local farm query interpreter, structured intents and safe read-only queries; no unrestricted generated SQL.
- [ ] AGRI-12I: Lightweight forecasting/classification with evaluated accuracy and uncertainty.
- [ ] AGRI-12J: Optional on-device image assistance; validate on representative inputs; no autonomous diagnosis.
- [ ] AGRI-12K: Optional quantized model inference, bounded RAM and storage, load on demand; deterministic fallback.
- [ ] AGRI-12L: Offline voice feasibility and language/accessibility evaluation; manual text fallback.
- [ ] AGRI-12M: Physical low-memory handset performance, battery, storage, crash recovery and airplane-mode acceptance.
- [ ] AGRI-12N: Unified offline intelligence/Jarvis routing; explicit consent for remote data, no core dependency.
- [ ] Shared NEXUS Identity and Data Centre contracts and access boundaries (AGRI-12O)

Example questions: What have I spent on feed? Which livestock groups cost the most? What health reminders are due? What stock is available? What does the recorded growth history show? What costs and risks should be considered in an expansion scenario?

## Vision 7 — Build a durable, affordable operation

**Outcome:** Keep the farm platform useful, recoverable and maintainable as the enterprise grows.

- [x] Public source repository and published engineering checkpoints (AGRI-01–03)
- [ ] Secure local hosting and authorized remote connectivity (AGRI-14)
- [ ] Automated health monitoring and recovery with verified service boundaries (AGRI-12D)
- [ ] Encrypted backups, tested restores, export, audit and security assurance (AGRI-12E)
- [ ] Supervised early pilot and formal real-farm acceptance (AGRI-07B/13)
- [ ] Production deployment authorization and documented runbook (AGRI-14)
- [ ] Monitor real uptime, reliability, expenses, security and farmer feedback (AGRI-14A)
- [ ] Scale server capacity and equipment only when justified and funded (AGRI-15 extension)

## Cost-first board: separate software delivery from funding

| Workstream | Funding status | Rule |
|---|---|---|
| Local backend, Android app, web, deterministic analytics and automation tooling | Use existing resources | Target UGX 0 additional software spend |
| Existing Jarvis and NEXUS adapters | Use existing resources | Validate permissions and avoid existing-service disruptions |
| Hardware mock/simulation and integration contracts | Use existing resources | Deliver and test software without buying devices |
| Scales, cameras, power backup, sensors, irrigation, storage and additional servers | Deferred until funds are available | Prioritize by verified problem and value, obtain approval before spending |
| Paid providers and external marketplace/payment integrations | Deferred or optional | Prefer own/open alternatives, never make a paid dependency mandatory without approval |

Electricity, data, maintenance and hardware replacement are real costs. Reassess budget using actual conditions; no indefinite uptime or guaranteed return assumptions.

## Milestone update ledger

| Milestone | Date | Evidence | Status |
|---|---|---|---|
| AGRI-01 | Before 21 Dec 2026 | Published project documentation | Verified |
| AGRI-02D | 21 Dec 2026 | 43/43, commit 9463543e74ff38ccc96d6e73423137efb9beecb3 | Verified |
| AGRI-03A | 21 Dec 2026 | 56/56, AGRI-03A-20261221-003413 | Verified |
| AGRI-03B-R1 | 21 Dec 2026 | 71/71, AGRI-03B-R1-20261221-004614 | Verified |
| AGRI-03C | 21 Dec 2026 | 86/86, AGRI-03C-20261221-004849 | Verified |
| AGRI-03D | 21 Dec 2026 | 106/106, AGRI-03D-20261221-005148 | Verified |
| AGRI-03E | 21 Dec 2026 | Commit a513a04c52b1eae77ca9eadd5b23e70df1f6b57f, matched local/remote, clean tree | Published |
| AGRI-ARCH-02 | 21 Dec 2026 | Documentation published in 7a581e9; runtime pending | Published |
| AGRI-04A/B | 21 Dec 2026 | Inventory, production and corrections; 144 cumulative tests | Verified |
| AGRI-04C-R2 | 21 Dec 2026 | 159/159 | Verified |
| AGRI-04D1 | 21 Dec 2026 | 179/179 | Verified |
| AGRI-04D2-R2 | 21 Dec 2026 | 199/199 | Verified |
| AGRI-04E1 | 21 Dec 2026 | 211/211; schema V006 | Verified |
| AGRI-04E2-R2 | 21 Dec 2026 | Commit 3daea28c4c86a69bc29420d55fcdf444c37c63d5; local/remote match | Published |
| AGRI-05 | Pending | Animal health and veterinary management | Next |

### Update procedure

At each accepted milestone, replace the relevant [ ] checkbox with [x] **only after** its applicable acceptance evidence is confirmed, append the date, test count and commit/evidence path to the ledger, and update the current verified position. For partial backend completion, keep separate mobile/pilot/production tasks unchecked. Review deferred funding items periodically with the owner.

**Guiding principle:** Build first with what we have. Demonstrate value. Expand when resources and evidence justify it. Keep the farmer's welfare, dignity, privacy and ease of use at the centre of every engineering decision.

Commercial planning reference: [Concept prospectus](PROSPECTUS.md). Replacement cost and commercial scenarios are illustrative, not verified enterprise value or achieved revenue.
