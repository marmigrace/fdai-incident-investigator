# Solution overview

## Goal and first slice
Investigate synthetic incidents in a deliberately instrumented microservice stack and return ranked hypotheses with evidence IDs, counter-evidence, confidence and recommended checks. MVP is strictly read-only.

## Components
Sample web -> checkout-api -> catalogue-api -> PostgreSQL/Redis; OpenTelemetry instrumentation/collector; local Compose telemetry substitutes; Azure Monitor/App Insights/Log Analytics adapters; LangGraph investigation flow; KQL and Kubernetes APIs are read-only.

## Flow and safety
Receive alert/time window -> query metrics -> retrieve traces/logs -> inspect deployment/config changes -> search runbooks -> rank/verify hypotheses -> timeline and draft report. Distinguish observed evidence from inference. Include fault scenarios for slow dependency, failed deployment and DB pool exhaustion. No write permission; future mutations would require separately reviewed approval integration.