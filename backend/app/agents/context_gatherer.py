from app.agents.db_tools import get_transaction_details, get_user_by_id_or_phone
from app.agents.state import OpsAgentState
from app.db.vector_store import search_policies


async def context_gatherer_node(state: OpsAgentState) -> dict:
    """Node 2: Fetch user/transaction records via typed DB tools and retrieve SOPs."""
    txn_data = None
    if state.get("transaction_id"):
        txn_data = await get_transaction_details(state["transaction_id"])

    user_profile = None
    identifier = state.get("user_identifier") or (txn_data["user_id"] if txn_data else None)
    if identifier:
        user_profile = await get_user_by_id_or_phone(identifier)

    last_msg = state["messages"][-1].content if state.get("messages") else ""
    query = (
        f"Intent: {state.get('intent', 'GENERAL')}. "
        f"Status: {txn_data['status'] if txn_data else 'UNKNOWN'}. "
        f"KYC: {user_profile['kyc_tier'] if user_profile else 'UNKNOWN'}. "
        f"Account: {user_profile['account_status'] if user_profile else 'UNKNOWN'}. "
        f"Query: {last_msg}"
    )
    policies = await search_policies(query, top_k=4)

    return {
        "user_profile": user_profile,
        "transaction_data": txn_data,
        "retrieved_policies": policies,
    }
