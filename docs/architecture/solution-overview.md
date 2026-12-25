# Solution overview

## Goal and first slice
Investigate synthetic incidents in a deliberately instrumented microservice stack and return ranked hypotheses with evidence IDs, counter-evidence, confidence and recommended checks. MVP is strictly read-only.

## Components
Sample web -> checkout-api -> catalogue-api -> PostgreSQL/Redis; OpenTelemetry instrumentation/collector; local Compose telemetry substitutes; Azure Monitor/App Insights/Log Analytics adapters; LangGraph investigation flow; KQL and Kubernetes APIs are read-only.

## Flow and safety
Receive alert/time window -> query metrics -> retrieve traces/logs -> inspect deployment/config changes -> search runbooks -> rank/verify hypotheses -> timeline and draft report. Distinguish observed evidence from inference. Include fault scenarios for slow dependency, failed deployment and DB pool exhaustion. No write permission; future mutations would require separately reviewed approval integration.

## Implemented first slice (FDAI-07)
Status: implemented and mock-tested against recorded synthetic fixtures. Not measured on any real system and not independently reviewed.

- `src/fdai_investigator/telemetry.py`: recorded-fixture adapter with five query methods only (`query_metrics`, `query_traces`, `query_logs`, `query_changes`, `search_runbooks`). `ReadOnlyToolbox` refuses every other tool name. Bounds: window at most 1 hour, 50 rows by default (200 maximum), report text shown clipped to 300 characters (scoring sees the full text); a hit cap sets `truncated` and the investigator abstains. The fixture loader refuses malformed, non-finite or oversized records.
- `src/fdai_investigator/rules.py` and `investigator.py`: fixed, deterministic rules. Support evidence must come from the alerted service; conflict evidence may come from any service. Each hypothesis carries supporting and conflicting evidence IDs, `is_inference`, confidence (conflicts subtract; evidence from a single kind is capped at 0.4; the maximum is 0.9) and recommended checks. The investigator abstains when the best confidence is below 0.5, when the top two are within 0.1, when nothing supports any hypothesis, or when a query hit its row cap. The first two tests must pass twice: on the alerted service's own evidence, then with conflicts from every service counted. If the two passes rank a different hypothesis first, it abstains. Log and change text counts only when the phrase is stated, so "no timeout" is not support; this is a word check, not language understanding. Claims that cite no evidence or unknown IDs are rejected and listed.
- `src/fdai_investigator/cli.py`: `fdai-investigate list | investigate <scenario>`; output is deterministic.
- Hypothesis output satisfies the published `contracts/hypothesis.schema.json` (checked by a contract test); the schema is unchanged.
- Adapter boundary for FDAI-02 (eval) and FDAI-04 (workflow): `Report.to_dict()` is the only interface. No sibling-repo stub or call exists yet.
- Not implemented: OpenTelemetry, Compose telemetry, Azure Monitor/KQL, Kubernetes, LangGraph, the API in `openapi.yaml`.
