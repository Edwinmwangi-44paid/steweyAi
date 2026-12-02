from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.agents.state import OpsAgentState
from app.config import settings


async def responder_node(state: OpsAgentState) -> dict:
    """Node 5: Generate an empathetic, policy-cited customer response."""
    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0.2,
    )

    system_prompt = (
        "You are a helpful, empathetic Kenyan fintech customer operations specialist. "
        "Write a clear response to the customer based on the evaluation decision and reason. "
        "Cite the exact policy rule/section, state the transaction ID and KES amount if available, "
        "and clearly explain next steps."
    )

    summary_prompt = (
        f"Decision: {state.get('decision')}\n"
        f"Reason: {state.get('decision_reason')}\n"
        f"Approved By: {state.get('approved_by')}\n"
        f"User Profile: {state.get('user_profile')}\n"
        f"Transaction Data: {state.get('transaction_data')}"
    )

    response = await llm.ainvoke(
        [SystemMessage(content=system_prompt), HumanMessage(content=summary_prompt)]
    )

    return {
        "final_response": response.content,
        "messages": [AIMessage(content=response.content)],
    }
