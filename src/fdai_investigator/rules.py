"""Fixed hypothesis rules. Deterministic: same evidence in, same ranking out."""

from __future__ import annotations

from dataclasses import dataclass

from .models import Evidence


@dataclass(frozen=True)
class Signal:
    kind: str
    weight: int = 1
    name: str | None = None
    contains: str | None = None
    min_value: float | None = None
    max_value: float | None = None  # exclusive upper bound

    def matches(self, e: Evidence) -> bool:
        if e.kind != self.kind:
            return False
        if self.name is not None and e.name != self.name:
            return False
        if self.contains is not None and self.contains.lower() not in e.text.lower():
            return False
        if self.min_value is not None and (e.value is None or e.value < self.min_value):
            return False
        return not (self.max_value is not None and (e.value is None or e.value >= self.max_value))


@dataclass(frozen=True)
class Rule:
    id: str
    statement: str
    support: tuple[Signal, ...]
    conflict: tuple[Signal, ...]
    runbook_term: str
    checks: tuple[str, ...]


RULES = (
    Rule(
        id="H-slow-dependency",
        statement="A downstream dependency is responding slowly and is slowing its callers.",
        support=(
            Signal("metric", 2, name="dependency_latency_p95_ms", min_value=1000),
            Signal("trace", 2, name="span_duration_ms", min_value=1000),
            Signal("log", 1, contains="timeout"),
            Signal("metric", 1, name="http_p95_ms", min_value=1000),
        ),
        conflict=(Signal("metric", name="dependency_latency_p95_ms", max_value=500),),
        runbook_term="slow dependency",
        checks=(
            "Compare callee latency with its own baseline from another caller.",
            "Check callee saturation (CPU, queue depth) in the same window.",
        ),
    ),
    Rule(
        id="H-failed-deployment",
        statement="A recent deployment failed and the new version is not serving traffic.",
        support=(
            Signal("config_change", 3, name="deployment_failed"),
            Signal("log", 2, contains="readiness probe failed"),
            Signal("log", 1, contains="crashloopbackoff"),
            Signal("metric", 2, name="pod_restarts", min_value=3),
            Signal("metric", 1, name="error_rate", min_value=0.2),
        ),
        conflict=(
            Signal("config_change", name="deployment_succeeded"),
            Signal("metric", name="pod_restarts", max_value=1),
        ),
        runbook_term="failed deployment",
        checks=(
            "Read the rollout status and events of the failed revision.",
            "Compare the failed revision's config with the last good revision.",
        ),
    ),
    Rule(
        id="H-db-pool-exhaustion",
        statement="The database connection pool is exhausted, so requests wait for a connection.",
        support=(
            Signal("metric", 2, name="db_pool_in_use_ratio", min_value=0.95),
            Signal("metric", 2, name="db_pool_wait_ms", min_value=500),
            Signal("log", 2, contains="connection pool exhausted"),
            Signal("config_change", 1, contains="pool"),
        ),
        conflict=(Signal("metric", name="db_pool_in_use_ratio", max_value=0.7),),
        runbook_term="connection pool",
        checks=(
            "Read the pool size setting and its recent change history.",
            "Check for long-running transactions holding connections.",
        ),
    ),
)
