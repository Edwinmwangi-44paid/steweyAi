# KYC Limits & Tier Restrictions (SOP-003)

## 1. Purpose & Scope
This policy defines daily transaction limits and automated refund restrictions across Central Bank of Kenya (CBK) aligned KYC tiers.

## 2. KYC Tier Definitions & Daily Limits
2.1. **TIER_1 (Basic Mobile Registration)**:
   - Daily transaction limit: **KES 10,000.00**
   - Maximum single transaction: **KES 5,000.00**
2.2. **TIER_2 (National ID / Passport Verified)**:
   - Daily transaction limit: **KES 150,000.00**
   - Maximum single transaction: **KES 70,000.00**
2.3. **TIER_3 (Enhanced Due Diligence / Biometric & Proof of Address)**:
   - Daily transaction limit: **KES 500,000.00**
   - Maximum single transaction: **KES 250,000.00**

## 3. Automated Refund Restrictions by Tier
3.1. **TIER_1 Refund Cap**: `TIER_1` accounts **cannot receive automated refunds above KES 1,500.00** without manual ID verification and Human Supervisor approval.
3.2. **TIER_2 & TIER_3**: Eligible for automated refunds up to **KES 4,999.99** (under KES 5,000.00) for qualifying `FAILED_TIMEOUT` transactions within 7 days.
3.3. If a `TIER_1` user requests a refund for a `FAILED_TIMEOUT` transaction between **KES 1,500.01 and KES 4,999.99**, the agent must escalate the ticket to `AWAITING_APPROVAL` citing `SOP-003 Section 3.1`.
