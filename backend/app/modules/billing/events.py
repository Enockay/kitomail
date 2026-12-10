PAYMENT_STARTED = "billing.payment_started"      # {"reference"}  verify with Paystack (webhook or return page)
PAYMENT_SUCCEEDED = "billing.payment_succeeded"  # {"reference"}  receipt email
RENEWAL_DUE = "billing.renewal_due"              # {"account_id", "period_end"}
SUBSCRIPTION_ENDED = "billing.subscription_ended"  # {"account_id"}
