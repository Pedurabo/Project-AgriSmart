# AgriSmart — Concept prospectus and commercial planning record

<!-- AGRI-05H-STATUS-START -->

## Verified veterinary backend capabilities

Project-AgriSmart has completed local backend acceptance
for its animal health and veterinary management subsystem.

The implementation supports animal health records,
veterinary visit expenditure, medication inventory,
treatment administration, preventive care schedules
and descriptive reminder reports.

Engineering acceptance includes 433/433 regression
tests and 32 authenticated veterinary HTTP operations.

The implementation follows the project's local-first
architecture and farm access controls.

The accepted scope does not establish commercial deployment,
clinical certification, automated diagnosis, prescription
services or food safety clearance.

Mobile delivery, deployment validation and operational
support remain separate development activities.

See [AGRI-05 completion](AGRI-05-COMPLETION.md).

<!-- AGRI-05H-STATUS-END -->


**21 December 2026 | Revision 0.1 | Public concept draft — not an offering document.**

## Executive summary

AgriSmart is a proposed local-first agricultural intelligence and enterprise platform, initially serving smallholder mixed-livestock farms in Uganda. Its mission is to reduce avoidable losses, improve animal welfare, make costs and records visible, facilitate market access and support sustainable enterprise growth. Family-farm operations should remain free of compulsory software subscriptions and usable without internet. Wealth is an aspiration, not an outcome promised by software.

The opportunity has two distinct components: increased productivity and value of farm assets, and a potentially commercial technology platform that can serve other farmers or institutions. Neither has an established valuation or commercial traction. Potential expansion must be supported by pilot evidence and customer research.

## Product vision and differentiation

Daily livestock, breeding, health records, reminders, feed, fodder, farm accounting, business records, listing drafts and analytical questions work on the farmer's phone without a central server. The solution targets constrained Android devices and unreliable networks; actual resource limits are tested privately on a physical low-memory handset. Local agricultural intelligence parallels the structured source-grounded analysis pattern of document intelligence: local records, curated reference material, deterministic reasoning, statistics, evaluated optional ML, structured intents and optional local language/voice or image models when feasible. No autonomous veterinary diagnosis, drug prescriptions, financial decisions or hardware control.

Architecture: Kotlin/Compose + Room/SQLite primary local operational storage; FastAPI with current SQLite development schema and planned PostgreSQL server; React/TypeScript dashboards and marketplace; protected local credentials, durable synchronization, explicit conflict reconciliation and tested backup restoration. NEXUS Identity and Data Centre are proposed shared services with standard protocols and scoped access. Jarvis is an optional remote extension, never a critical dependency for daily operations. IoT, irrigation and authorized surveillance require separately funded and validated equipment. See ADR-002.

## Status and execution

AGRI-04E2-R2 V006 backend, 211/211 tests reported verified; implementation commit 3daea28c4c86a69bc29420d55fcdf444c37c63d5 published with matching local and remote hashes. Feed inventory, production, corrections, analytics and secure APIs are accepted at development level. Outstanding feed extensions remain tracked. AGRI-05 animal health is next. No commercial deployment, customers, revenue, valuation, hardware activation or live integration has been established through this document.

Development: backend and animal-health/accounting completion; accessible native app and offline sync/recovery; verified local intelligence; commerce; shared NEXUS/Jarvis contracts; real farmer pilot; approved deployment and measured scaling. Existing resources and open-source software first, with incremental paid expenditure only when funded and approved. Electricity, connectivity, support, security maintenance, storage and equipment replacement are real costs.

## Preliminary replacement-cost scenario at full scope

Professional outsourcing benchmark: Clutch reports software development company rates of USD 25–49/hour [1]. The following workstream estimates are preliminary judgmental ranges, not vendor quotes, recorded costs, a price offer or a measured work breakdown. Scope overlap and reuse must be reconciled in a future detailed cost audit; estimates exclude actual new hardware purchases and ongoing operations. WIPO identifies a cost method for early-stage IP as a baseline and warns that creation/replacement cost can differ greatly from buyer value [2,3].

| Workstream | USD lower | USD upper |
|---|---:|---:|
| Native Android and offline database | 20,000 | 50,000 |
| Backend APIs and database | 15,000 | 40,000 |
| Offline intelligence and ML | 15,000 | 45,000 |
| Farm management and accounting | 10,000 | 30,000 |
| Marketplace/business platform | 10,000 | 30,000 |
| Surveillance and IoT software | 10,000 | 30,000 |
| NEXUS and Jarvis integration | 10,000 | 25,000 |
| Security, identity and recovery | 10,000 | 25,000 |
| Testing, documentation, deployment preparation | 10,000 | 25,000 |
| **Total illustrative replacement cost** | **110,000** | **300,000** |

Illustrative exchange assumption UGX 4,000/USD, not a live currency quote: UGX 440 million–1.2 billion. At completion, actual replacement cost may differ; actual market value may be considerably lower, even negligible without buyer demand, clear rights or commercial validation. No personal wealth follows automatically from code completion. Farm assets and liabilities, software ownership and realizable business value are separate measures. Do not treat pre-revenue financing caps, future customer projections, development cost or marketplace asking prices as a defensible current valuation.

## Commercial models and NEXUS integration

