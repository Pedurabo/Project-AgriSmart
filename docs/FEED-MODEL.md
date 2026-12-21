# AGRI-04A — Feed inventory domain (V004)

All mass is integer grams and all costs are integer UGX. Record actual weights; bag sizes are not assumed. Purchases require a farm-scoped supplier. Opening and harvested stock can carry an explicitly supplied valuation; no automatic estimation.

FIFO is receipt-entry order among lots whose receipt date is on or before the issue date. Partial-lot cost is allocated using cumulative integer division so that all recorded cost is accounted for when the lot is exhausted. Historical issues cannot be backdated earlier than previous issues; no historical recosting or editing is implemented. Feeding and waste are distinct issue purposes. Low stock is at or below the item threshold.

The domain supports farm-scoped registration, receipts, issues, stock valuation and audit allocations. Writes use BEGIN IMMEDIATE and rollback on error. Direct database access is trusted internal code; authentication and HTTP integration are separate work. The batch does not modify deployed databases or activate services. Feed recipes, revisions, richer conversions, animal-group attribution, and HTTP permission controls remain future milestones.
