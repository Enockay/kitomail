from app.modules.notifications.templates import render, support_inbox, support_received


def test_customer_copy_has_reference_and_quote():
    text, html = render(support_received("Jane Doe", "KM-1A2B3C", "question", "DNS not verifying",
                                         "My domain stays pending.", "https://app.kitomailer.com"))
    assert "KM-1A2B3C" in text and "My domain stays pending." in text and "Jane" in text


def test_idea_wording():
    e = support_received(None, "KM-000001", "idea", "Dark mode", "Please add dark mode to webmail.", "https://x")
    assert e.subject.startswith("[KM-000001] We got your idea") and e.heading == "Thank you for your idea"


def test_inbox_lists_details_and_escapes():
    e = support_inbox("KM-ABCDEF", "question", "Billing and payments", "Charged twice", "<b>hi</b>\n\nThanks",
                      "Jane <jane@acme.co.ke>", "Acme", "Business", "/billing", "https://app/admin/support")
    text, html = render(e)
    assert "[KM-ABCDEF] Support - Billing and payments: Charged twice" == e.subject
    assert "&lt;b&gt;hi&lt;/b&gt;" in html and "Acme" in text and "/billing" in text
