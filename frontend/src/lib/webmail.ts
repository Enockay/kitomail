/** Roundcube webmail, served by the mail stack. Set VITE_WEBMAIL_URL at build time to change it. */
export const WEBMAIL_URL: string = import.meta.env.VITE_WEBMAIL_URL || "https://mail.kitomailer.com";
export const WEBMAIL_HOST = WEBMAIL_URL.replace(/^https?:\/\//, "").replace(/\/.*$/, "");
