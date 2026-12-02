from contextlib import asynccontextmanager
from typing import AsyncGenerator

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from openinference.instrumentation.langchain import LangChainInstrumentor
from phoenix.otel import register

from app.agents.action_executor import action_executor_node
from app.agents.context_gatherer import context_gatherer_node
from app.agents.policy_evaluator import policy_evaluator_node
from app.agents.responder import responder_node
from app.agents.state import OpsAgentState
from app.agents.triage import triage_node
from app.config import settings

_TRACING_INITIALIZED = False


def init_phoenix_tracing() -> None:
    """Configure OpenTelemetry tracing to Arize Phoenix."""
    global _TRACING_INITIALIZED
    if _TRACING_INITIALIZED:
        return

    tracer_provider = register(
        project_name="stewey-ops-platform",
        endpoint=f"{settings.PHOENIX_COLLECTOR_ENDPOINT}/v1/traces",
    )
    LangChainInstrumentor().instrument(tracer_provider=tracer_provider)
    _TRACING_INITIALIZED = True


async def human_approval_gate_node(state: OpsAgentState) -> dict:
    """Pass-through HITL gate; execution pauses before this node via interrupt_before."""
    return {"approved_by": state.get("approved_by") or "SUPERVISOR_APPROVED"}


def route_after_evaluation(state: OpsAgentState) -> str:
    decision = state.get("decision", "NEEDS_INFO")
    if decision == "AUTO_APPROVE":
        return "action_executor"
    if decision == "REQUIRE_HITL":
        return "human_approval_gate"
    return "responder"


def build_ops_graph() -> StateGraph:
    builder = StateGraph(OpsAgentState)

    builder.add_node("triage", triage_node)
    builder.add_node("context_gatherer", context_gatherer_node)
    builder.add_node("policy_evaluator", policy_evaluator_node)
    builder.add_node("human_approval_gate", human_approval_gate_node)
    builder.add_node("action_executor", action_executor_node)
    builder.add_node("responder", responder_node)

    builder.add_edge(START, "triage")
    builder.add_edge("triage", "context_gatherer")
    builder.add_edge("context_gatherer", "policy_evaluator")
    builder.add_conditional_edges(
        "policy_evaluator",
        route_after_evaluation,
        {
            "action_executor": "action_executor",
            "human_approval_gate": "human_approval_gate",
            "responder": "responder",
        },
    )
    builder.add_edge("human_approval_gate", "action_executor")
    builder.add_edge("action_executor", "responder")
    builder.add_edge("responder", END)

    return builder


def _get_psycopg_conninfo() -> str:
    return settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://", 1)


@asynccontextmanager
async def get_compiled_graph() -> AsyncGenerator:
    """Compile the Ops LangGraph with AsyncPostgresSaver and HITL interrupt_before."""
    init_phoenix_tracing()
    builder = build_ops_graph()
    async with AsyncPostgresSaver.from_conn_string(_get_psycopg_conninfo()) as checkpointer:
        await checkpointer.setup()
        yield builder.compile(
            checkpointer=checkpointer,
            interrupt_before=["human_approval_gate"],
        )