Potential avenues: subscriptions for paying customers, cooperative and institutional licenses, premium intelligence, implementation and maintenance, optional approved marketplace fees and integrations. Keep the primary family-farm application independent and free of compulsory subscriptions. Pricing, retention, costs, gross/net margins, willingness to pay and compliance need pilot evidence. NEXUS distribution could reduce duplicated infrastructure and expand reach, but revenue belongs to the entity that contracts for services; module integration itself does not create revenue or entitlement. Any internal licensing/service fees must be accounted for once at consolidated level, not double-counted.

### Illustrative subscription scenarios (not a forecast)

Assume UGX 10,000 monthly per paying farmer, 12 paid months, 40% hypothetical net profit margin and 3.9x profit valuation multiple. Acquire.com reported a historical median profit multiple of 3.9x for sold SaaS businesses in 2024 and 2025 [4]; these are profitable-business transactions, not comparables for an undeployed agricultural product. Net profit and valuation multiples can be much lower or negative; no buyer or return is guaranteed.

| Paying farmers | Annual revenue (UGX) | Annual profit (UGX) | Illustrative valuation (UGX) |
|---:|---:|---:|---:|
| 100 | 12,000,000 | 4,800,000 | 18,720,000 |
| 1,000 | 120,000,000 | 48,000,000 | 187,200,000 |
| 10,000 | 1,200,000,000 | 480,000,000 | 1,872,000,000 |
| 50,000 | 6,000,000,000 | 2,400,000,000 | 9,360,000,000 |
| 100,000 | 12,000,000,000 | 4,800,000,000 | 18,720,000,000 |

Formula: annual revenue = paying farmers × monthly fee × 12. Net profit = revenue × margin. Illustrative enterprise value proxy = normalized net profit × assumed multiple; debt, cash, non-operating assets, deal terms, and actual transaction comparability require separate adjustments. These uses of multiples are examples, not an independent appraisal.

### Illustrative owner distributions through NEXUS

Personal cash income is different from equity value. For illustration only, assume 50% attributable economic interest and 50% distribution of net profit (25% of business profit reaches that owner), before personal taxes. This is a sensitivity example, not an asserted split. The project owner states he owns AgriSmart; legal/economic rights and distribution policy have not been independently verified. Expenses, taxes, liquidity needs, reinvestment, legal structure and actual rights can change or prevent payouts.

| Paying farmers | Annual business profit (UGX) | Hypothetical annual owner distribution (UGX) | Monthly equivalent (UGX) |
|---:|---:|---:|---:|
| 100 | 4,800,000 | 1,200,000 | 100,000 |
| 1,000 | 48,000,000 | 12,000,000 | 1,000,000 |
| 10,000 | 480,000,000 | 120,000,000 | 10,000,000 |
| 50,000 | 2,400,000,000 | 600,000,000 | 50,000,000 |
| 100,000 | 4,800,000,000 | 1,200,000,000 | 100,000,000 |

Formula: owner distribution = annual profit × attributable economic ownership × distributed fraction. Model alternative monthly fees, customer counts, margins, multiples, ownership and distribution fractions independently. A mother/beneficiary's equity is likewise her actual ownership share of realizable equity value, adjusted for liabilities as appropriate, not the platform's replacement cost or total revenue. No separate ownership split is asserted. If the founder holds 100% of economic rights, the same 10,000-customer example with 50% of profit distributed yields UGX 240,000,000/year (UGX 20,000,000 monthly equivalent); distributing 100% would yield UGX 480,000,000/year before personal tax, if cash and legal conditions allow. The founder's ownership statement is recorded without asserting legally verified title. The primary family-farm beneficiary remains distinct from the owner.

## Validation, risk and governance

- Confirm private farm baseline, usability, feed and cash reconciliation, livestock loss records, actual business outcomes and consent; no personal data in public Git.
- Measure willingness to pay, qualified leads, active paying users, retention, churn, support costs, cash flow, gross/net margins and recurring revenue. Validate public market listing accuracy, fulfilment and actual completed transactions.
- Verify physical Android offline operation, sync reconciliation, backup recovery, secure enrollment and isolation. Performance and model claims require representative testing; fallback when uncertainty or limited hardware.
- Establish software authorship, third-party licenses, data rights, trademark clearance where relevant, business ownership, contract terms and any NEXUS/Jarvis IP rights before commercialization. A publicly accessible repository does not itself settle all license rights.
- Keep evidence of engineering effort, cost, milestones, customer agreements and pilot outcomes. Update estimates as data arrives. Failure modes include no customers, low payment ability, high support costs, disease shocks, theft, poor connectivity, hardware failure, unreliable predictions and regulatory requirements.
- This concept draft is informational, not a securities offer or independent appraisal, and is not a commitment to raise funds or pay dividends. Obtain qualified financial/legal advice before formal fundraising, investment, licensing or equity decisions.

## References (benchmarks, not AgriSmart-specific transaction data)

1. Clutch, *Software Development Company Pricing Guide*, https://clutch.co/developers/pricing (reported $25–49/hour; consulted 21 Dec 2026).
2. WIPO, *Intellectual Property Valuation Basics for Technology Transfer Professionals — The cost method*, https://www.wipo.int/web-publications/intellectual-property-valuation-basics-for-technology-transfer-professionals/en/4-the-cost-method.html
3. WIPO, *Valuing Intellectual Property Assets*, https://www.wipo.int/en/web/business/ip-valuation
4. Acquire.com, *Biannual Acquisition Multiples Report*, January 2026, https://blog.acquire.com/acquire-com-biannual-acquisition-multiples-report-jan-2026/ (historical profitable SaaS benchmark; not directly applicable to pre-deployment AgriSmart).
