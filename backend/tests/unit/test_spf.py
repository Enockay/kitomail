import pytest

from app.modules.dns.spf import count_lookups, extract_includes, merge_spf, merge_spf_records


def test_merge_into_nothing():
    assert merge_spf(None, ["_spf.kitomail.com"]) == "v=spf1 include:_spf.kitomail.com ~all"


def test_merge_keeps_existing_and_all_qualifier():
    out = merge_spf("v=spf1 include:_spf.google.com -all", ["_spf.kitomail.com"])
    assert out == "v=spf1 include:_spf.google.com include:_spf.kitomail.com -all"


def test_merge_is_idempotent():
    once = merge_spf("v=spf1 ip4:1.2.3.4 ~all", ["_spf.kitomail.com"])
    assert merge_spf(once, ["_spf.kitomail.com"]) == once


def test_merge_rejects_non_spf():
    with pytest.raises(ValueError):
        merge_spf("google-site-verification=abc", ["x"])


def test_count_lookups():
    assert count_lookups("v=spf1 ip4:1.2.3.4 include:a.com a mx:b.com -all") == 3


def test_extract_includes():
    assert extract_includes("v=spf1 include:a.com ip4:1.1.1.1 include:b.com ~all") == ["a.com", "b.com"]


def test_merge_several_records_keeps_first_policy_and_every_mechanism():
    merged = merge_spf_records(["v=spf1 include:a.com ~all", "v=spf1 ip4:1.2.3.4 include:a.com -all"], ["b.com"])
    assert merged == "v=spf1 include:a.com ip4:1.2.3.4 include:b.com ~all"
