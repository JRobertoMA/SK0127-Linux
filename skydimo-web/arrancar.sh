#!/bin/bash
# Arranca el servicio de la web con acceso a la pantalla (Ambient la necesita).
# Lo usan el inicio de sesión y el acceso del menú; con --abrir, además abre
# la web en el navegador cuando responde.

PUERTO=3000

systemctl --user import-environment DISPLAY XAUTHORITY 2>/dev/null
systemctl --user start skydimo-web.service || exit 1

if [ "${1:-}" = "--abrir" ]; then
    for _ in $(seq 1 50); do
        (exec 3<>"/dev/tcp/127.0.0.1/$PUERTO") 2>/dev/null && break
        sleep 0.2
    done
    xdg-open "http://localhost:$PUERTO" >/dev/null 2>&1 &
fi
