from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.core.errors import AppError
from app.modules.transactional import service, templating
from app.modules.transactional.schemas import SendEmail, TemplateIn, TemplatePatch, TemplatePreviewIn


def test_fills_and_escapes_html_only():
    subject, html, text = templating.render(
        "Order #{{ order_id }} for {{name}}", "<p>Hi {{ name }}</p>", "Hi {{ name }}",
        {"order_id": 1042, "name": "<Jane & co>"})
    assert subject == "Order #1042 for <Jane & co>"
    assert html == "<p>Hi &lt;Jane &amp; co&gt;</p>"
    assert text == "Hi <Jane & co>"


def test_fallbacks_and_missing():
    assert templating.render("Hi {{ name | there }}", None, "x", {})[0] == "Hi there"
    assert templating.render("Hi {{ name | there }}", None, "x", {"name": ""})[0] == "Hi there"
    with pytest.raises(templating.MissingVariables) as e:
        templating.render("{{ a }} {{ b | x }}", "{{ c }}", "{{ a }}", {"c": 0})
    assert e.value.details == {"missing": ["a"]}
    assert e.value.status_code == 422


def test_values_of_each_type():
    assert templating.fill("{{a}} {{b}} {{c}} {{d|-}}", {"a": True, "b": 2.5, "c": 0, "d": None}, escape=False) \
        == "true 2.5 0 -"


def test_subject_cannot_gain_lines():
    assert templating.render("Hi {{ n }}", None, "x", {"n": "a\r\nBcc: x@evil.test"})[0] == "Hi a  Bcc: x@evil.test"


def test_lists_used_and_required():
    texts = ("{{ a }} {{ b | x }}", "{{ c }}{{ a }}", None)
    assert templating.used(*texts) == ["a", "b", "c"]
    assert templating.required(*texts) == ["a", "c"]


def test_not_placeholders_are_left_alone():
    assert templating.fill("{{ 1x }} {{ a b }} {a}", {"a": "y"}, escape=False) == "{{ 1x }} {{ a b }} {a}"


def test_preview_keeps_missing_visible():
    p = service.preview(TemplatePreviewIn(subject="Hi {{ name }}", html="<b>{{ v }}</b>", variables={"v": "<i>"}))
    assert p.subject == "Hi {{ name }}"
    assert p.html == "<b>&lt;i&gt;</b>"
    assert p.missing == ["name"]
    assert p.variables == ["name", "v"]


def test_template_names():
    assert TemplateIn(name=" Order-Confirmation ", subject="s", text="t").name == "order-confirmation"
    for bad in ("", "-x", "has space", "a" * 81, "ünï"):
        with pytest.raises(ValidationError):
            TemplateIn(name=bad, subject="s", text="t")
    assert TemplatePatch(name="New_Name").name == "new_name"
    assert TemplatePatch().name is None


def test_variable_names_checked():
    with pytest.raises(ValidationError):
        SendEmail.model_validate({"from": "a@b.co", "to": "c@d.co", "template": "t", "variables": {"bad name": 1}})
    with pytest.raises(ValidationError):
        SendEmail.model_validate({"from": "a@b.co", "to": "c@d.co", "template": "t",
                                  "variables": {f"v{i}": 1 for i in range(101)}})


def test_schedule_window():
    now = datetime.now(UTC)
    assert service._schedule(None) is None
    assert service._schedule(now - timedelta(hours=1)) is None           # past: send now
    assert service._schedule(now + timedelta(seconds=30)) is None        # under a minute: send now
    eat = timezone(timedelta(hours=3))
    at = (now + timedelta(hours=2)).astimezone(eat)
    got = service._schedule(at)
    assert got == at and got.tzinfo == UTC
    naive = (now + timedelta(hours=5)).replace(tzinfo=None)
    assert service._schedule(naive) == naive.replace(tzinfo=UTC)         # no zone: taken as UTC
    with pytest.raises(AppError):
        service._schedule(now + timedelta(hours=73))
