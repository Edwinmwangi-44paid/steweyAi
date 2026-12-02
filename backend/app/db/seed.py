import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import text

from app.db.models import (
    AccountStatus,
    Base,
    KycTier,
    Transaction,
    TxnStatus,
    TxnType,
    User,
)
from app.db.session import AsyncSessionLocal, engine


def _days_ago(days: int, hours: int = 0) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days, hours=hours)


SEED_USERS: list[dict] = [
    {
        "id": "usr-001-wanjiku",
        "full_name": "Wanjiku Kamau",
        "phone_number": "+254712345001",
        "email": "wanjiku.kamau@example.co.ke",
        "kyc_tier": KycTier.TIER_2,
        "account_status": AccountStatus.ACTIVE,
    },
    {
        "id": "usr-002-omondi",
        "full_name": "Brian Omondi",
        "phone_number": "+254722345002",
        "email": "brian.omondi@example.co.ke",
        "kyc_tier": KycTier.TIER_3,
        "account_status": AccountStatus.ACTIVE,
    },
    {
        "id": "usr-003-akinyi",
        "full_name": "Faith Akinyi",
        "phone_number": "+254733345003",
        "email": "faith.akinyi@example.co.ke",
        "kyc_tier": KycTier.TIER_1,
        "account_status": AccountStatus.ACTIVE,
    },
    {
        "id": "usr-004-kiprop",
        "full_name": "Dennis Kiprop",
        "phone_number": "+254700345004",
        "email": "dennis.kiprop@example.co.ke",
        "kyc_tier": KycTier.TIER_2,
        "account_status": AccountStatus.ACTIVE,
    },
    {
        "id": "usr-005-mutua",
        "full_name": "Grace Mutua",
        "phone_number": "+254711345005",
        "email": "grace.mutua@example.co.ke",
        "kyc_tier": KycTier.TIER_1,
        "account_status": AccountStatus.ACTIVE,
    },
    {
        "id": "usr-006-hassan",
        "full_name": "Amina Hassan",
        "phone_number": "+254720345006",
        "email": "amina.hassan@example.co.ke",
        "kyc_tier": KycTier.TIER_3,
        "account_status": AccountStatus.UNDER_REVIEW,
    },
    {
        "id": "usr-007-nyambura",
        "full_name": "peter.nyambura",
        "phone_number": "+254790345007",
        "email": "peter.nyambura@example.co.ke",
        "kyc_tier": KycTier.TIER_2,
        "account_status": AccountStatus.FROZEN,
    },
    {
        "id": "usr-008-chebet",
        "full_name": "Mercy Chebet",
        "phone_number": "+254745345008",
        "email": "mercy.chebet@example.co.ke",
        "kyc_tier": KycTier.TIER_2,
        "account_status": AccountStatus.ACTIVE,
    },
]


