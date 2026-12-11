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

// Session passwords are encrypted with des_key. The image writes a new random key into the container on every
// fresh start, while sessions live in the database volume and survive a redeploy, so each redeploy left everyone
// with "Empty password". Use WEBMAIL_DES_KEY if it is set, otherwise a key kept next to the database.
$des_key = getenv('ROUNDCUBEMAIL_DES_KEY') ?: '';
if (strlen($des_key) < 24) {
    $key_file = '/var/roundcube/db/des_key';
    $des_key = is_readable($key_file) ? trim((string) file_get_contents($key_file)) : '';
    if (strlen($des_key) < 24) {
        $fresh = substr(rtrim(strtr(base64_encode(random_bytes(24)), '+/', '-_'), '='), 0, 24);
        $fh = @fopen($key_file, 'x');   // only the first worker creates it; the others read that one back
        if ($fh !== false) {
            fwrite($fh, $fresh);
            fclose($fh);
            // The image's start-up script runs as root; Apache reads this as www-data.
            if (function_exists('posix_geteuid') && posix_geteuid() === 0) {
                @chown($key_file, 'www-data');
                @chgrp($key_file, 'www-data');
            }
            @chmod($key_file, 0600);
        }
        clearstatcache(true, $key_file);
        $des_key = is_readable($key_file) ? trim((string) file_get_contents($key_file)) : '';
        if (strlen($des_key) < 24) {
            $des_key = $fresh;   // volume not writable: still works until the next restart
        }
    }
}
$config['des_key'] = $des_key;

// People sign in with the full address; there is no default domain.
$config['username_domain'] = '';
$config['login_lc'] = 2;
$config['mail_domain'] = '%d';

$config['product_name'] = 'KitoMail';
// Let browsers and password managers fill in the address and password on the sign-in page.
$config['login_autocomplete'] = 2;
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

// New mail: the open inbox asks the server every 15 seconds (Roundcube's default is a minute, which feels
// broken next to phone apps that get mail instantly). Fixed for everyone so an old saved preference cannot
// slow it down again. Browsers still slow timers in background tabs to about once a minute.
// When something arrives, play a sound and show a pop-up (once the browser is allowed to); those two can be
// changed under Settings > Preferences > Mailbox View.
$config['refresh_interval'] = 15;
$config['min_refresh_interval'] = 15;
$config['dont_override'] = array_values(array_unique(array_merge($config['dont_override'] ?? [], ['refresh_interval'])));
$config['newmail_notifier_basic'] = true;
$config['newmail_notifier_sound'] = true;
$config['newmail_notifier_desktop'] = true;
$config['newmail_notifier_desktop_timeout'] = 15;
