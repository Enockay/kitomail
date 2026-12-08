"""Insert or update the plans from app/modules/billing/seed.py. Run: python -m scripts.seed_plans"""

from sqlalchemy import select

from app.db.registry import import_all_models
from app.db.session import SyncSessionLocal
from app.modules.billing.models import Plan
from app.modules.billing.seed import PLANS


def main() -> None:
    import_all_models()
    with SyncSessionLocal.begin() as s:
        for data in PLANS:
            plan = s.scalar(select(Plan).where(Plan.code == data["code"]))
            if plan is None:
                s.add(Plan(**data))
                print(f"created {data['code']}")
            else:
                print(f"exists  {data['code']} (prices and limits left unchanged)")


if __name__ == "__main__":
    main()
