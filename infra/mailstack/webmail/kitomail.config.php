<?php
// KitoMail settings, loaded after the image's generated config, so these win.
$mail_host = getenv('MAIL_HOSTNAME') ?: 'mail.kitomailer.com';

// Straight to our own containers over TLS. The certificate is for the mail host name, so check it against that name.
$tls = ['ssl' => ['verify_peer' => true, 'verify_peer_name' => true, 'peer_name' => $mail_host]];
$config['imap_host'] = 'ssl://kitomail-dovecot:993';
$config['imap_conn_options'] = $tls;
$config['smtp_host'] = 'ssl://kitomail-postfix:465';
$config['smtp_conn_options'] = $tls;
$config['smtp_user'] = '%u';
$config['smtp_pass'] = '%p';

// People sign in with the full address; there is no default domain.
$config['username_domain'] = '';
$config['login_lc'] = 2;
$config['mail_domain'] = '%d';

$config['product_name'] = 'KitoMail';
$config['display_product_info'] = 0;
$config['support_url'] = getenv('KITOMAIL_SUPPORT_URL') ?: 'https://kitomailer.com';
$config['skin_logo'] = [
    'elastic:login' => 'plugins/kitomail/logo.svg',
    'elastic:*' => 'plugins/kitomail/icon.svg',
];

// Behind Coolify's Traefik: trust its X-Forwarded-* headers so cookies are marked secure.
$config['proxy_whitelist'] = ['10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'];
$config['session_lifetime'] = 60 * 24 * 7;
$config['login_rate_limit'] = 5;

$config['create_default_folders'] = true;
$config['drafts_mbox'] = 'Drafts';
$config['sent_mbox'] = 'Sent';
$config['junk_mbox'] = 'Junk';
$config['trash_mbox'] = 'Trash';
$config['max_message_size'] = '25M';
$config['enable_installer'] = false;
$config['identities_level'] = 3; // the sender is always the mailbox's own address
$config['plugins'] = array_values(array_unique(array_merge($config['plugins'] ?? [],
    ['kitomail', 'archive', 'zipdownload', 'markasjunk', 'newmail_notifier', 'emoticons', 'attachment_reminder'])));
