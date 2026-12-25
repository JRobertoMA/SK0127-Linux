# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Control de luces LED Skydimo SK0127 (65 LEDs, chip CH340) en Linux. El código, los comentarios, los logs y la interfaz están en español.

## Comandos

No hay linter ni paso de build.

```bash
# Dependencias (una sola vez, desde la raíz)
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cd skydimo-web && npm install

# Servidor web (http://localhost:3000)
npm start        # node src/server.js; acepta PORT y HOST (por defecto 127.0.0.1)
npm run dev      # con nodemon

# Lo que sigue supone el entorno activado
# Pruebas (desde skydimo-web/; no necesitan las luces)
python3 -m unittest discover -s tests
python3 -m unittest tests.test_ports.PortsTest.test_numeros_intercambiados   # una sola

# Probar el controlador sin el servidor (desde skydimo-web/). Sin --port, busca las luces
python3 skydimo_controller.py --find-port       # puerto y modelo de las luces
python3 skydimo_controller.py --list-ports      # también --list-monitors, --list-audio
python3 skydimo_controller.py --mode static --color-r 255 --color-g 0 --color-b 0
python3 skydimo_controller.py --mode audio_vu       # audio: por defecto, la salida predeterminada
python3 skydimo_controller.py --mode ambient --monitor 1
```

**Entorno de Python.** El proyecto usa su propio venv en `.venv/` (raíz). VS Code lo activa solo en cada terminal nueva (`.vscode/settings.json`); en otra terminal, `source .venv/bin/activate`. `server.js` usa siempre `.venv/bin/python`, así que `npm start` no necesita activarlo. Los comandos que ejecuta Claude no pasan por esa activación: usa la ruta absoluta de `.venv/bin/python` (con `../.venv/bin/python`, Python 3.14 emite avisos porque la ruta contiene `..`).

**Instalación y release.** `install.sh` (raíz, interactivo) comprueba requisitos, ofrece `apt` y `dialout`, prepara `.venv` y `node_modules` (`npm ci --omit=dev`) y genera tres archivos del usuario: `~/.config/systemd/user/skydimo-web.service` (ruta absoluta de `node`, que viene de nvm), `~/.config/autostart/skydimo-web.desktop` y `~/.local/share/applications/skydimo-web.desktop`. Los dos `.desktop` llaman a `skydimo-web/arrancar.sh`, que pasa `DISPLAY`/`XAUTHORITY` a systemd (`mss` los necesita para Ambient) y arranca el servicio. La unidad lleva `KillMode=mixed`: al detenerla, SIGTERM va solo a Node, que cierra el efecto; si llegara también al efecto, interrumpiría el apagado. `uninstall.sh` los borra. Para probarlo sin tocar la sesión: `XDG_CONFIG_HOME`/`XDG_DATA_HOME` a una carpeta temporal y `SKYDIMO_SIN_SYSTEMCTL=1`. El release es `git archive` de la etiqueta `vX.Y.Z`; `.gitattributes` deja fuera los archivos de desarrollo. `config.json` es de cada equipo y no está en git (ver `config.example.json`). Los commits van sin línea `Co-Authored-By`.

El audio requiere `parec` y `pactl` (PulseAudio o compatible). El acceso al puerto serial requiere pertenecer al grupo `dialout`.

## Arquitectura

```
public/app.js ──REST + Socket.IO──> src/server.js ──spawn(.venv)──> skydimo_controller.py ──serial──> LEDs
```

