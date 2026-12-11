"""Make a user a platform admin (or remove it). Run inside the api container:

    python -m scripts.make_admin you@example.com
    python -m scripts.make_admin you@example.com --remove
"""

import sys

from sqlalchemy import select

from app.db.registry import import_all_models
from app.db.session import SyncSessionLocal
from app.modules.auth.models import User


def main(email: str, admin: bool) -> None:
    import_all_models()
    with SyncSessionLocal.begin() as s:
        user = s.scalar(select(User).where(User.email == email))
        if user is None:
            sys.exit(f"No user with email {email!r}. Register first, then run this again.")
        user.is_platform_admin = admin
    print(f"{email}: platform admin {'on' if admin else 'off'}. Sign out and in again to see Admin.")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit("Usage: python -m scripts.make_admin <email> [--remove]")
    main(args[0], "--remove" not in sys.argv)
