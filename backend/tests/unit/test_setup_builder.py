import plistlib
import uuid
import xml.etree.ElementTree as ET  # noqa: S405 - parsing our own output in tests

import pytest

from app.modules.setup.settings_builder import (
    build_settings,
    detect_platform,
    parse_autodiscover_request,
    render_autoconfig,
    render_autodiscover,
    render_mobileconfig,
)

HOST = "mail.kitomail.com"


def test_settings_match_section_13_1():
    s = build_settings("jane@example.com", "Jane", HOST).to_dict()
    assert s["username"] == "jane@example.com"
    assert (s["incoming"]["port"], s["incoming"]["security"]) == (993, "SSL/TLS")
    assert (s["outgoing"]["port"], s["outgoing"]["security"]) == (465, "SSL/TLS")
    assert (s["outgoing_alternative"]["port"], s["outgoing_alternative"]["security"]) == (587, "STARTTLS")


def test_autoconfig_is_valid_xml():
    root = ET.fromstring(render_autoconfig("example.com", HOST, "KitoMail").encode())  # noqa: S314
    assert root.find("emailProvider/incomingServer/hostname").text == HOST
    assert root.find("emailProvider/incomingServer/username").text == "%EMAILADDRESS%"


def test_mobileconfig_is_a_valid_plist_without_password():
    mid = uuid.uuid4()
    body = render_mobileconfig("jane@example.com", "Jane & Co <x>", mid, HOST, "KitoMail")
    plist = plistlib.loads(body.encode())
    account = plist["PayloadContent"][0]
    assert account["EmailAddress"] == "jane@example.com"
    assert account["EmailAccountName"] == "Jane & Co <x>"   # escaped in XML, intact after parsing
    assert account["IncomingMailServerPortNumber"] == 993
    assert not any("Password" in k and k != "OutgoingPasswordSameAsIncomingPassword" for k in account)


def test_mobileconfig_uuids_are_stable_per_mailbox():
    mid = uuid.uuid4()
    a = plistlib.loads(render_mobileconfig("a@x.com", None, mid, HOST, "K").encode())
    b = plistlib.loads(render_mobileconfig("a@x.com", None, mid, HOST, "K").encode())
    assert a["PayloadUUID"] == b["PayloadUUID"]


def test_autodiscover_response_is_valid_xml():
    ET.fromstring(render_autodiscover("jane@example.com", HOST).encode())  # noqa: S314


@pytest.mark.parametrize("body,expected", [
    (b"<Autodiscover><Request><EMailAddress>Jane@Example.com</EMailAddress></Request></Autodiscover>",
     "jane@example.com"),
    (b"<?xml version='1.0'?><!DOCTYPE x [<!ENTITY a 'b'>]><EMailAddress>&a;</EMailAddress>", None),
    (b"no address here", None),
    (b"x" * 20_000, None),
])
def test_parse_autodiscover_request(body, expected):
    assert parse_autodiscover_request(body) == expected


@pytest.mark.parametrize("ua,platform", [
    ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)", "ios"),
    ("Mozilla/5.0 (Linux; Android 14; Pixel 8)", "android"),
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "windows"),
    ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0)", "macos"),
    ("Mozilla/5.0 (X11; Linux x86_64)", "linux"),
    (None, "other"),
])
def test_detect_platform(ua, platform):
    assert detect_platform(ua) == platform
