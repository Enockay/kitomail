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

    /** People sign in with their full address, so call the field that. */
    public function login_form($args)
    {
        $args['content'] = str_replace('>Username</label>', '>Email address</label>', $args['content']);
        $args['content'] = str_replace('name="_user"', 'name="_user" type="email" inputmode="email"', $args['content']);

        return $args;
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
            $note = '<p class="kitomail-note">Sign in with your full email address and its password.'
                . ' Forgot it? Ask whoever manages email for your organisation.</p>';
            $args['content'] = str_replace('<div id="login-footer"', $note . '<div id="login-footer"', $args['content']);
            $args['content'] = preg_replace('/(<div id="login-footer"[^>]*>)\s*&nbsp;&bull;&nbsp;\s*/', '$1', $args['content']);
        }

        return $args;
    }
}
