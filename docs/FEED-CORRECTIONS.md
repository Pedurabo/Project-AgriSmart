# AGRI-04B2 — Controlled stock counts (V006)

A correction records expected system quantity, observed integer grams, reason, date and unique farm-scoped reference. Stale counts, equal counts, invalid masses, duplicate references and dates before latest stock activity are rejected. Gains require explicit total UGX valuation (zero is permitted only if explicitly supplied); losses use recorded FIFO cost. No historical record is edited. The correction ledger rejects update/delete; ordinary receipt and issue entry points cannot post adjustment provenance. The entire action is atomic. V006 preserves V005 mix batches and allocations in a tested migration with foreign keys enabled.

This is stock reconciliation, not supplier refunds, invoice corrections or automatic ration advice. Recipe revisions require a new immutable recipe; dedicated version history and authenticated authorization are future work. No live database is changed by tests.
