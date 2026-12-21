# AgriSmart Android

Native Kotlin and Jetpack Compose application for Project AgriSmart.

## AGRI-07A.1

- Material 3 application shell
- Farm overview dashboard
- Five primary navigation destinations
- Livestock, feed, health and financial module navigation
- Android back navigation
- Explicit unavailable-data states
- AgriSmart application icon

## Current limitations

The application does not yet authenticate users, connect to the
backend, store farm records or synchronize data.

No dashboard metrics are fabricated.

The existing Python backend remains authoritative.

## Build

Requirements:

- JDK 17
- Android SDK platform 35
- Gradle wrapper 8.9

Run:

    gradlew.bat assembleDebug lintDebug

Development APKs are not production releases.
## AGRI-07A.2 - Local livestock registry

Version 0.2.0 introduces local farm setup, SQLite persistence,
individual and batch livestock registration, pig/cattle/goat
species, UUID identifiers, registration events, search,
filters, record details and home dashboard population totals.

Registration and its initial event are saved atomically.

Use synthetic records only. Authentication, housing,
sale/death workflows, encrypted storage, backup/export,
durable synchronization and production onboarding remain
pending. Local storage is separate from the backend database.

## AgriSmart 0.2.1 - Livestock registration correction

- Expanded livestock species from three to twelve.
- Chicken and additional poultry registration supported.
- Quantity is always visible during registration.
- Individual or batch classification follows quantity.
- SQLite schema version 2 expands supported species.
- Version 1 migration preserves farms, livestock and events.
- Physical device migration acceptance remains required.
