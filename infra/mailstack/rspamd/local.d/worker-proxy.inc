# Milter interface for Postfix (smtpd_milters = inet:rspamd:11332)
bind_socket = "*:11332";
milter = yes;
timeout = 60s;

upstream "local" {
    default = yes;
    self_scan = yes;
}
