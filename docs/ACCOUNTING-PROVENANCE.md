# Structured Financial Source Provenance

Milestone: AGRI-06E
Schema: V013

A structured journal source is identified by farm, source
type and operational record ID.

Supported source types:

- livestock_sale: livestock sale event
- feed_purchase: purchased feed lot
- medicine_purchase: medicine receipt
- veterinary_service: veterinary visit

Source ownership and existence are checked by database
triggers during journal creation.

The provenance record and journal are committed in one
transaction. Duplicate structured source identities are
rejected even when different journal references are used.

Provenance records are immutable. Existing journals cannot
receive retroactive structured links. Historical journals
remain unchanged by migration.

Reversals reference the original journal and inherit its
provenance for reporting. Reversing a journal does not
release its source identity for reuse.

## HTTP API

Existing POST /journals accepts optional provenance:

    {
      "source_type": "livestock_sale",
      "source_id": "<operational UUID>"
    }

New owner-only GET routes:

- /provenance
- /journals/{journal_id}/provenance

Both routes use the existing farm accounting prefix.

## Scope limitations

Source verification establishes identity and ownership,
not correctness of financial valuation.

Manual journals remain supported. The structured uniqueness
constraint cannot identify duplicate economic events entered
through unrelated manual journal references.

Automatic operational postings, payment allocation,
source valuation reconciliation and replacement postings
after reversals require subsequent accounting workflows.

Production database migration is separately controlled.
