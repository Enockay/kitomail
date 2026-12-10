"""Example plans from section 19.1. KES prices (in cents, per month) are placeholders: change them with
`python -m scripts.set_plan_price <code> <KES per month>`. The seed never overwrites an existing plan."""

PLANS = [
    dict(code="trial", name="Trial", sort_order=0, price_usd_cents=0, price_kes_cents=0,
         max_domains=1, max_mailboxes=3, max_aliases=5, storage_mb_per_mailbox=1024,
         outbound_per_day_per_mailbox=20, relay_included=True),
    dict(code="starter", name="Starter", sort_order=1, price_usd_cents=0, price_kes_cents=100000,
         max_domains=1, max_mailboxes=5, max_aliases=20, storage_mb_per_mailbox=5120,
         outbound_per_day_per_mailbox=200, relay_included=True),
    dict(code="business", name="Business", sort_order=2, price_usd_cents=0, price_kes_cents=300000,
         max_domains=5, max_mailboxes=25, max_aliases=100, storage_mb_per_mailbox=10240,
         outbound_per_day_per_mailbox=500, relay_included=True),
    dict(code="reseller", name="Reseller", sort_order=3, price_usd_cents=0, price_kes_cents=1000000,
         max_domains=25, max_mailboxes=150, max_aliases=500, storage_mb_per_mailbox=10240,
         outbound_per_day_per_mailbox=500, relay_included=True),
]
