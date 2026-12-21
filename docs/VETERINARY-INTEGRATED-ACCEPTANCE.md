# AGRI-05G Integrated Veterinary Acceptance

## Purpose

Validate the interaction between livestock registration,
health observations, veterinary visits, medication inventory,
treatment administration, preventive scheduling and reminders.

## Baseline

| Property | Value |
| --- | --- |
| Previous milestone | AGRI-05F-D |
| Previous tests | 426 |
| Integrated tests | 7 |
| Required regression | 433 |
| Schema version | V010 |
| Veterinary HTTP operations | 32 |

## Acceptance scenarios

### 1. Veterinary visits and health observations

Record a synthetic veterinary visit and a subsequent
health observation against an existing animal.

Verify that the observation appears in the reminder report.

Verify that medication purchase expenditure remains
separate from veterinary visit charges.

### 2. Medication inventory conservation

Receive a synthetic medication batch containing three units
with a total acquisition value of UGX 100.

Verify that administered cost and remaining stock value
conserve the original acquisition value.

Verify complete stock exhaustion and zero remaining value.

Purchase expenditure and medication consumption costs
remain separate accounting measures.

### 3. Vaccination lifecycle

Register a vaccination plan through the authenticated API.

Verify reminder visibility, recorded administration evidence,
completion, reminder removal and persistence.

Verify that completing the preventive activity does not
deduct medication inventory a second time.

### 4. Deworming lifecycle

Apply the same integrated lifecycle checks to a
deworming record.

### 5. Withdrawal records

Verify visibility of unknown withdrawal information
for meat, milk and egg records.

Unknown information must never confer food safety clearance.

### 6. Farm isolation

Verify rejection of unauthorized farm access,
foreign preventive identifiers and viewer write requests.

Verify that rejected operations preserve event history.

### 7. Transaction rollback

Inject a temporary SQLite failure after synthetic
medication administration insertion.

Verify transaction rollback, unchanged stock balances,
absence of partial administration records and successful
recovery after removing the temporary failure condition.

## Persistence and integrity

Preventive completion records are inspected through a
reopened SQLite connection.

SQLite integrity and foreign key checks must succeed.

## HTTP and domain consistency

Authenticated preventive state and reminder responses
must match their domain registry equivalents.

## Operational boundaries

All acceptance data is synthetic.

The test environment uses temporary SQLite databases
and loopback HTTP servers.

No production farm database is required.

No schema migration is introduced.

No clinical assessment, automated prescription,
food safety clearance or notification delivery is introduced.

## Release criteria

Acceptance requires all seven integration tests and
the full 433-test regression suite to pass without
failures, errors, skipped tests or expected failures.

The previous 97 source files must remain unchanged.

The accepted source snapshot and SHA256 manifest
must include 99 source files.
