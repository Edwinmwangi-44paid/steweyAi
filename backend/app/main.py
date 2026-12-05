import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from sqlalchemy import desc, select

from app.agents.db_tools import log_audit_event
from app.agents.graph import get_compiled_graph
from app.db.models import AuditLog, Ticket, TicketStatus, Transaction, User
from app.db.session import AsyncSessionLocal
from app.db.vector_store import ingest_policies
from app.guardrails.validators import detect_prompt_injection, redact_pii
from app.schemas import (
    ApprovalDecisionRequest,
    ApprovalItem,
    AuditLogItem,
    ChatStreamRequest,
    DemoScenarioItem,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize LangGraph checkpointer and ingest SOP policies on startup."""
    async with get_compiled_graph() as graph:
        app.state.graph = graph
        try:
            await ingest_policies()
        except Exception as exc:
            print(f"Warning: policy ingestion skipped/failed on startup: {exc}")
        yield


app = FastAPI(
    title="SteweyAI Autonomous Customer Operations API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _sse_event(event_type: str, data: dict) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data)}\n\n"


async def _upsert_hitl_ticket(thread_id: str, state_values: dict) -> None:
    """Ensure a Ticket row exists in AWAITING_APPROVAL when HITL is triggered."""
    user_profile = state_values.get("user_profile") or {}
    txn_data = state_values.get("transaction_data") or {}
    user_id = user_profile.get("id") or txn_data.get("user_id")
    if not user_id:
        return

    async with AsyncSessionLocal() as session:
        existing = await session.execute(select(Ticket).where(Ticket.thread_id == thread_id))
        ticket = existing.scalar_one_or_none()
        summary = state_values.get("decision_reason") or "Awaiting supervisor approval."
        if ticket:
            ticket.status = TicketStatus.AWAITING_APPROVAL
            ticket.summary = summary
        else:
            session.add(
                Ticket(
                    thread_id=thread_id,
                    user_id=user_id,
                    transaction_id=txn_data.get("id"),
                    category=state_values.get("intent", "REFUND"),
                    status=TicketStatus.AWAITING_APPROVAL,
                    summary=summary,
                )
            )
        await session.commit()


@app.get("/api/health")
async def health_check() -> dict:
    """Return API health status."""
    return {"status": "ok", "service": "stewey-ops-backend"}


@app.post("/api/chat/stream")
async def chat_stream(req: ChatStreamRequest) -> StreamingResponse:
    """Stream real-time LangGraph node updates, HITL pauses, and final responses via SSE."""
    graph = app.state.graph
    config = {"configurable": {"thread_id": req.thread_id}}

    async def event_generator() -> AsyncGenerator[str, None]:
        is_malicious, reason = await detect_prompt_injection(req.message)
        if is_malicious:
            await log_audit_event(
                thread_id=req.thread_id,
                agent_node="guardrails",
                action_taken="SECURITY_ALERT",
                payload={
                    "reason": reason,
                    "redacted_message": redact_pii(req.message),
                },
                approved_by="GUARDRAIL_BLOCK",
            )
            yield _sse_event(
                "final_message",
                {
                    "thread_id": req.thread_id,
                    "content": "Your request was blocked by our security guardrails. Please submit a standard customer support inquiry.",
                    "decision": "SECURITY_BLOCK",
                },
            )
            return

        input_payload = {
            "messages": [HumanMessage(content=req.message)],
            "thread_id": req.thread_id,
        }
        async for update in graph.astream(input_payload, config=config, stream_mode="updates"):
            for node_name, node_output in update.items():
                summary = {
                    "node": node_name,
                    "intent": node_output.get("intent") if isinstance(node_output, dict) else None,
                    "decision": node_output.get("decision") if isinstance(node_output, dict) else None,
                    "decision_reason": node_output.get("decision_reason") if isinstance(node_output, dict) else None,
                }
                yield _sse_event("node_update", summary)

        snapshot = await graph.aget_state(config)
        values = snapshot.values or {}

        if snapshot.next and "human_approval_gate" in snapshot.next:
            await _upsert_hitl_ticket(req.thread_id, values)
            yield _sse_event(
                "hitl_paused",
                {
                    "thread_id": req.thread_id,
                    "decision": values.get("decision"),
                    "decision_reason": values.get("decision_reason"),
                    "transaction_data": values.get("transaction_data"),
                    "user_profile": values.get("user_profile"),
                },
            )
        elif values.get("final_response"):
            yield _sse_event(
                "final_message",
                {
                    "thread_id": req.thread_id,
                    "content": values["final_response"],
                    "decision": values.get("decision"),
                },
            )

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/api/approvals", response_model=list[ApprovalItem])
async def get_approvals() -> list[ApprovalItem]:
    """Return all tickets in AWAITING_APPROVAL enriched with user, txn, and checkpoint state."""
    async with AsyncSessionLocal() as session:
        stmt = (
            select(Ticket, User, Transaction)
            .join(User, Ticket.user_id == User.id)
            .outerjoin(Transaction, Ticket.transaction_id == Transaction.id)
            .where(Ticket.status == TicketStatus.AWAITING_APPROVAL)
            .order_by(desc(Ticket.created_at))
        )
        rows = (await session.execute(stmt)).all()

    now = datetime.now(timezone.utc)
    items: list[ApprovalItem] = []
    for ticket, user, txn in rows:
        age_days = None
        if txn and txn.created_at:
            created = txn.created_at if txn.created_at.tzinfo else txn.created_at.replace(tzinfo=timezone.utc)
            age_days = max(0, (now - created).days)

        items.append(
            ApprovalItem(
                ticket_id=ticket.id,
                thread_id=ticket.thread_id,
                user_id=user.id,
                user_name=user.full_name,
                kyc_tier=user.kyc_tier.value,
                account_status=user.account_status.value,
                transaction_id=txn.id if txn else None,
                amount=float(txn.amount) if txn else None,
                currency=txn.currency if txn else "KES",
                txn_status=txn.status.value if txn else None,
                txn_age_days=age_days,
                ai_decision="REQUIRE_HITL",
                policy_reason=ticket.summary,
                created_at=ticket.created_at,
            )
        )
    return items


@app.post("/api/approvals/{thread_id}/decide")
async def decide_approval(thread_id: str, body: ApprovalDecisionRequest) -> dict:
    """Approve (resume LangGraph) or reject a paused HITL ticket."""
    graph = app.state.graph
    config = {"configurable": {"thread_id": thread_id}}

    if body.approved:
        await graph.aupdate_state(config, {"approved_by": body.supervisor_name})
        final_state = await graph.ainvoke(None, config=config)

        async with AsyncSessionLocal() as session:
            res = await session.execute(select(Ticket).where(Ticket.thread_id == thread_id))
            ticket = res.scalar_one_or_none()
            if ticket:
                ticket.status = TicketStatus.RESOLVED
                await session.commit()

        return {
            "status": "APPROVED",
            "thread_id": thread_id,
            "final_response": final_state.get("final_response"),
        }

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(Ticket).where(Ticket.thread_id == thread_id))
        ticket = res.scalar_one_or_none()
        if not ticket:
            raise HTTPException(status_code=404, detail=f"Ticket for thread {thread_id} not found")
        ticket.status = TicketStatus.REJECTED
        await session.commit()

    await log_audit_event(
        thread_id=thread_id,
        agent_node="supervisor_console",
        action_taken="SUPERVISOR_REJECTED",
        payload={"notes": body.notes},
        approved_by=body.supervisor_name,
    )
    return {"status": "REJECTED", "thread_id": thread_id}


@app.get("/api/audit-logs", response_model=list[AuditLogItem])
async def get_audit_logs() -> list[AuditLogItem]:
    """Return the latest 25 audit_logs entries ordered by created_at descending."""
    async with AsyncSessionLocal() as session:
        stmt = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(25)
        logs = (await session.execute(stmt)).scalars().all()

    return [
        AuditLogItem(
            id=log.id,
            thread_id=log.thread_id,
            agent_node=log.agent_node,
            action_taken=log.action_taken,
            payload=log.payload,
            approved_by=log.approved_by,
            created_at=log.created_at,
        )
        for log in logs
    ]


@app.get("/api/demo-scenarios", response_model=list[DemoScenarioItem])
async def get_demo_scenarios() -> list[DemoScenarioItem]:
    """Return pre-seeded user/transaction pairs for one-click frontend testing."""
    target_ids = ["TXN-8801", "TXN-8806", "TXN-8810", "TXN-8814", "TXN-8818"]
    async with AsyncSessionLocal() as session:
        stmt = select(Transaction).where(Transaction.id.in_(target_ids))
        txns = {t.id: t for t in (await session.execute(stmt)).scalars().all()}

    labels = {
        "TXN-8801": ("Auto-Refund (< KES 5k)", "Small FAILED_TIMEOUT within 7 days"),
        "TXN-8806": ("HITL Approval (>= KES 5k)", "High-value FAILED_TIMEOUT requiring supervisor"),
        "TXN-8810": ("Completed Dispute", "COMPLETED merchant payment dispute"),
        "TXN-8814": ("Expired Claim (> 14d)", "Ineligible per 7-day refund policy"),
        "TXN-8818": ("Tier-1 KYC Cap (> 1.5k)", "TIER_1 user exceeding automated refund cap"),
    }

    scenarios: list[DemoScenarioItem] = []
    for tid in target_ids:
        txn = txns.get(tid)
        if not txn:
            continue
        label, desc_text = labels[tid]
        scenarios.append(
            DemoScenarioItem(
                label=label,
                description=desc_text,
                transaction_id=txn.id,
                user_id=txn.user_id,
                amount=float(txn.amount),
                currency=txn.currency,
                status=txn.status.value,
                prompt=f"Please help me with a refund for transaction {txn.id} ({txn.currency} {float(txn.amount):,.2f} at {txn.merchant_name}).",
            )
        )
    return scenarios #return the expected output
