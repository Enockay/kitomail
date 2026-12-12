from app.modules.mailboxes import inbox

RAW = (
    b"From: =?utf-8?q?Jane_W=C3=A1ngari?= <jane@example.com>\r\n"
    b"To: info@acme.co.ke\r\nSubject: Invoice 1044\r\nDate: Fri, 11 Dec 2026 09:00:00 +0300\r\n"
    b"MIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary=\"B1\"\r\n\r\n"
    b"--B1\r\nContent-Type: multipart/related; boundary=\"B2\"\r\n\r\n"
    b"--B2\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<p>Hello <img src=\"cid:logo@x\"></p>\r\n"
    b"--B2\r\nContent-Type: image/png\r\nContent-ID: <logo@x>\r\nContent-Transfer-Encoding: base64\r\n\r\niVBORw0K\r\n"
    b"--B2--\r\n"
    b"--B1\r\nContent-Type: application/pdf; name=\"invoice.pdf\"\r\n"
    b"Content-Disposition: attachment; filename=\"invoice.pdf\"\r\nContent-Transfer-Encoding: base64\r\n\r\n"
    b"JVBERi0xLjQK\r\n--B1--\r\n"
)
META = b'7 (UID 42 FLAGS (\\Seen) RFC822.SIZE 900 INTERNALDATE "11-Dec-2026 09:00:05 +0300" BODY[] {900}'


def test_folder_names():
    assert inbox.decode_folder("Entw&APw-rfe") == "Entwürfe"
    assert inbox.decode_folder("A&-B") == "A&B"
    assert inbox.parse_list_line(b'(\\HasNoChildren \\Sent) "." Sent') == (["\\hasnochildren", "\\sent"], "Sent")
    assert inbox.parse_list_line(b'(\\HasNoChildren) "." "My stuff"') == (["\\hasnochildren"], "My stuff")
    assert inbox.folder_label("INBOX", []) == "Inbox"
    assert inbox.folder_label("Junk Mail", ["\\junk"]) == "Junk"
    assert inbox.quote('a"b') == '"a\\"b"'


def test_split_fetch_groups_messages():
    data = [(b'1 (UID 5 FLAGS () RFC822.SIZE 10 BODY[HEADER.FIELDS (FROM)] {9}', b"From: a\r\n"), b")",
            (b'2 (UID 6 FLAGS (\\Seen) BODYSTRUCTURE ("application" "pdf" ("name" {5}', b"x.pdf"),
            (b') NIL NIL "base64" 3 NIL ("attachment" NIL) NIL) BODY[HEADER.FIELDS (FROM)] {9}', b"From: b\r\n"), b")"]
    out = inbox.split_fetch(data)
    assert [m["body"] for m in out] == [b"From: a\r\n", b"From: b\r\n"]
    first, second = (inbox.summary(m["meta"], m["body"]) for m in out)
    assert (first["uid"], first["seen"], first["has_attachments"]) == (5, False, False)
    assert (second["uid"], second["seen"], second["has_attachments"]) == (6, True, True)


def test_parse_message():
    m = inbox.parse_message(META, RAW)
    assert m["uid"] == 42 and m["seen"] is True
    assert m["sender"] == {"name": "Jane Wángari", "email": "jane@example.com"}
    assert m["subject"] == "Invoice 1044"
    assert m["date"].isoformat() == "2026-12-11T06:00:05+00:00"
    assert "data:image/png;base64," in m["html"] and "cid:" not in m["html"]
    assert [(a["filename"], a["content_type"]) for a in m["attachments"]] == [("invoice.pdf", "application/pdf")]
    assert m["has_attachments"] is True


def test_off_without_password(monkeypatch):
    import pytest

    monkeypatch.setattr(inbox.settings, "imap_master_password", "")
    with pytest.raises(inbox.InboxUnavailable):
        inbox.connect("info@acme.co.ke")


def test_pauses_after_failed_logins(monkeypatch):
    import imaplib

    import pytest

    tries = []

    class Fake:
        def __init__(self, *a, **k):
            tries.append(1)

        def login(self, *a):
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")

        def logout(self):
            pass

    monkeypatch.setattr(inbox.settings, "imap_master_password", "x")
    monkeypatch.setattr(inbox, "_IMAP", Fake)
    monkeypatch.setattr(inbox, "_failures", [])
    for _ in range(5):
        with pytest.raises(inbox.InboxUnavailable):
            inbox.connect("info@acme.co.ke")
    assert len(tries) == inbox.FAILURE_LIMIT
