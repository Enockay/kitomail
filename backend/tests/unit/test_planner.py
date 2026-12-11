from app.modules.dns.planner import has_blocking_conflicts, plan_changes
from app.modules.dns.providers.base import DnsRecordData as R
from app.modules.dns.records import PlatformDns, build_desired

PLATFORM = PlatformDns("kitomail.com", "mail.kitomail.com")


def desired():
    return build_desired(verification_token="tok", dkim_selector="kito1",
                         dkim_public_txt="v=DKIM1; k=rsa; p=ABC", platform=PLATFORM)


def by_purpose(items):
    return {i.purpose: i for i in items}


def test_empty_zone_creates_everything():
    items = plan_changes(desired(), [])
    assert {i.action for i in items} == {"create"}
    assert len(items) == 9
    assert not any(i.destructive for i in items)


def test_already_correct_zone_is_a_noop():
    current = [d.record for d in desired()]
    assert plan_changes(desired(), current) == []


def test_old_mx_is_a_destructive_delete():
    items = [i for i in plan_changes(desired(), [R("MX", "@", "aspmx.l.google.com.", priority=1)])
             if i.type == "MX"]
    assert [i.action for i in items] == ["delete", "create"]
    assert items[0].destructive and not items[1].destructive


def test_existing_spf_is_merged_not_duplicated():
    items = plan_changes(desired(), [R("TXT", "@", "v=spf1 include:_spf.google.com ~all")])
    spf = [i for i in items if i.purpose == "spf"]
    assert len(spf) == 1 and spf[0].action == "update"
    assert spf[0].after == "v=spf1 include:_spf.google.com include:_spf.kitomail.com ~all"


def test_two_spf_records_are_merged_into_one():
    current = [R("TXT", "@", "v=spf1 a ~all"), R("TXT", "@", "v=spf1 mx -all")]
    items = plan_changes(desired(), current)
    assert not has_blocking_conflicts(items)
    spf = by_purpose(items)["spf"]
    assert spf.action == "update"
    assert spf.after == "v=spf1 a mx include:_spf.kitomail.com ~all"
    assert {r.value for r in spf.replaces} == {"v=spf1 a ~all", "v=spf1 mx -all"}


def test_stale_second_spf_already_merged_is_cleaned_up():
    # The zone still lists the old record next to the merged one written a moment earlier.
    current = [R("TXT", "@", "v=spf1 include:spf.spacemail.com ~all"),
               R("TXT", "@", "v=spf1 include:spf.spacemail.com include:_spf.kitomail.com ~all")]
    spf = by_purpose(plan_changes(desired(), current))["spf"]
    assert spf.action == "update"
    assert spf.after == "v=spf1 include:spf.spacemail.com include:_spf.kitomail.com ~all"


def test_other_mx_is_removed_even_when_ours_exists():
    current = [R("MX", "@", "mail.kitomail.com", priority=10), R("MX", "@", "mx.old.com", priority=0)]
    items = [i for i in plan_changes(desired(), current) if i.type == "MX"]
    assert [(i.action, i.before) for i in items] == [("delete", "mx.old.com")]


def test_mx_managed_by_the_provider_is_a_conflict_with_instructions():
    current = [R("MX", "@", "mail.kitomail.com", priority=10),
               R("MX", "@", "mx1.spacemail.com", priority=0, managed_by="Spacemail")]
    items = [i for i in plan_changes(desired(), current) if i.type == "MX"]
    assert [i.action for i in items] == ["conflict"]
    assert "Switch Spacemail off" in items[0].reason
    assert has_blocking_conflicts(items)


def test_unrelated_records_are_untouched():
    current = [R("A", "@", "1.2.3.4"), R("CNAME", "www", "example.com"),
               R("TXT", "@", "google-site-verification=xyz")]
    items = plan_changes(desired(), current)
    assert all(i.action == "create" for i in items)
    assert not any(i.host == "www" for i in items)


def test_a_record_at_autoconfig_is_a_conflict():
    items = by_purpose(plan_changes(desired(), [R("A", "autoconfig", "5.6.7.8")]))
    assert items["autoconfig"].action == "conflict"


def test_old_dmarc_is_updated():
    items = by_purpose(plan_changes(desired(), [R("TXT", "_dmarc", "v=DMARC1; p=reject")]))
    assert items["dmarc"].action == "update"
    assert items["dmarc"].before == "v=DMARC1; p=reject"


def test_trailing_dots_and_case_match():
    current = [d.record for d in desired()]
    current = [R(c.type, c.host.upper(), c.value + "." if c.type in ("MX", "CNAME", "SRV") else c.value,
                 c.ttl, c.priority, c.weight, c.port) for c in current]
    assert plan_changes(desired(), current) == []


def test_plan_items_roundtrip_through_json():
    import json

    items = plan_changes(desired(), [R("MX", "@", "old.example.net", priority=5)])
    stored = json.loads(json.dumps([i.to_json() for i in items]))
    rebuilt = [R(**i["record"]) for i in stored if i["record"]]
    assert len(rebuilt) == len(items)
    delete = next(i for i in stored if i["action"] == "delete")
    assert R(**delete["record"]) == R("MX", "@", "old.example.net", priority=5)
