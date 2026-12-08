CONNECTION_TEST_REQUESTED = "dns.connection_test_requested"  # {"connection_id", "domain"}
PLAN_REQUESTED = "dns.plan_requested"      # {"domain_id"}  rebuild a plan (fix button, manual retry)
PLAN_READY = "dns.plan_ready"              # {"domain_id", "plan_id", "auto_approved"}
PLAN_APPROVED = "dns.plan_approved"        # {"plan_id"}
PLAN_APPLIED = "dns.plan_applied"          # {"domain_id", "plan_id"}
CHECK_REQUESTED = "dns.check_requested"    # {"domain_id", "attempt"}
VERIFIED = "dns.verified"                  # {"domain_id"}
DRIFT_DETECTED = "dns.drift_detected"      # {"domain_id", "health"}
