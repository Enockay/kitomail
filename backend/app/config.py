"""All environment variables in one place (section 9.1)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"
    database_url: str          # postgresql+asyncpg://kito_app:...@db:5432/kito
    database_url_sync: str     # postgresql+psycopg://kito_worker:...@db:5432/kito
    database_url_owner: str = ""  # migrations only
    redis_url: str = "redis://redis:6379/0"

    secret_key: str            # signs JWTs
    credentials_key: str       # base64 of 32 bytes, encrypts provider credentials

    platform_domain: str = "kitomail.com"
    mail_hostname: str = "mail.kitomail.com"
    app_origin: str = "http://localhost:5173"
    # Paystack (cards, M-Pesa, Airtel Money). The secret key also signs webhooks. Empty disables checkout.
    paystack_secret_key: str = ""
    paystack_base_url: str = "https://api.paystack.co"

    # Roundcube webmail. Empty means https://<mail_hostname>.
    webmail_url: str = ""

    # Inbox reader: the dashboard reads a mailbox over IMAP as "<address>*<imap_master_user>". The password must
    # match IMAP_MASTER_PASSWORD on the Dovecot service. Empty turns the reader off. Empty host means mail_hostname;
    # in production use kitomail-dovecot (the internal Docker name). The certificate is checked against mail_hostname.
    imap_host: str = ""
    imap_port: int = 993
    imap_master_user: str = "kitomail-api"
    imap_master_password: str = ""

    access_token_minutes: int = 15
    refresh_token_days: int = 30

    engine_kind: str = "fake"  # fake | postfix (stalwart and mailcow adapters are not written)
    # postfix: database URL of the role that writes the mail schema (Postfix and Dovecot read it).
    engine_admin_url: str = ""
    engine_admin_secret: str = ""
    mail_schema: str = "mail"
    # Folder shared with rspamd: DKIM private keys as <domain>/<selector>.private.
    dkim_keys_dir: str = "/dkim"

    # Platform email (welcome, verification, reset). Dev: Mailpit. Prod: the relay's SMTP.
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_tls: bool = False          # implicit TLS (465); STARTTLS is used when the server offers it
    mail_from: str = "KitoMail <no-reply@kitomail.com>"
    # Where the dashboard's Support button sends customers' messages. Replies go straight back to the customer.
    support_email: str = "support@kitomailer.com"

    # Email API delivery. Empty means the platform SMTP settings above. Point these at a separate Postfix
    # service (e.g. one bound to a second IP) to keep API mail apart from mailbox mail.
    api_smtp_host: str = ""
    api_smtp_port: int = 0
    api_smtp_user: str = ""
    api_smtp_pass: str = ""
    api_smtp_tls: bool | None = None
    # Envelope sender domain for API mail: delivery reports and bounces come back to b+<id>@ this domain,
    # which Postfix hands to the bounce receiver. Empty means bounces.<platform_domain>.
    api_bounce_domain: str = ""
    bounce_listen_port: int = 2525

    sentry_dsn: str | None = None

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    @property
    def bounce_domain(self) -> str:
        return (self.api_bounce_domain or f"bounces.{self.platform_domain}").lower()

    @property
    def webmail(self) -> str:
        return (self.webmail_url or f"https://{self.mail_hostname}").rstrip("/")


settings = Settings()  # type: ignore[call-arg]
