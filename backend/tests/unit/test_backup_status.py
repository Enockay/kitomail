from datetime import timedelta

from app.core.time import utcnow
from app.modules.admin.service import backup_part


def test_backup_states():
    now = utcnow()
    iso = lambda d: (now - d).isoformat()  # noqa: E731
    assert backup_part("local", None, now).state == "never_run"
    assert backup_part("offsite", None, now).state == "not_set_up"
    ok = {"state": "ok", "detail": "saved", "last_ok_at": iso(timedelta(hours=2)), "snapshot": "abc"}
    assert backup_part("offsite", ok, now).state == "ok"
    late = backup_part("offsite", {**ok, "last_ok_at": iso(timedelta(hours=31))}, now)
    assert late.state == "late" and "over a day" in late.detail
    running = {"state": "running", "detail": "Uploading changes", "started_at": iso(timedelta(minutes=5))}
    assert backup_part("offsite", running, now).state == "running"
    stuck = backup_part("offsite", {**running, "started_at": iso(timedelta(hours=5))}, now)
    assert stuck.state == "failed" and "Uploading changes" in stuck.detail
    assert backup_part("local", {"state": "failed", "detail": "x", "extra": 1}, now).state == "failed"
