#!/bin/sh
# Comme les images linuxserver : démarre en root, donne /data à PUID:PGID, puis lance l'app sous cet utilisateur.
set -e
PUID="${PUID:-1000}"
PGID="${PGID:-1000}"
for id in "$PUID" "$PGID"; do
    case "$id" in ''|*[!0-9]*) echo "PUID/PGID doivent être des nombres (id -u / id -g) : '$id'" >&2; exit 1;; esac
done
# « 01000 » -> 1000 (pas $((…)) : octal) ; « || : » car expr sort en 1 quand le résultat vaut 0
PUID=$(expr "$PUID" + 0 || :); PGID=$(expr "$PGID" + 0 || :)

if [ "$(id -u)" = 0 ]; then
    mkdir -p /data
    # shortcut: seul le propriétaire de /data est testé (le cache des pochettes compte des milliers de fichiers) ;
    # un sous-dossier créé en root à la main n'est pas corrigé : faire alors un chown -R de ./data.
    [ "$(stat -c %u:%g /data)" = "$PUID:$PGID" ] || chown -R "$PUID:$PGID" /data
    exec setpriv --reuid="$PUID" --regid="$PGID" --clear-groups -- "$@"
fi
exec "$@"   # lancé avec --user : on garde l'utilisateur imposé
