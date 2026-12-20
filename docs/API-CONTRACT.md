# AgriSmart API Contract V001

Local development only.

The application factory requires an explicit database
path. Synthetic testing uses temporary databases.

Supported capabilities:

- Health checking
- Farm registration
- Housing registration
- Livestock registration
- Population summaries
- Livestock inventory
- Sales and mortality events
- Event history

Identifiers are UUIDs.

HTTP error semantics:

- 404: Farm or livestock unavailable.
- 409: Registration or quantity conflict.
- 422: Invalid request.

The secure API factory implements development session
authentication and farm-scoped role enforcement.

Unauthenticated application construction requires an
explicit development-test option.

Production account enrolment, device authentication,
protected transport and deployment acceptance remain
outstanding.

Do not expose this development API to an untrusted
network or use it for real farm records.

Live HTTP tests bind exclusively to a temporary
127.0.0.1 port and shut down after acceptance.

NEXUS and Jarvis integration remain pending.