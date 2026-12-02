from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, or_, select

from app.db.models import AuditLog, Ticket, TicketStatus, Transaction, TxnStatus, User
from app.db.session import AsyncSessionLocal


async def get_user_by_id_or_phone(identifier: str) -> dict[str, Any] | None:
    """Fetch user profile, kyc_tier, and account_status by user ID, phone, or email."""
    if not identifier:
        return None

    async with AsyncSessionLocal() as session:
        stmt = select(User).where(
            or_(
                User.id == identifier,
                User.phone_number == identifier,
                User.email == identifier,
            )
        )
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()

    if not user:
        return None

    return {
        "id": user.id,
        "full_name": user.full_name,
        "phone_number": user.phone_number,
        "email": user.email,
        "kyc_tier": user.kyc_tier.value,
        "account_status": user.account_status.value,
    }


async def get_transaction_details(transaction_id: str) -> dict[str, Any] | None:
    """Fetch transaction amount, currency, status, merchant, and age in days."""
    if not transaction_id:
        return None

    async with AsyncSessionLocal() as session:
        stmt = select(Transaction).where(Transaction.id == transaction_id)
        result = await session.execute(stmt)
        txn = result.scalar_one_or_none()

    if not txn:
        return None

    now = datetime.now(timezone.utc)
    created = txn.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    age_days = max(0, (now - created).days)

    return {
        "id": txn.id,
        "user_id": txn.user_id,
        "amount": float(txn.amount),
        "currency": txn.currency,
        "txn_type": txn.txn_type.value,
        "merchant_name": txn.merchant_name,
        "status": txn.status.value,
        "created_at": created.isoformat(),
        "age_days": age_days,
    }


async def get_user_recent_transactions(user_id: str, limit: int = 5) -> list[dict[str, Any]]:
    """Return recent transactions for a given user."""
    if not user_id:
        return []

    async with AsyncSessionLocal() as session:
        stmt = (
            select(Transaction)
            .where(Transaction.user_id == user_id)
            .order_by(desc(Transaction.created_at))
            .limit(limit)
        )
        result = await session.execute(stmt)
        txns = result.scalars().all()

    return [
        {
            "id": t.id,
            "amount": float(t.amount),
            "currency": t.currency,
            "txn_type": t.txn_type.value,
            "merchant_name": t.merchant_name,
            "status": t.status.value,
            "created_at": t.created_at.isoformat(),
        }
        for t in txns
    ]


async def execute_refund_mutation(
    transaction_id: str,
    thread_id: str,
    approved_by: str,
) -> dict[str, Any]:
    """Update transaction to REFUNDED, resolve linked ticket if present, and log to audit_logs."""
    async with AsyncSessionLocal() as session:
        txn_result = await session.execute(
            select(Transaction).where(Transaction.id == transaction_id)
        )
        txn = txn_result.scalar_one_or_none()
        if not txn:
            raise ValueError(f"Transaction {transaction_id} not found")

        previous_status = txn.status.value
        txn.status = TxnStatus.REFUNDED

        ticket_result = await session.execute(
            select(Ticket).where(Ticket.thread_id == thread_id)
        )
        ticket = ticket_result.scalar_one_or_none()
        if ticket:
            ticket.status = TicketStatus.RESOLVED

        audit = AuditLog(
            thread_id=thread_id,
            agent_node="action_executor",
            action_taken="REFUND_EXECUTED",
            payload={
                "transaction_id": txn.id,
                "amount": float(txn.amount),
                "currency": txn.currency,
                "previous_status": previous_status,
                "new_status": TxnStatus.REFUNDED.value,
            },
            approved_by=approved_by,
        )
        session.add(audit)
        await session.commit()

    return {
        "transaction_id": transaction_id,
        "previous_status": previous_status,
        "new_status": TxnStatus.REFUNDED.value,
        "approved_by": approved_by,
    }


async def log_audit_event(
    thread_id: str,
    agent_node: str,
    action_taken: str,
    payload: dict[str, Any],
    approved_by: str | None = None,
) -> None:
    """Write a typed audit log entry for any state or decision event."""
    async with AsyncSessionLocal() as session:
        session.add(
            AuditLog(
                thread_id=thread_id,
                agent_node=agent_node,
                action_taken=action_taken,
                payload=payload,
                approved_by=approved_by,
            )
        )
        await session.commit()
