# KitoMail webmail: Roundcube with the KitoMail look, talking to our own Dovecot and Postfix.
FROM roundcube/roundcubemail:1.6.x-apache

# Elastic's palette in KitoMail colours: light blue becomes KitoMail blue, the dark grey menu becomes navy.
RUN cd /usr/src/roundcubemail/skins/elastic/styles && for f in *.min.css; do \
      sed -i -e 's/#37beff/#3556e8/gI' -e 's/rgba(55,190,255,/rgba(53,86,232,/g' \
             -e 's/#1eb6ff/#2b47c7/gI' -e 's/#13b2ff/#2b47c7/gI' -e 's/#007bb7/#2b47c7/gI' \
             -e 's/#006a9d/#2b47c7/gI' -e 's/#ebf9ff/#e8edff/gI' -e 's/#2f3a3f/#0e1a2b/gI' \
             -e 's/#00acff/#3556e8/gI' "$f"; \
    done

# Copied into the web root on every fresh container by the image's entrypoint.
COPY kitomail /usr/src/roundcubemail/plugins/kitomail
COPY kitomail.config.php /var/roundcube/config/kitomail.php
