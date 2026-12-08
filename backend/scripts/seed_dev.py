"""Local development data: plans plus one fake mail server. Run: python -m scripts.seed_dev"""

from sqlalchemy import select

from app.config import settings
from app.db.registry import import_all_models
from app.db.session import SyncSessionLocal
from app.modules.engine.models import MailServer
from scripts.seed_plans import main as seed_plans


def main() -> None:
    import_all_models()
    seed_plans()
    with SyncSessionLocal.begin() as s:
        if s.scalar(select(MailServer.id).limit(1)) is None:
            s.add(MailServer(name="dev-fake", hostname=settings.mail_hostname, engine_kind="fake"))
            print("created mail server dev-fake")


if __name__ == "__main__":
    main()
