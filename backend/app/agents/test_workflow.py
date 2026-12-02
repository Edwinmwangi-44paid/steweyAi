import asyncio
import uuid

from langchain_core.messages import HumanMessage

from app.agents.db_tools import get_transaction_details
from app.agents.graph import get_compiled_graph
from app.db.vector_store import ingest_policies


async def run_verification() -> None:
    print("1. Ingesting company SOP policies into pgvector...")
    chunk_count = await ingest_policies()
    print(f"   Ingested {chunk_count} policy chunks.\n")

    async with get_compiled_graph() as graph:
        # Scenario 1: Small FAILED_TIMEOUT (< KES 5,000) -> Auto-approves
        t1 = f"test-auto-{uuid.uuid4().hex[:8]}"
        print(f"--- Scenario 1: Auto-Approve (thread={t1}) ---")
        res1 = await graph.ainvoke(
            {
                "messages": [HumanMessage(content="Hi, my payment TXN-8801 for KES 1250 timed out. Please refund.")],
                "thread_id": t1,
            },
            config={"configurable": {"thread_id": t1}},
        )
        print(f"Decision: {res1.get('decision')} | Reason: {res1.get('decision_reason')}")
        txn1 = await get_transaction_details("TXN-8801")
        print(f"DB Status TXN-8801: {txn1['status'] if txn1 else 'N/A'}")
        print(f"Response: {res1.get('final_response')}\n")

        # Scenario 2: Large FAILED_TIMEOUT (>= KES 5,000) -> Pauses at HITL, then resumes
        t2 = f"test-hitl-{uuid.uuid4().hex[:8]}"
        cfg2 = {"configurable": {"thread_id": t2}}
        print(f"--- Scenario 2: HITL Pause & Resume (thread={t2}) ---")
        res2_paused = await graph.ainvoke(
            {
                "messages": [HumanMessage(content="Please refund TXN-8806 for KES 12500, it timed out at Carrefour.")],
                "thread_id": t2,
            },
            config=cfg2,
        )
        state2 = await graph.aget_state(cfg2)
        print(f"Paused Decision: {res2_paused.get('decision')} | Next nodes: {state2.next}")
        txn2_before = await get_transaction_details("TXN-8806")
        print(f"DB Status TXN-8806 before approval: {txn2_before['status'] if txn2_before else 'N/A'}")

        # Simulate supervisor approval and resume
        await graph.aupdate_state(cfg2, {"approved_by": "SUPERVISOR_001"})
        res2_final = await graph.ainvoke(None, config=cfg2)
        txn2_after = await get_transaction_details("TXN-8806")
        print(f"DB Status TXN-8806 after approval: {txn2_after['status'] if txn2_after else 'N/A'}")
        print(f"Response: {res2_final.get('final_response')}\n")

        # Scenario 3: Expired transaction (> 14 days old) -> Rejects with policy citation
        t3 = f"test-reject-{uuid.uuid4().hex[:8]}"
        print(f"--- Scenario 3: Expired Reject (thread={t3}) ---")
        res3 = await graph.ainvoke(
            {
                "messages": [HumanMessage(content="I want a refund for TXN-8814 at TotalEnergies.")],
                "thread_id": t3,
            },
            config={"configurable": {"thread_id": t3}},
        )
        print(f"Decision: {res3.get('decision')} | Reason: {res3.get('decision_reason')}")
        print(f"Response: {res3.get('final_response')}\n")


if __name__ == "__main__":
    asyncio.run(run_verification())
