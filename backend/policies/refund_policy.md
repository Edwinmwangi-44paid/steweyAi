# Refund Policy (SOP-001)

## 1. Purpose & Scope
This policy governs automated and supervisor-approved refunds for Kenyan Shilling (KES) transactions processed on the mobile payments platform.

## 2. Automated Refund Eligibility
2.1. **Eligible Status**: Only transactions with status `FAILED_TIMEOUT` are eligible for automated refund processing.
2.2. **Amount Threshold**: Automated refunds are permitted strictly for transactions **under KES 5,000.00** (i.e., `amount < 5000.00`).
2.3. **Time Window**: The claim must be submitted within **7 calendar days** of the original transaction `created_at` timestamp.
2.4. **Account Standing**: The user's `account_status` must be `ACTIVE`, and the refund amount must comply with the user's KYC tier limits (see `kyc_limits.md`).

## 3. Mandatory Human Supervisor Escalation (HITL)
3.1. **High-Value Transactions**: Any `FAILED_TIMEOUT` transaction with `amount >= KES 5,000.00` must be escalated to a Human Supervisor (`AWAITING_APPROVAL`).
3.2. **Completed Merchant Disputes**: Any dispute involving a `COMPLETED` transaction (`MERCHANT_PAY`, `BILL_PAY`, `P2P_TRANSFER`, or `WITHDRAWAL`) cannot be auto-refunded and requires Human Supervisor review.
3.3. **Expired Claims**: Any refund request for a transaction older than **7 calendar days** (including claims > 14 days old) is ineligible for auto-refund and must be escalated or rejected per supervisor review.

## 4. Audit & Settlement
4.1. Every refund decision (automated or supervisor-approved) must be recorded in `audit_logs` with `approved_by` set to `"AUTO_POLICY"` or the approving supervisor's ID.
4.2. Upon approval, the transaction status transitions to `REFUNDED` and the associated ticket transitions to `RESOLVED`.
