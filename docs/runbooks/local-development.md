# Local development runbook

Use synthetic telemetry and local substitutes only. Never use real incident logs.

## First slice (implemented)
Needs Python 3.12 and uv. No cloud, no network after install, no spend.

```bash
uv sync --all-extras                 # install pinned dev tools
uv run fdai-investigate list         # the three fixed scenarios
uv run fdai-investigate investigate slow-dependency
uv run fdai-investigate investigate failed-deployment --format json
make lint typecheck test test-integration eval security-scan
python3 scripts/check.py
```

Replay is deterministic: the same scenario and window give byte-identical output. A narrower window (`--start`, `--end`, ISO-8601 with offset, at most 1 hour) can make the investigator abstain. Nothing needs cleanup; the tool writes no files.

## Later (not implemented)
The sample stack, `make up`, `make down` and live adapters come in later milestones. Verify every adapter stays read-only.
