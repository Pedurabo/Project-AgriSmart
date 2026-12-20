# AgriSmart Breeding Domain

Milestone: AGRI-03A

Database schema: V002

## Supported species

- Pigs
- Cattle
- Goats

## Pregnancy lifecycle

1. Register a breeding female.
2. Optionally identify a breeding male of the same species.
3. Record breeding date.
4. Optionally record expected delivery date.
5. Record birth or close the pregnancy.

Pregnancy states:

- active
- delivered
- ended

Only one active pregnancy is permitted per female.

## Birth registration

Birth registration atomically creates:

- Birth record.
- Live offspring batch, if applicable.
- Livestock registration event.
- Pregnancy closure.

Stillborn offspring are recorded but do not increase available
livestock population.

## Data protection

Operations are restricted to the applicable farm.

The V001 migration preserves existing livestock, housing,
farm and livestock event records.

No real farmer information is included in test fixtures.

## Limitations

Breeding and expected delivery dates are user-supplied.

The system does not diagnose pregnancy, prescribe treatment
or infer veterinary outcomes.

HTTP access control is implemented in AGRI-03B.
Offline synchronization and mobile reminders remain pending.