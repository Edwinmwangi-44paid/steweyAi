# Dispute Escalation Policy (SOP-002)

## 1. Purpose & Scope
This policy defines triage, investigation, and SLA timelines for customer transaction disputes, including duplicate charges and unauthorized transactions.

## 2. Dispute Categories
2.1. **Duplicate Charges**: Occur when a user is debited twice for the same `MERCHANT_PAY` or `BILL_PAY` reference within 15 minutes.
2.2. **Unauthorized Transactions**: Occur when a user reports a `COMPLETED` transaction they did not initiate or authorize.
2.3. **Service Non-Delivery**: Occur when a `COMPLETED` merchant payment was settled, but the merchant failed to deliver goods or services.

## 3. SLA Timelines
3.1. **24-Hour Auto-Triage**: All incoming dispute tickets must be triaged, categorized, and linked to a `transaction_id` within **24 hours** of submission.
3.2. **72-Hour Manual Review**: Escalated disputes (`AWAITING_APPROVAL`) must be reviewed and actioned by a Human Supervisor within **72 hours**.

## 4. Escalation & Evidence Rules
4.1. Agents must never auto-refund `COMPLETED` transactions. They must gather transaction metadata, merchant name, and user statement, then pause for Human Supervisor approval.
4.2. Duplicate charge claims require verifying whether two `COMPLETED` transactions exist for the same merchant and amount within a 15-minute window.
4.3. Unauthorized transaction claims must immediately trigger a check against `fraud_response.md` before any refund is considered.
