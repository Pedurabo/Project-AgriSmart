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