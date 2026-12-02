# Workspace & Engineering Rules

These standards apply to the entire Autonomous Multi-Agent Customer Operations Platform repository.

## 1. Language, Framework & Validation
- **Python**: Python 3.11+ is required across all backend services and scripts.
- **API Framework**: Use async **FastAPI** for all HTTP endpoints and background tasks.
- **Data Validation**: Use **Pydantic v2** (`pydantic >= 2.0`, `pydantic-settings`) for all request/response schemas, configuration, and structured agent outputs.

## 2. Database & Persistence
- **Engine**: PostgreSQL 16 with `pgvector` extension enabled.
- **ORM**: SQLAlchemy 2.0 in async mode using `asyncpg` (`postgresql+asyncpg://`).
- **Migrations & Models**: Use typed SQLAlchemy 2.0 `Mapped` / `mapped_column` declarations and explicit `AsyncSession` context managers.

## 3. Strict Security Rule (No Raw LLM SQL)
- **Never allow LLMs to generate or execute raw SQL strings.**
- All database reads and writes must happen exclusively through typed, parameterized Python functions (repository/service layer) using SQLAlchemy 2.0 ORM or Core expressions.

## 4. Agent Orchestration & Human-in-the-Loop (HITL)
- **LangGraph**: Use `PostgresSaver` for persistent graph state across turns and restarts.
- **HITL Approvals**: Use `interrupt_before` on sensitive/high-risk nodes (e.g., refunds >= KES 5,000, `COMPLETED` merchant disputes, expired claims, or `TIER_1` limit overrides) to require explicit Human Supervisor approval before execution.

## 5. Auditability
- **Mandatory Audit Trail**: Every state mutation (refunds, ticket status changes, account freezes, supervisor approvals/rejections) **must** write a corresponding entry to `audit_logs` with `thread_id`, `agent_node`, `action_taken`, `payload` (JSONB), and `approved_by`.
