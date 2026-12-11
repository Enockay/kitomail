EMAIL_QUEUED = "api_email.queued"   # {"message_id"}
KEY_ALERT = "api_key.alert"         # {"key_id", "action": "created" | "ips_changed", "by_user_id"}
WEBHOOK_EVENT = "api_email.webhook"   # {"account_id", "message_id", "type", "recipient", "event_id", "at"}
SENDING_PAUSED = "api_email.paused"   # {"account_id", "reason"}
