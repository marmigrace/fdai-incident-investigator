# fdai-incident-investigator

Read-only, evidence-backed incident investigation for a deliberately instrumented sample microservice application.

**Status:** Architecture and contract proposal; no investigator or demo services yet. Target organization `forward-deployed-ai-lab`; current owner `marmigrace`.

Use Python 3.12, LangGraph, OpenTelemetry, local Docker Compose substitutes, and Azure Monitor adapters. The MVP has no cluster write permission. Hypotheses must cite evidence and counter-evidence; allow “insufficient evidence.” Review architecture, ADRs, schemas, threat model, and milestone proposal before implementing.