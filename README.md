<div align="center">

# 🎓 AI Exam Assistant

**An open-source, multi-agent study companion built on the latest Microsoft AI stack.**

Microsoft Agent Framework · Azure AI Foundry (Foundry IQ agentic retrieval) · GraphRAG · Agent evaluations in CI

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10–3.12](https://img.shields.io/badge/python-3.10--3.12-3776AB.svg)](backend/pyproject.toml)
[![Agent Framework](https://img.shields.io/badge/Microsoft%20Agent%20Framework-1.11-5E2CA5.svg)](https://github.com/microsoft/agent-framework)
[![GraphRAG](https://img.shields.io/badge/GraphRAG-3.1-0A7E07.svg)](https://github.com/microsoft/graphrag)
[![Runs offline](https://img.shields.io/badge/runs%20offline-no%20keys%20needed-brightgreen.svg)](#-quickstart-offline--no-azure-no-keys)

</div>

---

## What is this?

**AI Exam Assistant** turns any study corpus (certification syllabus, course notes, a textbook) into a grounded, multi-agent tutor that:

- 💬 **answers questions** strictly from the material, always citing its sources;
- 📝 **generates and grades adaptive practice exams** with traceable, non-invented questions;
- 🗺️ **builds a concept map** of the syllabus with **GraphRAG**, so students can *see* how topics connect and get true syllabus-wide ("what are the main themes?") answers a vanilla RAG chatbot can't;
- 📊 **coaches** the learner by spotting weak topics and proposing a focus plan.

It ships with a ready-to-index demo corpus for the **Microsoft Azure Fundamentals (AZ-900)** certification, and a **fully offline mode** so you can clone and run it in under a minute with **no Azure account and no API keys**.

> This is a reference **accelerator**, not a SaaS product — intentionally free of auth/billing/multi-tenant plumbing so the interesting parts (agents, retrieval, evaluation) stay front and centre.

---

## Why it's different

| Most RAG chatbots | AI Exam Assistant |
|---|---|
| Single LLM call over top-k chunks | **Multi-agent orchestration** (coordinator → tutor / exam / analytics) on Microsoft Agent Framework |
| Answers may drift or invent | **Grounded + cited** everywhere; questions validated against the source |
| Can't answer "what are the main topics?" | **GraphRAG global search** + a visual **concept map** |
| "Trust me" quality | **Agent evaluation gate in CI** (groundedness, sources, and optional Azure agentic evaluators) |
| Bring-your-own cloud to even try it | **Runs offline** with zero credentials; scales up to full Azure Foundry |

---

## Architecture

![AI Exam Assistant architecture — Microsoft Agent Framework, Azure AI Foundry (Foundry IQ), GraphRAG and models](docs/images/architecture.png)

> Diagram illustrates the Azure deployment; model defaults have since changed. Generation prompt: [`docs/architecture-diagram-prompt.md`](docs/architecture-diagram-prompt.md).

<details>
<summary>Text version (Mermaid)</summary>

```mermaid
flowchart TD
    UI["React 19 + Vite + TS<br/>Chat · Exam Runner · Concept Map · Dashboard"]
    UI -- "REST + SSE /api" --> API["FastAPI backend"]

    subgraph AF["Microsoft Agent Framework 1.11"]
      COORD["Coordinator (router)"]
      TUTOR["Tutor agent"]
      EXAM["Exam agent"]
      QGEN["Question generator"]
      VAL["Validator"]
      ANALYTICS["Analytics agent"]
      COORD --> TUTOR
      COORD --> EXAM
      COORD --> ANALYTICS
      EXAM --> QGEN --> VAL
    end
    API --> COORD

    subgraph KNOW["Knowledge"]
      FIQ["Foundry IQ<br/>agentic retrieval"]
      GR["GraphRAG<br/>concept map + global search"]
      LOCAL["Local corpus retriever<br/>(offline fallback)"]
    end
    TUTOR --> KNOW
    QGEN --> KNOW

    subgraph AZURE["Azure AI Foundry"]
      SEARCH["Azure AI Search"]
    end
    MODELS["Models<br/>Gemini defaults or configured deployments"]
    FIQ --> SEARCH
    AF --> MODELS

    EVAL["Evaluation gate (CI)<br/>groundedness · sources · Azure agentic evaluators"]
    API -.-> EVAL
```

</details>

**Model roles**: `gemini-4-hydrogen` tutor · `gemini-3.5-flash-lite` routing · `gemini-4-carbon` deep validation. The evaluation judge and GraphRAG indexing/embeddings remain on Azure OpenAI and are configured separately. The Gemini API has no EU data residency guarantee.

See **[ARCHITECTURE.md](ARCHITECTURE.md)** for the full design, the query-mode strategy (Local / Global / DRIFT), and the grounded question-generation pipeline.

---

## 🚀 Quickstart (offline — no Azure, no keys)

```bash
git clone https://github.com/Nambu89/AI_Exam_Assistant.git
cd AI_Exam_Assistant

# Backend (offline mode = deterministic, credential-free)
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e "backend[dev]"
MODEL_PROVIDER=local uvicorn app.main:app --app-dir backend --port 8000

# Frontend (in a second terminal)
cd frontend && npm install && npm run dev              # http://localhost:5173
```

For Gemini, set `MODEL_PROVIDER=gemini` and `GOOGLE_API_KEY` in `backend/.env`.
For Azure OpenAI or Foundry, set the model names to your own Azure deployment names.

In offline mode the tutor answers extractively from the corpus, exams are built by the
deterministic grounded question builder, and the concept map is generated by a
co-occurrence graph — so every screen works with **no model calls**.

Run the tests and the evaluation gate:

```bash
cd backend && pytest                                   # offline backend test suite
python evals/run_eval.py --gold ../data/eval/gold_qa.jsonl --out report.json
```

---

## ☁️ Full Microsoft mode (Azure AI Foundry)

```bash
azd up          # provisions Foundry + AI Search + Container Apps + Key Vault + observability
```

Then set `MODEL_PROVIDER=foundry`, point the app at your Foundry project, and set
`CHAT_MODEL`, `ROUTER_MODEL`, and `REASONING_MODEL` to your Azure deployment names.
This unlocks cloud reasoning, **Foundry IQ** agentic retrieval, real **GraphRAG** indexing (`python -m app.ingest && graphrag index --root backend/graphrag`), and the framework-native orchestration patterns (Handoff / Concurrent / Magentic) in `app/agents/af_orchestration.py`.

Infra lives in [`infra/`](infra) (Bicep) and [`azure.yaml`](azure.yaml). Every credential is a
managed identity — **no keys in source**. Config reference: [`backend/.env.example`](backend/.env.example).

---

## The evaluation gate 🧪

Agents are tested like code. `backend/evals/run_eval.py` runs the gold Q&A set through the
orchestrator and enforces thresholds (groundedness + source citation), failing the build if
quality regresses. On PRs, `.github/workflows/agent-eval.yml` runs it against Azure and can also
invoke Microsoft's official [`ai-agent-evals`](https://github.com/microsoft/ai-agent-evals) action
(Intent Resolution, Task Adherence, Tool Call Accuracy…). Details: [`backend/evals/README.md`](backend/evals/README.md).

The Azure evaluation is skipped unless the Actions repository variables `AZURE_CLIENT_ID`,
`AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `FOUNDRY_PROJECT_ENDPOINT`, and `AZURE_SEARCH_ENDPOINT`
are all set. Configure them under **Settings → Secrets and variables → Actions → Variables** and
set up the OIDC federated credential described in the workflow to enable the gate.

---

## Project status & honesty

This repo was built and **verified in offline mode** (the backend test suite passes, but the
evaluation gate currently fails its quality thresholds; `az bicep build` is clean). The **Azure
cloud path is written to the verified July-2026 APIs but
has not been run end-to-end against a live Foundry resource here** — treat the cloud code as a
faithful, well-isolated reference to validate against your subscription. Two API surface details in
Agent Framework 1.11 were still stabilising at build time and are isolated in
`app/clients/agent_factory.py` with fallbacks (see [ARCHITECTURE.md](ARCHITECTURE.md#version-notes)).

The demo corpus under [`data/corpus/az-900`](data/corpus/az-900) is **original study material** written
for this project (MIT-licensed like the rest); it is a study aid, not official Microsoft content.

---

## Repository layout

```
backend/     FastAPI app · agents · knowledge (Foundry IQ / GraphRAG / local) · evals
frontend/    React 19 + Vite + TS + Tailwind v4 (chat, exam, concept map, dashboard)
data/        demo corpus (AZ-900) + gold evaluation set
infra/       Bicep modules + azure.yaml (azd up)
docs/        API contract + design docs
.github/     CI (offline tests) + agent-evaluation gate
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Issues and PRs welcome.

## License

[MIT](LICENSE) © 2026 Fernando Prada ([@Nambu89](https://github.com/Nambu89))

<div align="center"><sub>Built to show what a modern, grounded, evaluated multi-agent app looks like on Microsoft's 2026 AI stack.</sub></div>
