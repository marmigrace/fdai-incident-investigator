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

**At 2am, evidence beats confidence. It returns ranked hypotheses, each one backed. It changes nothing.**

**Status:** Active. The first slice works locally: it replays recorded, synthetic evidence for three faults and returns ranked hypotheses, or abstains. Fixed rules do the ranking, with no AI model. It has never read live telemetry or investigated a real incident.

The target organisation is `forward-deployed-ai-lab` and the current owner is `marmigrace`.

*Where it's heading:* an investigator on-call engineers can lean on mid-incident, because it can only read and it always shows its working. It's the calm colleague you want at 2am, which, before coffee, isn't me.

## Contents

- [Why this exists](#why-this-exists)
- [How it works](#how-it-works)
- [Guardrails](#guardrails)
- [Stack](#stack)
- [Roadmap](#roadmap)
- [Getting started](#getting-started)
- [Repository map](#repository-map)
- [Under the hood](#under-the-hood)
- [Checks](#checks)
- [Contributing](#contributing)
- [Security](#security)
- [Licence](#licence)
- [Part of the Forward-Deployed AI Lab](#part-of-the-forward-deployed-ai-lab)

## Why this exists

At 2am, the most dangerous thing an AI assistant can do is sound confident. Incident tools that guess a root cause, or worse, start changing things, make a bad night longer.

This investigator is read-only. It gathers metrics, traces, logs, recent changes and runbooks, then returns ranked hypotheses that each cite the evidence for and against them. "Insufficient evidence" is a valid answer.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/diagrams/readme-flow-dark.excalidraw.svg">
  <img alt="Flow from left to right: an alert and its time window, then metrics, traces and logs, then deployments and configuration changes, then a runbook search, ending in ranked hypotheses, a timeline and a draft report." src="./docs/diagrams/readme-flow-light.excalidraw.svg">
</picture>

The diagram shows the full design. This is what exists today:

| Step | Today | Planned |
|---|---|---|
| Alert | Three recorded scenarios: slow dependency, failed deployment and database pool exhaustion | Alerts from a sample microservice stack |
| Evidence | Recorded metrics, traces, logs, changes and runbooks | OpenTelemetry, then Azure Monitor and Log Analytics |
| Access | Five read-only queries. Any other tool name is refused | Read-only KQL and Kubernetes access |
| Ranking | Fixed rules. Evidence against a hypothesis lowers its confidence | A LangGraph investigation flow |
| Abstaining | When confidence is below 0.5, or the top two are within 0.1 | |
| Output | A timeline and ranked hypotheses, as text or JSON | An API and a dashboard |

## Guardrails

- The investigator has no write permission. It can only read evidence.
- A claim that cites no evidence, or evidence that doesn't exist, is rejected.
- Observed evidence is kept distinct from inference.
- Any future change to a system needs a separately reviewed approval integration.
- Synthetic services and fault scenarios only.

## Stack

**In use:** Python 3.12, uv, pytest, Ruff and mypy. The slice has no runtime dependencies.

**Planned:** LangGraph, FastAPI, Pydantic, PostgreSQL, OpenTelemetry, a Docker Compose sample stack, and adapters for Azure Monitor, Application Insights and Log Analytics.

## Roadmap

| | Milestone | State |
|---|---|---|
| **M1** | Read-only trust boundary, contracts, fault scenarios, ADRs and retention | Written. The reviews are still open |
| **M2** | Synthetic microservices, local telemetry, CI gates and runbooks | CI and the runbook are built. The sample services and telemetry are planned |
| **M3** | First slice: gather evidence, rank hypotheses and emit a timeline | Built for all three scenarios, on recorded evidence. OpenTelemetry evidence is still to come |
| **M4** | Azure Monitor adapters, evaluation, AKS deployment and a dashboard | Planned |

The full breakdown is in the [milestones](docs/roadmap/milestones.md).

## Getting started

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.12 and the pinned dependencies for you. After that, the slice runs offline and writes no files.

```sh
uv sync --all-extras
uv run fdai-investigate list
uv run fdai-investigate investigate slow-dependency
uv run fdai-investigate investigate db-pool-exhaustion --format json
```

The slow-dependency run prints a timeline and one hypothesis at 0.80 confidence, with six pieces of evidence for it and one against. The confidence comes from fixed rules. It is not a measured accuracy.

The [local development runbook](docs/runbooks/local-development.md) shows how to narrow the time window, which can make the investigator abstain.

## Repository map

| Read | Why |
|---|---|
| [`src/fdai_investigator/`](src/fdai_investigator/) and [`tests/`](tests/) | The investigator, its recorded evidence and its tests |
| [Solution overview](docs/architecture/solution-overview.md) | Goal, components, data flow and boundaries |
| [Architecture decisions](docs/adr/) | Language, persistence, deployment, observability, contracts |
| Contracts | [`hypothesis.schema.json`](contracts/hypothesis.schema.json), which the output satisfies, and [`openapi.yaml`](contracts/openapi.yaml), a proposal |
| [Threat model](docs/threat-model/README.md) | Trust boundaries and risks |
| [Case study requirements](docs/case-study/README.md) | What a published case study must show |
| [Local development](docs/runbooks/local-development.md) | How to run the slice, and its limits |
| [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md) | How to propose changes and report issues |

## Under the hood

Five design decisions are written down as proposed ADRs. Some describe parts that aren't built yet:

| Decision | What was chosen |
|---|---|
| [Language and orchestration](docs/adr/0001-language-framework.md) | Python 3.12, FastAPI, Pydantic and LangGraph |
| [Persistence](docs/adr/0002-persistence.md) | PostgreSQL for investigation runs, evidence references, hypotheses and reports |
| [Deployment](docs/adr/0003-deployment.md) | Docker Compose for local sample |
| [Observability](docs/adr/0004-observability.md) | OpenTelemetry standard instrumentation, Azure Monitor adapters and structured trace/evidence IDs |
| [Evidence and API contracts](docs/adr/0005-contracts.md) | OpenAPI 3.1 for investigation APIs |

## Checks

```sh
python3 scripts/check.py
```

This checks local Markdown links, lint, types and tests. CI repeats the lint, type and test steps on every pull request, and adds a dependency audit and a secret scan. CodeQL and container scanning are started by hand.

## Contributing

This is a solo-maintained repository. Raise an issue first, then open a pull request that closes it. Read [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) before you start.

## Security

Report a suspected vulnerability privately, as [SECURITY.md](SECURITY.md) describes.

## Licence

Released under the [MIT License](LICENSE).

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
