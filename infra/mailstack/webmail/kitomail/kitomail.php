<?php

/**
 * KitoMail look for Roundcube: tab icon, phone home-screen icon and a short line under the login form.
 * Colours are changed in the Dockerfile; logos are set with skin_logo in kitomail.php.
 */
class kitomail extends rcube_plugin
{
    public $task = '.*';

    public function init()
    {
        $this->add_hook('startup', [$this, 'check_session']);
        $this->add_hook('render_page', [$this, 'render_page']);
        $this->add_hook('template_object_loginform', [$this, 'login_form']);
        $this->add_hook('authenticate', [$this, 'authenticate']);
        $this->include_stylesheet('kitomail.css');
        $this->include_script('kitomail.js');
    }

    /**
     * A signed-in session whose stored password can no longer be decrypted (for example one made before the
     * encryption key changed) can never reach the mailbox: Roundcube would show an empty inbox and
     * "Empty password". End it and send the person to the login page instead.
     */
    public function check_session($args)
    {
        $rc = rcmail::get_instance();
        if (empty($_SESSION['user_id']) || $args['task'] === 'login' || $args['action'] === 'logout') {
            return $args;
        }
        if ((string) $rc->decrypt($_SESSION['password'] ?? '') !== '') {
            return $args;
        }
        $rc->kill_session();
        if ($rc->output->ajax_call || $rc->output->type === 'js') {
            $rc->output->redirect(['_task' => 'login'], 0);
        } else {
            header('Location: ./?_task=login&_err=session');
        }
        exit;
    }

    /** Webmail providers people often type here by mistake (phones auto-fill them). */
    private const PROVIDERS = [
        'gmail.com' => 'Gmail', 'googlemail.com' => 'Gmail', 'yahoo.com' => 'Yahoo', 'ymail.com' => 'Yahoo',
        'outlook.com' => 'Outlook', 'hotmail.com' => 'Outlook', 'live.com' => 'Outlook', 'msn.com' => 'Outlook',
        'icloud.com' => 'iCloud', 'me.com' => 'iCloud', 'aol.com' => 'AOL', 'proton.me' => 'Proton',
        'protonmail.com' => 'Proton',
    ];

    /** Explain the two common mistakes instead of a bare "Login failed". */
    public function authenticate($args)
    {
        $user = strtolower(trim($args['user']));
        if ($user === '') {
            return $args;
        }
        if (strpos($user, '@') === false) {
            $args['abort'] = true;
            $args['error'] = 'Type the full email address, like you@yourcompany.com.';
        } elseif (isset(self::PROVIDERS[substr(strrchr($user, '@'), 1)])) {
            $name = self::PROVIDERS[substr(strrchr($user, '@'), 1)];
            $args['abort'] = true;
            $args['error'] = "That is a $name address. Sign in here with your KitoMail address, like you@yourcompany.com, and its own password.";
        }

        return $args;
    }

    /** People sign in with their full address, so call the field that. The card's heading goes on top. */
    public function login_form($args)
    {
        $mark = '<svg viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="11" fill="#3556E8"/>'
            . '<g transform="translate(9 9)" fill="none" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"'
            . ' stroke-linecap="round"><path d="M0 2.75h22v16.5H0zM0 4.1l11 8.25 11-8.25"/></g></svg>';
        $head = '<div class="km-head"><div class="km-wordmark km-dark">' . $mark . '<span>KitoMail</span></div>'
            . '<h1>Sign in to your mailbox</h1>'
            . '<p>Use your full work email address, like you@yourcompany.co.ke.</p></div>';
        $args['content'] = $head . $args['content'];
        $args['content'] = preg_replace('#(<button[^>]*id="rcmloginsubmit"[^>]*>)[^<]*(</button>)#', '$1Sign in$2',
            $args['content']);
        $args['content'] = str_replace('>Username</label>', '>Email address</label>', $args['content']);
        $args['content'] = str_replace('name="_user"', 'name="_user" type="email" inputmode="email"', $args['content']);

        return $args;
    }

    /** The sign-in page: a brand panel beside a sign-in card (the card alone on phones). */
    private function login_page($html)
    {
        $mark = '<svg viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="11" fill="#3556E8"/>'
            . '<g transform="translate(9 9)" fill="none" stroke="#fff" stroke-width="1.8" stroke-linejoin="round"'
            . ' stroke-linecap="round"><path d="M0 2.75h22v16.5H0zM0 4.1l11 8.25 11-8.25"/></g></svg>';
        $tick = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 10.5l3 3 7-7" fill="none" stroke="currentColor"'
            . ' stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
        $points = [
            ['Read and send from any browser', 'Nothing to install. Your mail, folders and contacts in one place.'],
            ['New mail on your phone', 'Add this address to your phone\'s mail app and get mail the moment it arrives.'],
            ['Protected and signed', 'Spam filtering, encrypted connections and signed mail that inboxes trust.'],
        ];
        $list = '';
        foreach ($points as $p) {
            $list .= '<li><span class="km-tick">' . $tick . '</span><div><strong>' . $p[0] . '</strong><span>'
                . $p[1] . '</span></div></li>';
        }
        $brand = '<aside class="km-brand" aria-hidden="true"><div class="km-brand-top">'
            . '<div class="km-wordmark">' . $mark . '<span>KitoMail</span></div>'
            . '<h2>Your work email,<br>wherever you are.</h2>'
            . '<p class="km-lead">Sign in to read, write and organise your mail.</p>'
            . '<ul class="km-points">' . $list . '</ul></div>'
            . '<p class="km-brand-foot">KitoMail by Blackie Networks &middot; Built in Kenya</p></aside>';
        $note = '<p class="kitomail-note">Forgot your password? Ask whoever manages email at your organisation'
            . ' to set a new one.</p>';

        $html = str_replace('<div id="layout-content"', $brand . '<div id="layout-content"', $html);
        $html = str_replace('<div id="login-footer"', $note . '<div id="login-footer"', $html);
        $html = preg_replace('/(<div id="login-footer"[^>]*>)\s*&nbsp;&bull;&nbsp;\s*/', '$1', $html);

        return $html;
    }

    public function render_page($args)
    {
        $base = $this->urlbase;
        $head = '<link rel="icon" type="image/svg+xml" href="' . $base . 'icon.svg">'
            . '<link rel="apple-touch-icon" href="' . $base . 'icon-180.png">'
            . '<link rel="manifest" href="' . $base . 'manifest.json">'
            . '<meta name="apple-mobile-web-app-title" content="KitoMail">'
            . '<meta name="theme-color" content="#0E1A2B">';
        $args['content'] = preg_replace('/<link rel="shortcut icon"[^>]*>/i', '', $args['content']);
        $args['content'] = str_replace('</head>', $head . '</head>', $args['content']);

        if ($args['template'] == 'login') {
            $args['content'] = $this->login_page($args['content']);
        }

        return $args;
    }
}
