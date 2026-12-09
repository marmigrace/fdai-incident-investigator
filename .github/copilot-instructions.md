# Repository instructions

Read [AGENTS.md](../AGENTS.md) first, starting with its Start here section.

Review architecture, telemetry/evidence contracts, ADRs and threat model before writing code. Build a deliberately instrumented sample (web -> checkout -> catalogue/PostgreSQL/Redis) and a read-only investigator. Use Python 3.12, LangGraph, FastAPI, Pydantic, OpenTelemetry, `uv`, Ruff, mypy, pytest. Domain logic is independent of Azure/Kubernetes SDKs; adapters are typed and read-only.

Investigations gather metrics, exemplar traces, logs, deployment/config changes and runbooks; hypotheses distinguish evidence from inference, link evidence IDs and counter-evidence, and can report insufficient evidence. Never claim confirmed root cause without supporting telemetry. Local Compose substitutes support reproducible slow dependency, failed deployment, and database connection exhaustion scenarios. No cluster write permissions.