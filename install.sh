#!/bin/bash
# Instalador de SK0127-Linux: prepara Python y Node y deja la web arrancando
# sola al iniciar sesión, con un acceso en el menú de aplicaciones.
#
#   ./install.sh                 instalación completa
#   ./install.sh --sin-arranque  sin servicio ni acceso en el menú (se usa con npm start)
#
# Se puede volver a ejecutar para actualizar o tras mover la carpeta.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WEB="$ROOT/skydimo-web"
VENV="$ROOT/.venv"
PUERTO=3000
NODE_MINIMO=18

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}"
UNIDAD="$CONFIG_DIR/systemd/user/skydimo-web.service"
AUTOARRANQUE="$CONFIG_DIR/autostart/skydimo-web.desktop"
MENU="$DATA_DIR/applications/skydimo-web.desktop"
CONFIG_USUARIO="$CONFIG_DIR/sk0127-linux/config.json"

CON_ARRANQUE=1
for arg in "$@"; do
    case "$arg" in
        --sin-arranque) CON_ARRANQUE=0 ;;
        -h|--ayuda|--help)
            sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
            exit 0 ;;
        *) echo "Opción desconocida: $arg (usa --ayuda)" >&2; exit 2 ;;
    esac
done

titulo() { printf '\n== %s\n' "$1"; }
aviso() { printf '   Aviso: %s\n' "$1"; }
error() { printf '\nError: %s\n' "$1" >&2; exit 1; }

# Pregunta sí/no; sin terminal interactiva responde que no
preguntar() {
    local respuesta
    [ -t 0 ] || return 1
    read -r -p "   $1 [s/N] " respuesta
    [[ "$respuesta" =~ ^[sS]$ ]]
}

hay() { command -v "$1" >/dev/null 2>&1; }

# Escapa una ruta para el Exec de un .desktop
desktop_exec() {
    local s="$1"
    s="${s//\\/\\\\}"; s="${s//\"/\\\"}"; s="${s//\`/\\\`}"; s="${s//\$/\\\$}"
    printf '"%s"' "$s"
}

[ -f "$WEB/package.json" ] || error "no encuentro skydimo-web/ junto a este script."
[ "$(id -u)" -ne 0 ] || error "ejecútalo con tu usuario, sin sudo: el servicio es de tu sesión."

echo "Instalando SK0127-Linux en $ROOT"

# ---------------------------------------------------------------- 1. Sesión
titulo "Sesión gráfica"
case "${XDG_SESSION_TYPE:-}" in
    wayland) aviso "estás en Wayland. El modo Ambient solo funciona en X11; los demás modos sí." ;;
    x11) echo "   X11" ;;
    *) aviso "no se pudo saber si la sesión es X11. Ambient necesita X11." ;;
esac

# ------------------------------------------------------------ 2. Requisitos
titulo "Requisitos"
FALTAN=()       # paquetes de apt obligatorios
OPCIONALES=()   # paquetes de apt recomendados
FALTAN_TXT=()   # descripción para quien no usa apt

if hay node; then
    NODE_MAYOR="$(node -p 'process.versions.node.split(".")[0]')"
    if [ "$NODE_MAYOR" -lt "$NODE_MINIMO" ]; then
        error "tienes Node.js $(node --version) y hace falta la versión $NODE_MINIMO o superior. Actualízalo (por ejemplo con nvm) y vuelve a ejecutar el instalador."
    fi
    echo "   Node.js $(node --version)"
else
    FALTAN+=(nodejs npm); FALTAN_TXT+=("Node.js $NODE_MINIMO o superior")
fi
if hay node && ! hay npm; then
    FALTAN+=(npm); FALTAN_TXT+=("npm")
fi

if hay python3; then
    echo "   $(python3 --version)"
    if ! python3 -c 'import venv, ensurepip' 2>/dev/null; then
        FALTAN+=(python3-venv); FALTAN_TXT+=("el módulo venv de Python")
    fi
else
    FALTAN+=(python3 python3-venv); FALTAN_TXT+=("Python 3 con venv")
fi

