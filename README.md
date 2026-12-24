<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme/hero-dark.svg">
  <img src="assets/readme/hero-light.svg" width="100%" alt="Incident Investigator, part of the Forward-Deployed AI Lab: read-only, evidence-backed incident investigation for an instrumented sample microservice app. From an alert and time window it reads metrics, traces, logs, changes and runbooks, and returns ranked hypotheses that each cite evidence.">
</picture>

<h1 align="center">Incident Investigator</h1>

<p align="center">
  <img src="https://img.shields.io/badge/lab-Forward--Deployed%20AI-2B6A8F?style=flat-square" alt="Forward-Deployed AI Lab">
  <img src="https://img.shields.io/badge/status-first%20slice%2C%20fixtures%20only-B26B00?style=flat-square" alt="Status: first slice, recorded fixtures only">
  <img src="https://img.shields.io/badge/data-synthetic%20only-A0473A?style=flat-square" alt="Data: synthetic only">
  <img src="https://img.shields.io/badge/project-Incident%20Investigator-5B6773?style=flat-square" alt="Project: Incident Investigator">
</p>

<p align="center">
  <a href="#why-this-exists">Why</a> |
  <a href="#how-it-will-work">How it works</a> |
  <a href="#guardrails">Guardrails</a> |
  <a href="#getting-started">Getting started</a> |
  <a href="#roadmap">Roadmap</a> |
  <a href="#repository-map">Map</a> |
  <a href="#contributing">Contributing</a> |
  <a href="#part-of-the-forward-deployed-ai-lab">The lab</a>
</p>

**At 2am, evidence beats confidence. It returns ranked hypotheses, each one backed. It changes nothing.**

**Status:** Active. A first slice exists: a read-only investigator that replays recorded synthetic fixtures for the three fault scenarios. There is no live telemetry, no OpenTelemetry stack, no Azure adapter, no LangGraph flow and no real incident has been investigated. Everything else below is still the plan. The target organisation is `forward-deployed-ai-lab` and the current owner is `marmigrace`.

*Where it's heading:* an investigator on-call engineers can lean on mid-incident, because it can only read and it always shows its working. It's the calm colleague you want at 2am, which, before coffee, isn't me.

## Why this exists

At 2am, the most dangerous thing an AI assistant can do is sound confident. Incident tools that guess a root cause, or worse, start changing things, make a bad night longer.

This investigator is designed to be read-only. It will gather metrics, traces, logs, recent changes and runbooks, then return ranked hypotheses that each cite evidence and counter-evidence. "Insufficient evidence" will be a valid answer.

## How it will work

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/diagrams/readme-flow-dark.excalidraw.svg">
  <img alt="Flow from left to right: an alert and its time window, then metrics, traces and logs, then deployments and configuration changes, then a runbook search, ending in ranked hypotheses, a timeline and a draft report." src="./docs/diagrams/readme-flow-light.excalidraw.svg">
</picture>

The first slice will run the slow-dependency scenario, gather mocked and OpenTelemetry evidence, rank hypotheses and emit a timeline. The failed-deployment and DB pool scenarios are tested after that.

## Guardrails

- The MVP has no cluster write permission. KQL and Kubernetes access are read-only.
- Hypotheses must cite evidence and counter-evidence.
- Observed evidence is kept distinct from inference.
- Any future mutation needs a separately reviewed approval integration.
- Synthetic services and fault scenarios only: slow dependency, failed deployment, DB pool exhaustion.

## Planned stack

Python 3.12, LangGraph, OpenTelemetry and Docker Compose substitutes, with Azure Monitor, Application Insights and Log Analytics adapters.

Review the architecture, ADRs, contracts, threat model and milestones before implementing.

## Getting started

