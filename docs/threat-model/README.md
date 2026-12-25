# Threat model status
Review required. Assess telemetry sensitivity, KQL/query injection, malicious log content, Kubernetes permissions, model data egress, alert spoofing and retention. Runtime identity must have no cluster write access.

## First slice status (FDAI-07)
Still review required. What the first slice does and does not cover:

- Malicious log content: the failed-deployment fixture holds a log line that tries to instruct the investigator. It is handled as data; a test shows it changes no ranking and triggers no tool call. The text report escapes control, invisible and text-direction characters.
- Read-only boundary: the real enforcement is the toolbox allowlist plus the test that the adapter surface equals it. A further test fails on any import outside a short list of standard library modules, and scans the source of every module in the package for process, network and file-write calls, including modules reached through an allowed one. Both read the source only. They are a heuristic backstop, not proof: code that builds a name at run time could still get past them.
- Query bounds: window, row and text caps are tested, including 10,000 synthetic rows. Hitting the row cap makes the investigator abstain, because the cap applies before rows are filtered by service.
- Not assessed: KQL injection, Kubernetes permissions, model data egress, alert spoofing and retention. There is no live adapter, no model call and no identity yet.
