from typing import Annotated, Any, Literal, TypedDict

from langgraph.graph.message import add_messages

IntentType = Literal["REFUND", "DISPUTE", "KYC_INQUIRY", "GENERAL"]
DecisionType = Literal["AUTO_APPROVE", "REQUIRE_HITL", "REJECT", "NEEDS_INFO"]


class OpsAgentState(TypedDict):
    """Shared state across the Customer Operations LangGraph workflow."""

    messages: Annotated[list[Any], add_messages]
    thread_id: str
    user_identifier: str | None
    transaction_id: str | None
    intent: IntentType
    user_profile: dict[str, Any] | None
    transaction_data: dict[str, Any] | None
    retrieved_policies: list[dict[str, str]]
    decision: DecisionType
    decision_reason: str
    approved_by: str | None
    final_response: str
