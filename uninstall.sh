#!/bin/bash
# Quita el arranque automático y el acceso del menú de SK0127-Linux.
# No borra esta carpeta ni tu configuración (skydimo-web/config.json).

set -u

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}"
UNIDAD="$CONFIG_DIR/systemd/user/skydimo-web.service"

if [ -z "${SKYDIMO_SIN_SYSTEMCTL:-}" ] && command -v systemctl >/dev/null 2>&1; then
    # Al detenerse, el servidor apaga las luces
    systemctl --user stop skydimo-web.service 2>/dev/null
fi

rm -f "$UNIDAD" "$CONFIG_DIR/autostart/skydimo-web.desktop" "$DATA_DIR/applications/skydimo-web.desktop"

if [ -z "${SKYDIMO_SIN_SYSTEMCTL:-}" ] && command -v systemctl >/dev/null 2>&1; then
    systemctl --user daemon-reload
fi

echo "Se quitaron el servicio, el arranque al iniciar sesión y el acceso del menú."
echo "Para borrar todo, elimina esta carpeta."
