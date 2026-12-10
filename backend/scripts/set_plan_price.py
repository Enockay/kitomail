"""Set a plan's monthly price in KES. Run inside the api container:

    python -m scripts.set_plan_price starter 1500
"""

import sys

from sqlalchemy import select

from app.db.registry import import_all_models
from app.db.session import SyncSessionLocal
from app.modules.billing.models import Plan


def main(code: str, kes: str) -> None:
    import_all_models()
    cents = round(float(kes) * 100)
    with SyncSessionLocal.begin() as s:
        plan = s.scalar(select(Plan).where(Plan.code == code))
        if plan is None:
            sys.exit(f"No plan with code {code!r}.")
        old, plan.price_kes_cents = plan.price_kes_cents, cents
    print(f"{code}: KES {old / 100:,.2f} -> KES {cents / 100:,.2f} per month")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m scripts.set_plan_price <plan code> <KES per month>")
    main(sys.argv[1], sys.argv[2])
