import pytest

from app.core.errors import AppError
from app.modules.mailboxes.rules import check_password, check_quota, generate_password, normalize_local_part


@pytest.mark.parametrize("raw,expected", [("Jane", "jane"), (" info ", "info"), ("j.doe+tag", "j.doe+tag"),
                                          ("a", "a"), ("sales-team_1", "sales-team_1")])
def test_local_part_ok(raw, expected):
    assert normalize_local_part(raw) == expected


@pytest.mark.parametrize("raw", [".jane", "jane.", "ja..ne", "jane doe", "jané", "x" * 65, "-a", "a@b"])
def test_local_part_rejected(raw):
    with pytest.raises(AppError):
        normalize_local_part(raw)


@pytest.mark.parametrize("pw", ["short1A", "alllowercaseletters", "jane-Secret-99", "Example2026x", "password123"])
def test_weak_passwords_rejected(pw):
    with pytest.raises(AppError):
        check_password(pw, "jane", "example.com")


def test_good_password_accepted():
    check_password("Tembo-Kubwa-42", "jane", "example.com")


def test_generated_passwords_pass_the_rules():
    for _ in range(200):
        pw = generate_password()
        assert len(pw) == 16 and not set(pw) & set("0O1lI")
        check_password(pw, "jane", "example.com")


def test_quota_limits():
    check_quota(1024, 5120)
    with pytest.raises(AppError):
        check_quota(6000, 5120)
    with pytest.raises(AppError):
        check_quota(50, 5120)
