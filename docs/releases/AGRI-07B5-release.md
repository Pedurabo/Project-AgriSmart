# AGRI-07B.5 — Transaction statements and receipts

## Release identity

- Application: AgriSmart Android
- Version: 0.4.0-dev4
- Version code: 8
- Database version: 7
- Baseline commit: 40ded29656ebe437890dbf53991457277eae8650
- Deployment verification date: 2026-12-21
- Distribution: development-signed Android APK

## Implemented functionality

- Customer and supplier financial statements.
- Opening and closing balances.
- Date-range filtering.
- Initial and subsequent payment receipts.
- Native offline PDF generation.
- Multipage statement documents.
- Restricted FileProvider document access.
- Android document sharing and printing.
- Existing customer and supplier account integration.
- Reuse of the existing livestock financial ledger.

No database schema change was introduced.

## Implementation validation

- Debug APK build: PASS.
- QA APK build: PASS.
- QA instrumentation APK build: PASS.
- Debug lint: PASS.
- QA lint: PASS.
- Validated implementation files: 10.

## Automated regression

Samsung Galaxy S20 was the exclusive automated testing device.

- Automated regression: 63/63 passed.
- New financial document tests: 8.
- Isolated QA application and instrumentation packages.
- Existing successful regression evidence recovered.
- No repeated regression during deployment recovery.
- No emulator used.

## Production deployment

Both physical phones run version 0.4.0-dev4.

- Samsung Galaxy S20: 11/11 physical checks passed.
- Mom's itel: 11/11 physical checks passed.
- Total physical acceptance: 22/22.
- Reported acceptance limitations: none.
- Both production application UIDs preserved.
- Both production database schemas preserved.
- Both protected database snapshots byte-identical.
- Existing production records preserved.
- No production application uninstallation.
- No production data clearing.
- No database restoration.

Samsung's previously verified installation was retained.
Mom's phone received a protected in-place upgrade.

## Evidence

Production APK SHA256:

002537A59B3084DD84DAEBF15C6F36220A0AA8921EF6AC2E603B7427A45F93DF

Batch 1 implementation report SHA256:

EF7A3D5BF3EACF015153DFB5270BF724F93931664B9DAAB291F30D9775B9BF08

Batch 2 deployment report SHA256:

58F1330C0F34D94A6FF7F75D4660ED588CA46224F682C29117502ABE35B140A8

Samsung regression log SHA256:

F3802FD0F6082AB52BDB5EFF05B28B8C43AC91260BE596DD96A9673DB8A64F9B

Validated source manifest SHA256:

FFA3524F9C37DF60FF08E3FB0259C453AE35846D23FB1FBE8D3C05DBEF7DF769

Deployment evidence manifest SHA256:

878E1EF5E1B45BF2A196CE16C39BA5662445996DD81350FCDA724E6B56B05503

Production databases, personal financial records, device identifiers,
private documents and backup APK files remain outside the repository.

## Historical incident

AGRI-INC-001 remains OPEN_UNRESOLVED.

The historical contact-data incident was documented during AGRI-07B.4.
The current release preserves the verified production snapshots but
does not establish the historical incident's cause or recover
previously missing contact records.

See AGRI-07B4-release-and-incident.md.

## Validation limitations

- Full production backup restoration has not been tested.
- Physical acceptance is based on operator-confirmed checks.
- Android sharing was checked through the system chooser; delivery
  to an external recipient was not established.
- Printing was checked through print preview; physical printer
  output was not established.
- Independent reproducibility of the exact APK binary is not established.
- The APK is development-signed, not a public distribution release.

Additional expenditure: UGX 0.

## Next milestone

AGRI-07B.6 — Financial dashboard and outstanding balances.
