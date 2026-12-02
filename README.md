# SteweyAI — Autonomous Multi-Agent Customer Operations Platform

An enterprise-grade, Human-in-the-Loop (HITL) multi-agent customer operations platform built for a Kenyan fintech/mobile payments company (supporting **KES** currency). It automates low-risk `FAILED_TIMEOUT` refunds under strict SOPs while pausing high-value, disputed, or KYC-restricted claims for Human Supervisor approval.

## System Architecture

```mermaid
flowchart TD
    User["Customer / Ops Supervisor (Next.js UI)"] -->|SSE / REST| API["FastAPI Backend + Guardrails"]
    API -->|Prompt Injection & PII Check| Triage["1. Triage Agent (gemini-2.5-flash)"]
    Triage --> Context["2. Context Gatherer (Typed SQLAlchemy + pgvector RAG)"]
    Context --> Eval["3. Policy Evaluator (gemini-2.5-pro)"]
    Eval -->|AUTO_APPROVE < KES 5,000| Exec["4. Action Executor (Hard Cap + Audit Log)"]
    Eval -->|REQUIRE_HITL >= KES 5,000 / Dispute| Gate["HITL Approval Gate (interrupt_before)"]
    Gate -->|Supervisor Approves| Exec
    Eval -->|REJECT / NEEDS_INFO| Resp["5. Customer Responder"]
    Exec --> Resp
    API -.->|OpenTelemetry Spans| Phoenix["Arize Phoenix (:6006)"]
```

## Tech Stack
- **Orchestration**: LangGraph with `AsyncPostgresSaver` (`interrupt_before` HITL checkpointing)
- **LLMs & Embeddings**: Google Gemini (`gemini-2.5-flash`, `gemini-2.5-pro`, `text-embedding-004`)
- **Database & Vector Store**: PostgreSQL 16 + `pgvector` + SQLAlchemy 2.0 (`asyncpg`)
- **Backend**: FastAPI (async + SSE streaming) + Pydantic v2
- **Frontend**: Next.js 14 (App Router), TypeScript, Tailwind CSS
- **Observability**: Arize Phoenix (`openinference-instrumentation-langchain`)

## Evaluation Benchmark (`backend/evals/run_evals.py`)
The 25-case benchmark suite (`backend/evals/dataset.json`) tests auto-refunds, HITL escalations, policy rejections, ambiguous queries, and adversarial prompt-injection/SQL-injection attempts.

| Metric | Target | Notes |
| --- | --- | --- |
| Total Test Cases | 25 | 5 categories × 5 cases |
| Routing & Decision Accuracy | Run locally | Populated in `backend/evals/benchmark_results.md` |
| False Auto-Approval Rate | **0.0%** | Enforced by `action_executor.py` hard cap + guardrails |
| Policy Citation Faithfulness | Run locally | Cites `refund_policy.md`, `kyc_limits.md`, `fraud_response.md` |

## Local Setup

### Option A: Full-Stack Docker Compose
1. Copy `.env.example` to `.env` and set `GEMINI_API_KEY`.
2. Start all services:
   ```powershell
   docker compose up --build -d
   ```
3. Seed the database:
   ```powershell
   docker compose exec backend python -m app.db.seed
   ```

### Option B: Local Development
```powershell
docker compose up -d db phoenix
python -m venv backend\.venv
backend\.venv\Scripts\pip install -r backend\requirements.txt
cd backend
.\.venv\Scripts\python -m app.db.seed
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```
In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```

### Run Evaluation Benchmark
```powershell
cd backend
.\.venv\Scripts\python -m evals.run_evals
```
# steweyAi
