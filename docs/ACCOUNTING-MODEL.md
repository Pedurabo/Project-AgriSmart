# AGRI-06B - Double-entry accounting foundation

## Scope

Farm-scoped journal accounting using exact integer UGX values.

The database schema is V011.

## Tables

| Table | Purpose |
| --- | --- |
| financial_accounts | Farm-specific account definitions |
| journal_entries | Immutable posting headers |
| journal_lines | Signed debit and credit amounts |

## Posting rules

Positive signed amounts represent debits.

Negative signed amounts represent credits.

Each journal requires at least two distinct account lines.

Journal debits and credits must balance.

Boolean values, floating point amounts, zero amounts,
unknown accounts and excessive journal totals are rejected.

## Chart of accounts

Accounts are initialized when a farm first posts a valid journal.

| Code | Account | Classification |
| --- | --- | --- |
| 1000 | Cash on hand | Asset |
| 1010 | Mobile money | Asset |
| 1020 | Bank account | Asset |
| 1100 | Customer receivables | Asset |
| 1200 | Feed inventory | Asset |
| 1210 | Medication inventory | Asset |
| 1300 | Livestock carrying value | Asset |
| 1400 | Equipment | Asset |
| 1410 | Buildings and improvements | Asset |
| 1490 | Accumulated depreciation | Contra asset |
| 2000 | Supplier payables | Liability |
| 2100 | Loans payable | Liability |
| 2200 | Other outstanding obligations | Liability |
| 3000 | Owner capital | Equity |
| 3100 | Owner drawings | Contra equity |
| 3200 | Retained earnings | Equity |
| 4000 | Livestock sales | Revenue |
| 4100 | Farm product sales | Revenue |
| 4200 | Other operating income | Revenue |
| 5000 | Feed consumption | Expense |
| 5010 | Medication consumption | Expense |
| 5020 | Veterinary services | Expense |
| 5030 | Labour | Expense |
| 5040 | Transport | Expense |
| 5050 | Utilities | Expense |
| 5060 | Repairs and maintenance | Expense |
| 5070 | Inventory losses | Expense |
| 5080 | Depreciation | Expense |
| 5090 | Livestock carrying cost on disposal | Expense |
| 5100 | Other operating expenses | Expense |

## Transaction integrity

Journal lines and entry headers are recorded in one transaction.

Deferred foreign keys connect lines to posted journal headers.

Database triggers enforce balanced postings and prevent changes
to completed journal entries and lines.

Source references are unique within each farm.

## Corrections

A correcting reversal preserves the original transaction.

Reversal lines use the opposite amounts of the original posting.

A journal can only be reversed once.

Reversal dates cannot precede their original journal date.

## Trial balance

Historical trial balances use an inclusive reporting date.

The total debit and credit balances must agree.

## Authorization

The domain layer requires an owner role supplied through
a trusted application context.

The dedicated authenticated financial HTTP interface
remains a subsequent implementation milestone.

## Existing operations

No automatic postings are made for existing livestock sales,
feed purchases, feed consumption, medication receipts,
treatment administration or veterinary visits.

Historical records remain unchanged.

No opening balances are inferred.

## Future development

- Accounting periods and closure.
- Structured source provenance.
- Receipts and payments.
- Cash and mobile money.
- Customer invoices.
- Supplier payables.
- Feed and veterinary reconciliation.
- Financial reporting.
- Authenticated financial APIs.

This accounting foundation supports management reporting.

Statutory requirements and tax reporting require separate
professional validation.
