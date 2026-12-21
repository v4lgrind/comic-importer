#!/bin/sh
# Comme les images linuxserver : démarre en root, donne /data à PUID:PGID, puis lance l'app sous cet utilisateur.
set -e
PUID="${PUID:-1000}"
PGID="${PGID:-1000}"

if [ "$(id -u)" = 0 ]; then
    mkdir -p /data
    # chown -R seulement si besoin : le cache des pochettes peut compter des milliers de fichiers
    [ "$(stat -c %u:%g /data)" = "$PUID:$PGID" ] || chown -R "$PUID:$PGID" /data
    exec setpriv --reuid="$PUID" --regid="$PGID" --clear-groups -- "$@"
fi
exec "$@"   # lancé avec --user : on garde l'utilisateur imposé
