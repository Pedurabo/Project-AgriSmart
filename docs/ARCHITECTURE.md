# Architecture

## Client applications

- Native Android using Kotlin and Compose
- Responsive web using React and TypeScript

## Application core

- FastAPI backend
- Modular domain architecture
- Authentication and access control
- Input validation and audit history

## Persistence

- Room/SQLite is the primary operational store on each enrolled Android device.
- PostgreSQL is the planned server store for synchronized records, business services and shared identity; the existing Python/SQLite backend remains the development checkpoint.
- Versioned database migrations
- Controlled synchronisation

## Future capabilities

- MQTT device integration
- ESP32 sensor controllers
- Feed optimisation
- Agricultural analytics

AI must not independently diagnose animal diseases
or prescribe veterinary treatment.

## AGRI-01E architecture extension

See:

- [NEXUS Integration](NEXUS-INTEGRATION.md)
- [Self-hosted Deployment](SELF-HOSTED-DEPLOYMENT.md)
- [Intelligence and Surveillance](INTELLIGENCE-AND-SURVEILLANCE.md)

The agreed deployment is offline-first, independently
usable and incrementally scalable.

## AGRI-ARCH-02: local-first architecture decision

See [ADR-002: Local-first intelligence and data architecture](ADR-002-LOCAL-FIRST-INTELLIGENCE.md). This decision specifies offline domain operations, conflict handling, secure recovery, on-device intelligence and deferred shared NEXUS services. It is a design decision, not an implementation or production acceptance claim.
