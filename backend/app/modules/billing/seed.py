"""Plans for a new database. Prices are per month in cents: USD is the list price, KES is what Paystack charges
(M-Pesa and Airtel Money only take shillings). Change them in the admin area. The seed never overwrites a plan."""

PLANS = [
    dict(code="trial", name="Trial", sort_order=0, price_usd_cents=0, price_kes_cents=0,
         max_domains=1, max_mailboxes=3, max_aliases=5, storage_mb_per_mailbox=1024,
         outbound_per_day_per_mailbox=20, relay_included=True, api_emails_per_month=1000),
    dict(code="starter", name="Starter", sort_order=1, price_usd_cents=300, price_kes_cents=39000,
         max_domains=5, max_mailboxes=5, max_aliases=20, storage_mb_per_mailbox=5120,
         outbound_per_day_per_mailbox=200, relay_included=True, api_emails_per_month=5000),
    dict(code="business", name="Business", sort_order=2, price_usd_cents=800, price_kes_cents=104000,
         max_domains=10, max_mailboxes=25, max_aliases=100, storage_mb_per_mailbox=10240,
         outbound_per_day_per_mailbox=500, relay_included=True, api_emails_per_month=20000),
    dict(code="reseller", name="Reseller", sort_order=3, price_usd_cents=1500, price_kes_cents=195000,
         max_domains=100, max_mailboxes=150, max_aliases=500, storage_mb_per_mailbox=10240,
         outbound_per_day_per_mailbox=500, relay_included=True, api_emails_per_month=50000),
]