Run the first slice offline (Python 3.12 and [uv](https://docs.astral.sh/uv/); no runtime dependencies):

```bash
uv sync --all-extras
uv run fdai-investigate list
uv run fdai-investigate investigate slow-dependency
uv run fdai-investigate investigate db-pool-exhaustion --format json
```

It reads only recorded, synthetic fixtures and prints a timeline and ranked hypotheses, or abstains. Then read the [solution overview](docs/architecture/solution-overview.md), then the [architecture decisions](docs/adr/), [contracts](contracts/openapi.yaml), [threat model](docs/threat-model/README.md) and [milestones](docs/roadmap/milestones.md).

The [local development runbook](docs/runbooks/local-development.md) has the replay commands. `make up` and `make down` still wait for the sample stack.

## Under the hood

Five design decisions are already written down as proposed ADRs:

| Decision | What was chosen |
|---|---|
| [Language and orchestration](docs/adr/0001-language-framework.md) | Python 3.12, FastAPI, Pydantic and LangGraph |
| [Persistence](docs/adr/0002-persistence.md) | PostgreSQL for investigation runs, evidence references, hypotheses and reports |
| [Deployment](docs/adr/0003-deployment.md) | Docker Compose for local sample |
| [Observability](docs/adr/0004-observability.md) | OpenTelemetry standard instrumentation, Azure Monitor adapters and structured trace/evidence IDs |
| [Evidence and API contracts](docs/adr/0005-contracts.md) | OpenAPI 3.1 for investigation APIs |

The quality gates already in `.github/workflows/` are CI, CodeQL code scanning, container image scanning and a release workflow. Most jobs only do real work once code exists. A dev container, Docker Compose file and `.env.example` are ready for local development.

The project is meant to show SRE and observability, OpenTelemetry instrumentation, KQL and Azure Monitor, evidence-ranked root-cause analysis and least privilege.

## Roadmap

| | Milestone |
|---|---|
| **M1** | Review read-only trust boundary, telemetry/evidence contracts, fault scenarios, ADRs and retention |
| **M2** | Instrument synthetic microservices and local Compose telemetry; add CI/security gates and runbooks |
| **M3** | First slice: run slow-dependency scenario, gather mocked/OTel evidence, rank hypotheses, emit timeline; test failed-deployment and DB pool scenarios |
| **M4** | Add Azure Monitor/KQL adapters, evaluation, AKS/Bicep deployment and operational dashboard. Keep runtime read-only |

Full breakdown: [milestones](docs/roadmap/milestones.md).

## Repository map

| Read | Why |
|---|---|
| [Solution overview](docs/architecture/solution-overview.md) | Goal, components, data flow and boundaries |
| [Architecture decisions](docs/adr/) | Language, persistence, deployment, observability, contracts |
| Contracts | [`hypothesis.schema.json`](contracts/hypothesis.schema.json), [`openapi.yaml`](contracts/openapi.yaml) |
| [Threat model](docs/threat-model/README.md) | Trust boundaries and risks |
| [Case study requirements](docs/case-study/README.md) | What a published case study must show |
| Runbooks | [local development](docs/runbooks/local-development.md) |
| [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md) | How to propose changes and report issues |

## Checks

Run `make lint typecheck test test-integration eval security-scan` before you push, or `python3 scripts/check.py` for the offline subset. CI runs the baseline check on every pull request.

## Contributing

This is a solo-maintained repository. Raise an issue first, then open a pull request that closes it. Read [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) before you start. Report vulnerabilities as [SECURITY.md](SECURITY.md) describes.

## Licence

No licence is granted. All rights reserved.

## Part of the Forward-Deployed AI Lab

Nine small, honest projects that show how AI gets deployed inside an enterprise: governed, measured and safe to run.

| | Project | What it shows |
|---|---|---|
|  | [Enterprise RAG](https://github.com/marmigrace/fdai-enterprise-rag) | Policy answers with verified citations |
|  | [Agentic Workflows](https://github.com/marmigrace/fdai-agentic-workflows) | Durable investigations, human-approved writes |
|  | [Multi-Agent Research](https://github.com/marmigrace/fdai-multi-agent-research) | Cited reports; does more agents help? |
|  | [LLM Evaluation](https://github.com/marmigrace/fdai-llm-evaluation) | Reproducible evals for RAG and agents |
|  | [AI Gateway](https://github.com/marmigrace/fdai-ai-gateway) | One governed front door to model APIs |
|  | [AI FinOps](https://github.com/marmigrace/fdai-ai-finops) | What AI costs, and what it delivered |
| ⭐ | **Incident Investigator** | Read-only, evidence-backed incident analysis |
|  | [Enterprise Integration](https://github.com/marmigrace/fdai-enterprise-integration) | Event-driven contract processing |
|  | [FDAI Portfolio](https://github.com/marmigrace/fdai-portfolio) | The catalogue and case studies for all nine |

---

<p align="center"><img src="assets/readme/obie-and-yuki.png" width="120" alt="Cartoon sticker of two long-haired dachshunds peeking over a laptop that shows a green tick: Yuki, cream with red speckles, on the left and Obie, black and tan, on the right. AI-generated with Gemini."><br><sub>Code review by Yuki (left) and Obie (right). Their approval process is mostly snacks. Illustration AI-generated with Gemini.</sub></p>

<p align="center"><a href="https://github.com/marmigrace"><img src="assets/readme/avatar.png" height="120" alt="Marmi's avatar, a marker caricature"></a><br><sub>Built by <a href="https://github.com/marmigrace">Marmi</a>: AI does the heavy lifting, plain code says pass or fail, and a person signs off.</sub></p>
