from app.agents.db_tools import execute_refund_mutation, log_audit_event
from app.agents.state import OpsAgentState


async def action_executor_node(state: OpsAgentState) -> dict:
    """Node 4: Execute approved refund mutation and record audit_logs."""
    txn = state.get("transaction_data")
    if not txn:
        raise ValueError("Cannot execute refund without transaction_data.")

    approved_by = state.get("approved_by") or (
        "AUTO_POLICY" if state.get("decision") == "AUTO_APPROVE" else "SUPERVISOR_APPROVED"
    )

    if approved_by == "AUTO_POLICY" and float(txn.get("amount", 0)) >= 5000.0:
        raise PermissionError(
            f"Hard financial cap violation: AUTO_POLICY cannot refund {txn['amount']} KES (>= 5,000 KES)."
        )

    mutation_result = await execute_refund_mutation(
        transaction_id=txn["id"],
        thread_id=state["thread_id"],
        approved_by=approved_by,
    )

    await log_audit_event(
        thread_id=state["thread_id"],
        agent_node="action_executor",
        action_taken="POLICY_DECISION_APPLIED",
        payload={
            "decision": state.get("decision"),
            "reason": state.get("decision_reason"),
            "mutation": mutation_result,
        },
        approved_by=approved_by,
    )

    updated_txn = {**txn, "status": "REFUNDED"}
    return {
        "transaction_data": updated_txn,
        "approved_by": approved_by,
    }
