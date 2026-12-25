# Threat model status
Review required. Assess telemetry sensitivity, KQL/query injection, malicious log content, Kubernetes permissions, model data egress, alert spoofing and retention. Runtime identity must have no cluster write access.

## First slice status (FDAI-07)
Still review required. What the first slice does and does not cover:

- Malicious log content: the failed-deployment fixture holds a log line that tries to instruct the investigator. It is handled as data; a test shows it changes no ranking and triggers no tool call.
- Read-only boundary: the real enforcement is the toolbox allowlist plus the test that the adapter surface equals it. A further test scans the source with the AST for network, process and file-write use. That scan is a heuristic backstop, not proof.
- Query bounds: window, row and text caps are tested, including 10,000 synthetic rows.
- Not assessed: KQL injection, Kubernetes permissions, model data egress, alert spoofing and retention. There is no live adapter, no model call and no identity yet.
