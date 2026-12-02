from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ChatStreamRequest(BaseModel):
    thread_id: str = Field(..., min_length=1, max_length=64)
    message: str = Field(..., min_length=1)


class ApprovalDecisionRequest(BaseModel):
    approved: bool
    supervisor_name: str = Field(..., min_length=1, max_length=64)
    notes: str = Field(default="")


class ApprovalItem(BaseModel):
    ticket_id: str
    thread_id: str
    user_id: str
    user_name: str
    kyc_tier: str
    account_status: str
    transaction_id: str | None
    amount: float | None
    currency: str
    txn_status: str | None
    txn_age_days: int | None
    ai_decision: str | None
    policy_reason: str | None
    created_at: datetime


class AuditLogItem(BaseModel):
    id: str
    thread_id: str
    agent_node: str
    action_taken: str
    payload: dict[str, Any]
    approved_by: str | None
    created_at: datetime


class DemoScenarioItem(BaseModel):
    label: str
    description: str
    transaction_id: str
    user_id: str
    amount: float
    currency: str
    status: str
    prompt: str
