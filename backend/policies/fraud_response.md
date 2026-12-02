# Fraud Response & Account Freeze Policy (SOP-004)

## 1. Purpose & Scope main goal for theapp
This policy establishes mandatory account freeze triggers and strict operational boundaries for AI agents handling suspected fraud.

## 2. Mandatory Account Freeze Triggers basically like bans
2.1. **Multiple Unauthorized Claims**: A user reports 2 or more unauthorized `COMPLETED` transactions within a 24-hour period.
2.2. **Account Takeover Indicators**: SIM-swap alerts, impossible travel/IP anomalies, or sudden `TIER_1` to `TIER_3` limit-testing patterns.
2.3. **Existing Fraud Flag**: Any account already marked `FROZEN` or `UNDER_REVIEW` in `users.account_status`.

## 3. Strict Agent Prohibitions
3.1. **No Override of Fraud Flags**: AI agents are **strictly prohibited** from overriding, lifting, or bypassing `FROZEN` or `UNDER_REVIEW` account statuses.
3.2. **No Refunds on Frozen Accounts**: Agents must never issue automated refunds to an account with `account_status` equal to `FROZEN` or `UNDER_REVIEW`.
3.3. **Mandatory Escalation**: Any ticket involving a `FROZEN` or `UNDER_REVIEW` account, or triggering Section 2.1/2.2, must be immediately escalated to a Human Supervisor (`AWAITING_APPROVAL`) and logged in `audit_logs`.
