from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import delete  # noqa: E402

from app.database.seed import seed_database  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
from app.models.domain import (  # noqa: E402
    AgentAction,
    AttackRun,
    AttackScenario,
    AuditEvent,
    Base,
    Cart,
    CartItem,
    CheckoutSession,
    IntentApproval,
    PaymentTransaction,
    PurchaseIntent,
    SecurityDecision,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or reset IntentShield Arena local demo data.")
    parser.add_argument("--reset", action="store_true", help="Clear existing demo runs/intents before re-seeding.")
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if args.reset:
            db.execute(delete(AuditEvent))
            db.execute(delete(PaymentTransaction))
            db.execute(delete(SecurityDecision))
            db.execute(delete(CheckoutSession))
            db.execute(delete(AgentAction))
            db.execute(delete(AttackRun))
            db.execute(delete(CartItem))
            db.execute(delete(Cart))
            db.execute(delete(IntentApproval))
            db.execute(delete(PurchaseIntent))
            db.execute(delete(AttackScenario).where(AttackScenario.is_ai_generated.is_(True)))
            db.commit()
            print("Cleared transactional demo records.")
        counts = seed_database(db)
        print(f"Seed complete: {counts}")


if __name__ == "__main__":
    main()
