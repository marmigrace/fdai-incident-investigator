# Case study status

Not published yet. The first slice is built, on synthetic fixtures only. After measured fault scenarios, document expected evidence, diagnosis method, top-k accuracy, evidence coverage, latency/cost, limitations, and reproducible local demonstration. Distinguish observed evidence from inference.

## Draft status (FDAI-07 first slice)
Only recorded synthetic fixtures were replayed, so nothing here is a measured result for a real system.

| Scenario | Top hypothesis | Confidence | Source |
|---|---|---|---|
| slow-dependency | slow dependency | 0.80 | `tests/evals/test_fault_replay.py` |
| failed-deployment | failed deployment | 0.69 | same file, own row |
| db-pool-exhaustion | DB pool exhaustion | 0.80 | same |

Support evidence must come from the alerted service, while conflict evidence may come from any service. That is conservative: it can lower confidence and never raises it, which is why failed-deployment is 0.69. An answer must also stand on the alerted service's own evidence, so evidence elsewhere can't produce an answer that this service's evidence would not give.

These pass because the fixtures and rules were written together. They show the logic works as designed. They are not accuracy, latency or cost measurements and do not show real incident recovery. Top-k accuracy on unseen scenarios is not measured.
