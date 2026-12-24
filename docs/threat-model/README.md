# Threat model status
Review required. Assess telemetry sensitivity, KQL/query injection, malicious log content, Kubernetes permissions, model data egress, alert spoofing and retention. Runtime identity must have no cluster write access.

## First slice status (FDAI-07)
Still review required. What the first slice does and does not cover:

- Malicious log content: the failed-deployment fixture holds a log line that tries to instruct the investigator. It is handled as data; a test shows it changes no ranking and triggers no tool call.
- Read-only boundary: tests assert the adapter surface equals the allowlist, no write-style tool name exists or can be called, and the package imports no network, process or OS modules.
- Query bounds: window, row and text caps are tested, including 10,000 synthetic rows.
- Not assessed: KQL injection, Kubernetes permissions, model data egress, alert spoofing and retention. There is no live adapter, no model call and no identity yet.
