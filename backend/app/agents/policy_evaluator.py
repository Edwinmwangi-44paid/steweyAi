from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

from app.agents.state import DecisionType, OpsAgentState
from app.config import settings


class PolicyEvaluationOutput(BaseModel):
    decision: DecisionType = Field(
        description="One of: AUTO_APPROVE, REQUIRE_HITL, REJECT, NEEDS_INFO"
    )
    decision_reason: str = Field(
        description="Concise explanation citing exact SOP file and section numbers."
    )


async def policy_evaluator_node(state: OpsAgentState) -> dict:
    """Node 3: Evaluate transaction & user KYC strictly against retrieved SOPs using gemini-2.5-pro."""
    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-pro",
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0,
    ).with_structured_output(PolicyEvaluationOutput)

    policies_text = "\n\n".join(
        f"[{p['source_file']} - {p['section_title']}]\n{p['content']}"
        for p in state.get("retrieved_policies", [])
    )

    system_prompt = (
        "You are a senior fintech compliance & policy evaluator. "
        "Evaluate the request strictly against the retrieved company SOPs.\n"
        "Decision rules:\n"
        "- NEEDS_INFO: Missing transaction_id or user_profile when required.\n"
        "- REJECT: Account is FROZEN/UNDER_REVIEW, or transaction age_days > 7 for refund claims, "
        "or clear policy violation.\n"
        "- AUTO_APPROVE: FAILED_TIMEOUT, amount < 5000.00 KES, age_days <= 7, account ACTIVE, "
        "and if TIER_1 then amount <= 1500.00 KES.\n"
        "- REQUIRE_HITL: FAILED_TIMEOUT with amount >= 5000.00 KES, COMPLETED/DISPUTED merchant "
        "disputes, or TIER_1 with amount > 1500.00 KES.\n"
        "Always cite the exact SOP file and section in decision_reason."
    )

    context_prompt = (
        f"Intent: {state.get('intent')}\n"
        f"User Profile: {state.get('user_profile')}\n"
        f"Transaction Data: {state.get('transaction_data')}\n\n"
        f"Retrieved Policies:\n{policies_text}"
    )

    result: PolicyEvaluationOutput = await llm.ainvoke(
        [SystemMessage(content=system_prompt), HumanMessage(content=context_prompt)]
    )

    return {
        "decision": result.decision,
        "decision_reason": result.decision_reason,
    }
