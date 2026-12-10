from app.modules.notifications import templates


def test_verify_email_has_button_link_text_copy_and_greeting():
    text, html = templates.render(templates.verify_email("Enock Mwema", "https://app.example/verify-email?token=abc&x=1"))
    assert "Hi Enock," in text and "Hi Enock," in html
    assert "https://app.example/verify-email?token=abc&x=1" in text
    assert 'href="https://app.example/verify-email?token=abc&amp;x=1"' in html
    assert "Confirm my email" in html and "48 hours" in text


def test_user_text_is_escaped():
    _, html = templates.render(templates.verify_email("<script>alert(1)</script>", "https://x"))
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_no_name_means_no_greeting():
    text, _ = templates.render(templates.reset_password(None, "https://x"))
    assert "Hi " not in text


def test_setup_link_lists_the_steps():
    text, html = templates.render(templates.setup_link("jane@shop.co.ke", "https://x/setup/t"))
    assert "1. Open the link on that device." in text
    assert "jane@shop.co.ke is ready" in html
