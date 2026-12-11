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


def test_mailbox_welcome_has_webmail_phone_link_and_settings():
    e = templates.mailbox_welcome("jane@acme.co.ke", "Jane Wanjiku", "Acme <Ltd>", "https://mail.kitomailer.com",
                                  "https://app.kitomailer.com/setup/tok", "mail.kitomailer.com")
    text, html = templates.render(e)
    assert e.subject == "Welcome to your new email address, jane@acme.co.ke"
    assert "Hi Jane," in text and "Hi Jane," in html
    assert 'href="https://mail.kitomailer.com"' in html
    assert 'href="https://app.kitomailer.com/setup/tok"' in html
    assert "mail.kitomailer.com, port 993, SSL/TLS" in html and "port 465" in text
    assert "Acme &lt;Ltd&gt;" in html and "<Ltd>" not in html
    assert "SET UP" not in text and "PUT IT ON YOUR PHONE" in text
    assert "Set up my phone: https://app.kitomailer.com/setup/tok" in text