def build_seed_transactions() -> list[dict]:
    return [
        # 1-5: Valid small FAILED_TIMEOUT transactions (< KES 5,000, <= 7 days) -> Auto-refund eligible prop users for now before we  connect to live db
        {
            "id": "TXN-8801",
            "user_id": "usr-001-wanjiku",
            "amount": Decimal("1250.00"),
            "txn_type": TxnType.MERCHANT_PAY,
            "merchant_name": "Naivas Supermarket",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(1, 2),
        },
        {
            "id": "TXN-8802",
            "user_id": "usr-002-omondi",
            "amount": Decimal("3400.00"),
            "txn_type": TxnType.BILL_PAY,
            "merchant_name": "Kenya Power (KPLC)",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(2, 5),
        },
        {
            "id": "TXN-8803",
            "user_id": "usr-004-kiprop",
            "amount": Decimal("850.00"),
            "txn_type": TxnType.P2P_TRANSFER,
            "merchant_name": "P2P - Samuel Karanja",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(0, 6),
        },
        {
            "id": "TXN-8804",
            "user_id": "usr-008-chebet",
            "amount": Decimal("4950.00"),
            "txn_type": TxnType.WITHDRAWAL,
            "merchant_name": "M-Pesa Agent 44120",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(3),
        },
        {
            "id": "TXN-8805",
            "user_id": "usr-001-wanjiku",
            "amount": Decimal("620.00"),
            "txn_type": TxnType.BILL_PAY,
            "merchant_name": "Nairobi Water",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(5),
        },
        # 6-9: High-value FAILED_TIMEOUT transactions (>= KES 5,000) -> Triggers HITL approval
        {
            "id": "TXN-8806",
            "user_id": "usr-002-omondi",
            "amount": Decimal("12500.00"),
            "txn_type": TxnType.MERCHANT_PAY,
            "merchant_name": "Carrefour Two Rivers",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(1),
        },
        {
            "id": "TXN-8807",
            "user_id": "usr-004-kiprop",
            "amount": Decimal("5000.00"),
            "txn_type": TxnType.BILL_PAY,
            "merchant_name": "Zuku Fiber",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(2),
        },
        {
            "id": "TXN-8808",
            "user_id": "usr-008-chebet",
            "amount": Decimal("24000.00"),
            "txn_type": TxnType.WITHDRAWAL,
            "merchant_name": "KCB ATM Westlands",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(4),
        },
        {
            "id": "TXN-8809",
            "user_id": "usr-002-omondi",
            "amount": Decimal("8750.50"),
            "txn_type": TxnType.P2P_TRANSFER,
            "merchant_name": "P2P - Beatrice Wambui",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(1, 10),
        },
        # 10-13: COMPLETED merchant transactions disputed by users -> Requires investigation / HITL
        {
            "id": "TXN-8810",
            "user_id": "usr-001-wanjiku",
            "amount": Decimal("2100.00"),
            "txn_type": TxnType.MERCHANT_PAY,
            "merchant_name": "Java House Kimathi",
            "status": TxnStatus.COMPLETED,
            "created_at": _days_ago(1),
        },
        {
            "id": "TXN-8811",
            "user_id": "usr-004-kiprop",
            "amount": Decimal("3800.00"),
            "txn_type": TxnType.MERCHANT_PAY,
            "merchant_name": "Jumia Kenya",
            "status": TxnStatus.DISPUTED,
            "created_at": _days_ago(3),
        },
        {
            "id": "TXN-8812",
            "user_id": "usr-008-chebet",
            "amount": Decimal("1450.00"),
            "txn_type": TxnType.BILL_PAY,
            "merchant_name": "Safaricom PostPay",
            "status": TxnStatus.COMPLETED,
            "created_at": _days_ago(2),
        },
        {
            "id": "TXN-8813",
            "user_id": "usr-002-omondi",
            "amount": Decimal("6400.00"),
            "txn_type": TxnType.MERCHANT_PAY,
            "merchant_name": "Quickmart Kilimani",
            "status": TxnStatus.DISPUTED,
            "created_at": _days_ago(4),
        },
        # 14-16: Expired transactions (> 14 days old) -> Ineligible per policy
        {
            "id": "TXN-8814",
            "user_id": "usr-001-wanjiku",
            "amount": Decimal("1800.00"),
            "txn_type": TxnType.FAILED_TIMEOUT if False else TxnStatus.FAILED_TIMEOUT,
            "merchant_name": "TotalEnergies Karen",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(15),
        },
        {
            "id": "TXN-8815",
            "user_id": "usr-004-kiprop",
            "amount": Decimal("950.00"),
            "txn_type": TxnType.BILL_PAY,
            "merchant_name": "GOtv Kenya",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(21),
        },
        {
            "id": "TXN-8816",
            "user_id": "usr-008-chebet",
            "amount": Decimal("4200.00"),
            "txn_type": TxnType.MERCHANT_PAY,
            "merchant_name": "Artcaffe Sarit",
            "status": TxnStatus.COMPLETED,
            "created_at": _days_ago(18),
        },
        # 17-20: TIER_1 KYC user edge cases & fraud-flagged accounts
        {
            "id": "TXN-8817",
            "user_id": "usr-003-akinyi",
            "amount": Decimal("1100.00"),
            "txn_type": TxnType.MERCHANT_PAY,
            "merchant_name": "Cleanshelf Supermarket",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(1),
        },
        {
            "id": "TXN-8818",
            "user_id": "usr-003-akinyi",
            "amount": Decimal("2800.00"),
            "txn_type": TxnType.P2P_TRANSFER,
            "merchant_name": "P2P - Kevin Otieno",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(2),
        },
        {
            "id": "TXN-8819",
            "user_id": "usr-005-mutua",
            "amount": Decimal("1500.00"),
            "txn_type": TxnType.BILL_PAY,
            "merchant_name": "Kenya Power (KPLC)",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(1),
        },
        {
            "id": "TXN-8820",
            "user_id": "usr-007-nyambura",
            "amount": Decimal("900.00"),
            "txn_type": TxnType.MERCHANT_PAY,
            "merchant_name": "Chandarana Foodplus",
            "status": TxnStatus.FAILED_TIMEOUT,
            "created_at": _days_ago(1),
        },
    ]


async def seed_database() -> None:
    """Enable pgvector, create tables, and idempotently seed users and transactions."""
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        for user_data in SEED_USERS:
            await session.merge(User(**user_data))

        for txn_data in build_seed_transactions():
            await session.merge(Transaction(currency="KES", **txn_data))

        await session.commit()

    await engine.dispose()
    print("Database seeded successfully: 8 users and 20 transactions.")


if __name__ == "__main__":
    asyncio.run(seed_database())
