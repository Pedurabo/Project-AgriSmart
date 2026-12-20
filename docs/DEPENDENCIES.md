# AgriSmart Dependency Governance

The initial tested platform is Windows with Python 3.13.

requirements.lock records installed versions of FastAPI,
Uvicorn, Pydantic and their required dependency closure
for the tested environment.

This is an environment-specific version snapshot rather
than a universally portable or hash-verified lock.

Before production:

- Review all dependency licences.
- Review dependency security advisories.
- Produce an approved hash-verified dependency lock.
- Validate installation in an isolated environment.
- Retest the complete application.

Do not automatically upgrade the host Python environment.

No commercial service dependency is introduced by this
checkpoint.