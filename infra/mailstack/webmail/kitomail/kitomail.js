/* KitoMail: ask once, with a button, before showing pop-ups for new mail. Browsers only allow the
   permission prompt after a click, so the new-mail plugin alone would never get to ask. */
(function () {
    if (!window.rcmail || !('Notification' in window)) return;

    rcmail.addEventListener('init', function () {
        if (rcmail.env.task !== 'mail' || rcmail.env.action || rcmail.is_framed()) return;
        if (Notification.permission !== 'default') return;
        try { if (localStorage.getItem('kitomail-notify-dismissed')) return; } catch (e) {}
        var bar = $('<div id="kitomail-notify" role="region" aria-label="Notifications">'
            + '<span>Get a pop-up and a sound when new mail arrives.</span>'
            + '<button type="button" class="btn btn-primary kn-on">Turn on</button>'
            + '<button type="button" class="btn btn-secondary kn-later">Not now</button></div>');
        var close = function () {
            bar.remove();
            try { localStorage.setItem('kitomail-notify-dismissed', '1'); } catch (e) {}
        };
        bar.find('.kn-on').on('click', function () {
            Notification.requestPermission().then(function (perm) {
                close();
                if (perm === 'granted') {
                    new Notification('KitoMail', { body: 'Notifications are on. We will let you know when new mail arrives.',
                        icon: rcmail.assets_path('plugins/kitomail/icon-192.png') });
                } else {
                    rcmail.display_message('Pop-ups are blocked. To allow them, click the icon left of the address bar.', 'warning');
                }
            });
        });
        bar.find('.kn-later').on('click', close);
        $('#layout-list').prepend(bar);
    });
})();