- **Un proceso Python por efecto.** `server.js` guarda en memoria el efecto pedido (`activeEffect`) y el proceso en marcha (`currentProcess`). Los cambios de efecto pasan por `enqueue()`: cada uno espera a que el anterior suelte el puerto y, si se piden varios seguidos, solo arranca el último.
- **Brillo y color en marcha.** Con `--stdin-control`, el efecto lee órdenes JSON por stdin (`{"brightness": 0.5}`, `{"color": [r, g, b]}`), sin reiniciarse. Si stdin se cierra, apaga las luces y termina.
- **Señales del controlador.** `SIGTERM`/`SIGINT` apagan las luces al salir; `SIGUSR1` las deja como están, para relevar un efecto por otro sin parpadeo. Código 0: luces apagadas (o relevo); 3: se perdió la conexión, y el servidor retoma el efecto al reconectar.
- **stdout frente a stderr en Python.** Los comandos `--list-*` y `select_screen_area.py` imprimen JSON en stdout, que Node parsea. Cualquier mensaje para humanos debe ir a stderr, o se rompe el parseo.
- **Estado guardado.** `saveState()` escribe en `~/.local/state/sk0127-linux/estado.json` lo que elige el usuario (efecto, brillo, color, monitor, audio, superposición); `loadState()` lo lee al arrancar y deja el efecto en `resumeEffect`, que `findSkydimoPort()` arranca al encontrar las luces. Un endpoint que cambie algo de eso debe llamar a `saveState()`. `shutdown()` activa `closing` antes de apagar: el apagado del cierre de sesión no se guarda.
- **El estado se difunde** con el evento `status` de Socket.IO (siempre mediante `getStatus()`/`emitStatus()`); la salida de Python se reenvía a la interfaz con el evento `log`.
- **Ambient con área personalizada**: `server.js` ejecuta `../select_screen_area.py` (en la raíz del repo, no en `skydimo-web/`) y pasa el área obtenida como `--area-*`.
- **Superposición de ambient.** `ambient_overlay.py` (GTK, con `/usr/bin/python3`: el `.venv` no trae GTK) dibuja en pantalla la zona de cada LED y su color. La abre el propio efecto ambient al recibir `{"overlay": true}` y recibe por stdin las zonas de `ambient_cells()` y los colores. Las muestras van fuera de las franjas capturadas (`DEPTH`) para no alterar lo que se mide.
- **Audio.** `audio_analysis.py` calcula niveles suavizados y un reloj de pulsos (`beat`, `pulse`, `period`) a partir del tempo; `audio_effects.py` dibuja. Los efectos deben moverse con el tiempo (`DT`) o el pulso, no con el volumen de un bloque: así era antes y se veían acelerados y sin ritmo. `PATH` recorre los LEDs en orden físico; `HEIGHT` y `DISTANCE` dan su posición.

Para añadir un efecto de audio: una clase `Effect` en `audio_effects.py` y su entrada en `EFFECTS`; su modo en `AUDIO_MODES` de `server.js` (en el orden de los botones); y un botón `.tile.effect-btn` con `data-effect` y `data-mode` en `public/index.html`.

**La interfaz web** sigue `DESIGN.md` (raíz): sobria, como los ajustes del sistema, en claro y oscuro. Sin emojis en la interfaz, el registro ni los mensajes de Python; iconos SVG solo en la navegación.

### Puertos: hay dos CH340 idénticos

El CH340 del hub son las luces Skydimo; el otro controla los LED del mini PC AceMagic S1 y lo usa el servicio `s1panel`. **Nunca se debe abrir ni escribir en el del mini PC.** Comparten VID/PID, no tienen número de serie y los `/dev/ttyUSB*` pueden intercambiarse.

- `skydimo-web/ports.py` concentra la detección: usa rutas `/dev/serial/by-path` (conexión física) y confirma las luces con la consulta `Moni-A`, a la que responden `SK0127,...`.
- `config.json` define `preferred_port` y `excluded_ports`. `load_config()` lee `~/.config/sk0127-linux/config.json` y `skydimo-web/config.json`: suma las exclusiones y manda el preferido del primero. Los excluidos no se listan ni se consultan, y `connect()` los rechaza.
- `watchPort()` en `server.js` comprueba cada segundo si el puerto sigue ahí y busca las luces cuando aparece un dispositivo serie nuevo. `selectedPort` es `null` mientras no estén conectadas, y `status.connected` lo refleja en la web. Un endpoint nuevo que inicie un efecto debe usar el middleware `requirePort`.
- El puerto se abre en exclusiva. Si se pierde la conexión, `send_colors()` lanza `PortLostError` y el proceso termina con código 3.

### Hardware y protocolo

- Serial a 115200 baudios. Cada trama es `b'Ada\x00\x00' + bytes([65])` seguida de 65 tripletas RGB. Los dos bytes tras `Ada\x00` son la cantidad de LEDs, y debe ser 65: con 64, como envía OpenRGB, el último LED (abajo a la izquierda) no se actualiza (comprobado con las luces).
- Las luces se apagan a los pocos segundos si no reciben tramas: un efecto sin animación debe reenviarlas (`KEEPALIVE_SECONDS`).
- Orden de los LEDs en la trama: la tira sube por la derecha (17), cruza la parte superior de derecha a izquierda (31) y baja por la izquierda (17). Comprobado con las luces; OpenRGB lo describe igual.

### Histórico

Los scripts de consola originales y el servidor antiguo (`server-old.js`) están fuera del repositorio, en `../skydimo_historico/`. Nada de este proyecto depende de ellos.

## Documentación

`README.md` (instalación, uso, API y solución de problemas) y `CHANGELOG.md`, en la raíz, describen el comportamiento actual: al cambiar un endpoint, un efecto o un requisito, actualízalos también.
