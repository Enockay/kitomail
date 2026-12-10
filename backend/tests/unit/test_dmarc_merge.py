from app.modules.dns.dmarc import merge_dmarc
from app.modules.dns.planner import plan_changes
from app.modules.dns.providers.base import DnsRecordData
from app.modules.dns.records import DesiredRecord

OURS = "v=DMARC1; p=none; rua=mailto:dmarc@kitomailer.com; fo=1"
BREVO = "v=DMARC1; p=none; rua=mailto:rua@dmarc.brevo.com"


def test_existing_policy_is_kept_and_our_address_added():
    merged = merge_dmarc(["v=DMARC1; p=quarantine; rua=mailto:a@x.com; pct=50"], OURS)
    assert merged == "v=DMARC1; p=quarantine; rua=mailto:a@x.com,mailto:dmarc@kitomailer.com; pct=50"


def test_two_records_become_one_with_both_addresses():
    merged = merge_dmarc([BREVO, OURS], OURS)
    assert merged == "v=DMARC1; p=none; rua=mailto:rua@dmarc.brevo.com,mailto:dmarc@kitomailer.com"


def test_record_without_rua_gets_ours_after_the_policy():
    assert merge_dmarc(["v=DMARC1; p=reject"], OURS) == "v=DMARC1; p=reject; rua=mailto:dmarc@kitomailer.com"


def _plan(current):
    desired = [DesiredRecord("dmarc", DnsRecordData("TXT", "_dmarc", OURS))]
    return plan_changes(desired, current)


def test_plan_merges_into_the_customers_record_and_replaces_it():
    old = DnsRecordData("TXT", "_dmarc", BREVO)
    [item] = _plan([old])
    assert item.action == "update" and "rua@dmarc.brevo.com" in item.after and "dmarc@kitomailer.com" in item.after
    assert item.replaces == [old]


def test_plan_fixes_two_dmarc_records():
    a, b = DnsRecordData("TXT", "_dmarc", BREVO), DnsRecordData("TXT", "_dmarc", OURS)
    [item] = _plan([a, b])
    assert item.action == "update" and item.replaces == [a, b]
    assert item.after == "v=DMARC1; p=none; rua=mailto:rua@dmarc.brevo.com,mailto:dmarc@kitomailer.com"


def test_plan_leaves_an_already_merged_record_alone():
    merged = "v=DMARC1; p=none; rua=mailto:rua@dmarc.brevo.com,mailto:dmarc@kitomailer.com"
    assert _plan([DnsRecordData("TXT", "_dmarc", merged)]) == []


def test_spf_update_replaces_the_old_spf():
    old = DnsRecordData("TXT", "@", "v=spf1 include:spf.brevo.com ~all")
    desired = [DesiredRecord("spf", DnsRecordData("TXT", "@", "v=spf1 include:_spf.kitomailer.com ~all"))]
    [item] = plan_changes(desired, [old])
    assert item.action == "update" and item.replaces == [old]


def test_auto_apply_rules():
    from app.modules.dns.planner import PlanItem, auto_apply
    create = PlanItem("create", "TXT", "_dmarc", None, "v", "Missing record.", purpose="dmarc")
    fix_dkim = PlanItem("update", "TXT", "kito1._domainkey", "old", "new", "Replace", purpose="dkim")
    fix_dmarc = PlanItem("update", "TXT", "_dmarc", "old", "new", "Merge", purpose="dmarc")
    drop_mx = PlanItem("delete", "MX", "@", "old", None, "Old MX", destructive=True, purpose="mx")
    assert auto_apply([create]) and auto_apply([create], repair=True)
    assert not auto_apply([fix_dkim]) and auto_apply([create, fix_dkim], repair=True)
    assert not auto_apply([fix_dmarc], repair=True)
    assert not auto_apply([drop_mx], repair=True)
    assert not auto_apply([])
