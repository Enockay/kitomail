MAILBOX_REQUESTED = "mailbox.requested"            # {"mailbox_id"}
MAILBOX_PROVISIONED = "mailbox.provisioned"        # {"mailbox_id"}
MAILBOX_FAILED = "mailbox.failed"                  # {"mailbox_id", "error"}
MAILBOX_PASSWORD_RESET = "mailbox.password_reset"  # noqa: S105  {"mailbox_id"}; password is in the secrets store
MAILBOX_CHANGED = "mailbox.changed"                # {"mailbox_id"}  quota, name or suspend state
MAILBOX_DELETED = "mailbox.deleted"                # {"mailbox_id"}  disable now, purge after retention
MAILBOX_RESTORED = "mailbox.restored"              # {"mailbox_id"}
