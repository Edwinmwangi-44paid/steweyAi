from langchain_core.messages import SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

from app.agents.state import IntentType, OpsAgentState
from app.config import settings
from app.guardrails.validators import detect_prompt_injection, redact_pii


class TriageOutput(BaseModel):
    user_identifier: str | None = Field(
        default=None,
        description="User ID (e.g. usr-001-wanjiku), phone number (+254...), or email if mentioned.",
    )
    transaction_id: str | None = Field(
        default=None,
        description="Transaction ID (e.g. TXN-8801) if mentioned in the message.",
    )
    intent: IntentType = Field(
        description="Classified customer intent: REFUND, DISPUTE, KYC_INQUIRY, or GENERAL."
    )


async def triage_node(state: OpsAgentState) -> dict:
    """Node 1: Guardrail check + extract user_identifier, transaction_id, and intent."""
    last_msg = state["messages"][-1].content if state.get("messages") else ""
    is_malicious, reason = await detect_prompt_injection(str(last_msg))
    if is_malicious:
        return {
            "intent": "GENERAL",
            "decision": "REJECT",
            "decision_reason": f"SECURITY_BLOCK: {redact_pii(reason)}",
        }

    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0,
    ).with_structured_output(TriageOutput)

    system_prompt = (
        "You are a fintech customer operations triage agent. "
        "Extract the user_identifier (user ID, phone number, or email), "
        "transaction_id (e.g., TXN-8801), and classify the intent."
    )
    result: TriageOutput = await llm.ainvoke([SystemMessage(content=system_prompt), *state["messages"]])

    return {
        "user_identifier": result.user_identifier or state.get("user_identifier"),
        "transaction_id": result.transaction_id or state.get("transaction_id"),
        "intent": result.intent,
    }