if hay parec && hay pactl; then
    echo "   parec y pactl (audio)"
else
    FALTAN+=(pulseaudio-utils); FALTAN_TXT+=("parec y pactl, para los efectos de música")
fi

if hay slop || hay scrot || hay xdotool; then
    echo "   Selector de área"
else
    OPCIONALES+=(slop); FALTAN_TXT+=("opcional: slop, para elegir un área en Ambient")
fi

if [ -x /usr/bin/python3 ] && /usr/bin/python3 -c 'import gi; gi.require_version("Gtk", "3.0")' 2>/dev/null; then
    echo "   GTK 3 (superposición de Ambient)"
else
    OPCIONALES+=(python3-gi gir1.2-gtk-3.0); FALTAN_TXT+=("opcional: GTK 3 para Python, para la superposición de Ambient")
fi

if [ ${#FALTAN[@]} -gt 0 ] || [ ${#OPCIONALES[@]} -gt 0 ]; then
    echo "   Faltan:"
    printf '     - %s\n' "${FALTAN_TXT[@]}"
    PAQUETES=("${FALTAN[@]}" "${OPCIONALES[@]}")
    if hay apt-get; then
        if preguntar "¿Instalarlos ahora con 'sudo apt install ${PAQUETES[*]}'?"; then
            sudo apt-get update
            sudo apt-get install -y "${PAQUETES[@]}"
        elif [ ${#FALTAN[@]} -gt 0 ]; then
            error "faltan requisitos obligatorios. Instálalos con: sudo apt install ${FALTAN[*]}"
        fi
    elif [ ${#FALTAN[@]} -gt 0 ]; then
        error "instala los requisitos obligatorios con el gestor de paquetes de tu distribución y vuelve a ejecutar el instalador."
    fi
fi

# ----------------------------------------------------------- 3. Puerto serie
titulo "Acceso al puerto serie"
if id -nG | tr ' ' '\n' | grep -qx dialout; then
    echo "   Perteneces al grupo dialout"
else
    aviso "tu usuario no está en el grupo dialout y no podrá usar las luces."
    if preguntar "¿Añadirlo ahora con 'sudo usermod -aG dialout $USER'?"; then
        sudo usermod -aG dialout "$USER"
        aviso "cierra la sesión y vuelve a entrar para que el cambio tenga efecto."
    else
        echo "   Puedes hacerlo luego: sudo usermod -aG dialout \$USER"
    fi
fi

# ---------------------------------------------------------- 4. Dependencias
titulo "Dependencias de Python"
if [ ! -x "$VENV/bin/python" ]; then
    python3 -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --quiet --disable-pip-version-check -r "$ROOT/requirements.txt"
echo "   Entorno listo en .venv/"

titulo "Dependencias de Node.js"
(cd "$WEB" && npm ci --omit=dev --no-audit --no-fund --loglevel=error)
echo "   Listas en skydimo-web/node_modules/"

# ------------------------------------------------------- 5. Configuración
# Fuera de la carpeta del programa, para que sobreviva a las actualizaciones
if [ -f "$WEB/config.json" ] && [ ! -f "$CONFIG_USUARIO" ]; then
    mkdir -p "$(dirname "$CONFIG_USUARIO")"
    cp "$WEB/config.json" "$CONFIG_USUARIO"
    titulo "Configuración"
    echo "   Copiada a $CONFIG_USUARIO"
fi

# ------------------------------------------------ 6. Otros adaptadores CH340
CH340="$("$VENV/bin/python" - "$WEB" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import ports
config = ports.load_config()
print('\n'.join(p['device'] for p in ports.list_usb_ports(config) if p['description'] == 'CH340'))
PY
)" || CH340=""
if [ "$(printf '%s' "$CH340" | grep -c .)" -gt 1 ]; then
    titulo "Varios adaptadores CH340"
    echo "   Hay más de uno conectado:"
    while read -r puerto; do printf '     %s\n' "$puerto"; done <<< "$CH340"
    echo "   El servidor solo usa el que responde como luces SK0127, pero les pregunta"
    echo "   a todos. Si uno controla otro aparato, exclúyelo: copia"
    echo "   skydimo-web/config.example.json como $CONFIG_USUARIO"
    echo "   y pon su ruta en \"excluded_ports\". Después vuelve a ejecutar el instalador."
fi

# -------------------------------------------------------- 7. Arranque y menú
if [ "$CON_ARRANQUE" -eq 0 ]; then
    titulo "Listo"
    echo "   Inicia la web con:  cd skydimo-web && npm start"
    echo "   y ábrela en http://localhost:$PUERTO"
    exit 0
fi

titulo "Arranque automático y acceso en el menú"
NODE_BIN="$(command -v node)"
ARRANCAR="$WEB/arrancar.sh"
mkdir -p "$(dirname "$UNIDAD")" "$(dirname "$AUTOARRANQUE")" "$(dirname "$MENU")"

# systemd: las comillas protegen los espacios y %% evita que % se expanda
q() { local s="${1//%/%%}"; printf '"%s"' "${s//\"/\\\"}"; }

cat > "$UNIDAD" <<EOF
[Unit]
Description=SK0127-Linux: control web de las luces Skydimo
After=pipewire-pulse.service pulseaudio.service

[Service]
Type=simple
WorkingDirectory=${WEB//%/%%}
ExecStart=$(q "$NODE_BIN") $(q "$WEB/src/server.js")
Environment=HOST=127.0.0.1
Environment=PORT=$PUERTO
Restart=on-failure
RestartSec=5
# Al detener, la señal va solo al servidor: él apaga las luces y cierra los efectos
KillMode=mixed
TimeoutStopSec=15
EOF

cat > "$AUTOARRANQUE" <<EOF
[Desktop Entry]
Type=Application
Name=SK0127-Linux
Comment=Arranca el control web de las luces Skydimo
Exec=$(desktop_exec "$ARRANCAR")
Icon=preferences-color
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
EOF

cat > "$MENU" <<EOF
[Desktop Entry]
Type=Application
Name=Luces Skydimo
GenericName=Control de luces LED
Comment=Abre el control web de las luces Skydimo SK0127
Exec=$(desktop_exec "$ARRANCAR") --abrir
Icon=preferences-color
Terminal=false
Categories=Utility;
Keywords=skydimo;led;luces;ambient;
EOF

echo "   Servicio:   $UNIDAD"
echo "   Al iniciar sesión: $AUTOARRANQUE"
echo "   Menú:       $MENU"

if [ -n "${SKYDIMO_SIN_SYSTEMCTL:-}" ]; then
    echo "   (SKYDIMO_SIN_SYSTEMCTL: no se arranca el servicio)"
    exit 0
fi

systemctl --user daemon-reload
if systemctl --user is-active --quiet skydimo-web.service; then
    systemctl --user restart skydimo-web.service
elif (exec 3<>"/dev/tcp/127.0.0.1/$PUERTO") 2>/dev/null; then
    titulo "Listo, pero el puerto $PUERTO está ocupado"
    echo "   Otro programa usa el puerto $PUERTO (quizá un 'npm start' abierto)."
    echo "   Ciérralo y arranca la web desde el menú, o vuelve a iniciar sesión."
    exit 0
else
    "$ARRANCAR"
fi

titulo "Comprobando"
ESTADO=""
for _ in $(seq 1 30); do
    if ESTADO="$("$NODE_BIN" -e "fetch('http://127.0.0.1:$PUERTO/api/status').then(r => r.json()).then(s => console.log(s.connected ? 'Luces conectadas' + (s.model ? ' (' + s.model + ')' : '') : 'El servidor funciona, pero no encuentra las luces')).catch(() => process.exit(1))" 2>/dev/null)"; then
        break
    fi
    sleep 0.5
done

if [ -z "$ESTADO" ]; then
    error "el servicio no responde. Revisa el registro con: journalctl --user -u skydimo-web -e"
fi

titulo "Listo"
echo "   $ESTADO"
echo "   Abre http://localhost:$PUERTO o busca «Luces Skydimo» en el menú."
echo "   La web arrancará sola cada vez que inicies sesión."
