# SK0127-Linux

Control web para las luces LED Skydimo SK0127 (65 LEDs alrededor del monitor) en Linux, con Node.js y Python.

## Características

- **9 efectos de música** que siguen el compás: detectan el tempo y marcan cada pulso.
- **Modo Ambient**: las luces toman el color de los bordes de la pantalla completa o de un área elegida con el ratón. Una superposición en pantalla permite comprobar de dónde sale cada color.
- **Color fijo**, con brillo y color que cambian al momento, sin reiniciar el efecto.
- **Detección automática de las luces**, aunque cambie el número de puerto. Si se desconectan, la web lo indica y, al volver a conectarlas, retoma el efecto que estaba activo.
- **Recuerda el último modo**, con su brillo, su color y sus ajustes, y lo retoma al arrancar.
- **Estado en tiempo real** en la web (Socket.IO), sin recargar la página.
- **Solo local**: por defecto solo acepta conexiones desde la propia computadora.

## Requisitos

- **Linux con X11.** El modo Ambient captura la pantalla con `mss`, que no funciona en Wayland.
- **Node.js 18 o superior, y npm.**
- **Python 3** con `venv`. Las dependencias de Python se instalan solas en un entorno propio.
- **PulseAudio o PipeWire**, con `parec` y `pactl`, para los efectos de música.
- **Pertenecer al grupo `dialout`**, para usar el puerto serie.
- **Opcional:**
  - `slop` (recomendado), `scrot` o `xdotool` para elegir un área personalizada.
  - GTK 3 para el Python del sistema (`python3-gi`, `gir1.2-gtk-3.0`) para la superposición de Ambient. Viene instalado en escritorios como Cinnamon o GNOME.

## Instalación

1. Descarga `SK0127-Linux-<versión>.tar.gz` desde [Releases](https://github.com/JRobertoMA/SK0127-Linux/releases) y descomprímelo en una carpeta donde vaya a quedarse:
   ```bash
   tar xzf SK0127-Linux-1.0.0.tar.gz
   cd SK0127-Linux-1.0.0
   ```
2. Ejecuta el instalador con tu usuario, sin `sudo`:
   ```bash
   ./install.sh
   ```
3. Abre **http://localhost:3000** o busca **Luces Skydimo** en el menú de aplicaciones.

El instalador:
- Comprueba los requisitos. En distribuciones con apt, ofrece instalar lo que falte; pide permiso antes de usar `sudo`.
- Ofrece añadirte al grupo `dialout` si no perteneces. Después hay que cerrar la sesión y volver a entrar.
- Crea el entorno de Python en `.venv/` e instala las dependencias de Node.
- Deja la web arrancando sola al iniciar sesión, como un servicio de tu usuario, y añade el acceso al menú.

Con `./install.sh --sin-arranque` solo prepara las dependencias; la web se inicia a mano (ver Uso).

**Si mueves la carpeta** o actualizas Node, vuelve a ejecutar `./install.sh`: el servicio guarda las rutas.

### Actualizar

Descomprime la versión nueva y ejecuta `./install.sh` en la carpeta nueva. Tu configuración y el último modo elegido se guardan fuera de la carpeta del programa, así que se conservan. Después puedes borrar la carpeta anterior.

### Desinstalar

```bash
./uninstall.sh
```

Quita el servicio, el arranque al iniciar sesión y el acceso del menú. Para borrar todo, elimina la carpeta.

## Uso

Con el arranque automático, la web ya está en marcha al iniciar sesión. El servicio se controla con:

```bash
systemctl --user status skydimo-web      # también stop, start, restart
journalctl --user -u skydimo-web -e      # registro del servidor
```

Sin el servicio, inícialo a mano y abre **http://localhost:3000**:

```bash
cd skydimo-web
npm start            # PORT=8080 npm start cambia el puerto
```

### Desde otro dispositivo

Por defecto el servidor solo escucha en `127.0.0.1`. Para usarlo desde el celular u otro equipo de tu red, inícialo así y abre `http://TU_IP:3000` (la IP sale de `hostname -I`):

```bash
HOST=0.0.0.0 npm start
```

No hay contraseña: cualquiera en esa red podrá controlar las luces. Para el servicio, cambia `HOST` en `~/.config/systemd/user/skydimo-web.service` y ejecuta `systemctl --user daemon-reload && systemctl --user restart skydimo-web`.

### La web

- **A la izquierda**, las secciones: Música, Ambient, Color fijo, Configuración y Registro. En pantallas estrechas pasan arriba, en dos filas. La web recuerda la última que abriste y, si hay algo encendido, abre la de ese modo.
- **Arriba**, siempre a la vista: el estado de las luces, lo que muestran ahora (con el color, si es uno solo), el brillo y el interruptor para encender o apagar. Encender usa el último color fijo.
- **Sin luces o sin servidor**, esa franja se vuelve ámbar o roja y los modos quedan desactivados hasta que vuelvan. Si las luces se desconectan con un efecto encendido, el interruptor muestra «En espera»: el efecto se retoma al reconectarlas, y apagarlo lo cancela.
- **Claro u oscuro**, según la preferencia del sistema.

## Modos

### Efectos de música

Analizan el audio que está sonando y detectan su tempo; tardan unos 5 segundos en engancharse al ritmo. Si no suena nada, se atenúan sin apagarse de golpe.

1. **VU Meter**: el volumen sube por ambos lados hacia el centro de arriba, de verde a rojo, con un punto que marca el máximo. Se adapta al rango de volumen de los últimos segundos.
2. **Visualizer**: espectro simétrico, con los graves abajo y los agudos arriba.
3. **Party**: franjas que alternan de color en cada pulso, con colores nuevos en cada compás.
4. **Star**: destello que se abre desde el centro de arriba con los graves.
5. **Sync**: un cometa del color de la nota dominante que salta en cada pulso y cruza la tira en cada compás.
6. **Sine**: una onda que avanza un paso en cada pulso y se queda quieta entre uno y otro.
7. **Bubbles**: una burbuja por pulso, alternando de lado, que nace con un destello y se apaga antes del siguiente pulso.
8. **Circles**: cada pulso lanza un anillo del centro hacia los extremos.
9. **Pulse**: el color elegido late con el pulso.

En canciones muy lentas (unos 75 BPM) pueden marcar el doble de pulsos.

### Ambient

- **Pantalla completa**: captura el monitor elegido en Configuración.
- **Área personalizada**: eliges con el ratón la zona que se captura; por ejemplo, un video sin sus barras negras.
- **Mostrar superposición** (interruptor): dibuja en pantalla la zona de la que sale cada LED y, a su lado, el color calculado. No altera lo que se captura y deja pasar los clics. Se recuerda al volver a Ambient.

### Color fijo

Elige un color con el selector o con los colores predefinidos. Las luces lo mantienen hasta que se apaguen o se elija otro modo.

## Lo que se recuerda

La web guarda lo último que eliges: el modo (con su área de Ambient o su fuente de audio), el brillo, el color, el monitor, la fuente de audio y la superposición. Al arrancar, por ejemplo al iniciar sesión, retoma ese modo en cuanto encuentra las luces. Si lo último que hiciste fue apagarlas, siguen apagadas. Cerrar la sesión o apagar el equipo apaga las luces, pero no cambia lo guardado.

Se guarda en `~/.local/state/sk0127-linux/estado.json`. Para empezar de cero, borra ese archivo y reinicia el servicio.

## Brillo y color

- **El brillo** se aplica al momento a cualquier efecto. El mínimo es 10 %.
- **El color** cambia al momento en Color fijo y en Pulse. Con cualquier otro efecto activo, elegir un color pasa a Color fijo.

## Configuración

### En la web

- **Puerto USB**: se elige solo, al encontrar las luces. El selector permite cambiarlo a mano, pero solo entre los puertos que no están excluidos.
- **Monitor**: el que captura Ambient (por defecto, el 1).
- **Fuente de audio**: por defecto, la salida predeterminada del sistema. Así sigue a la salida aunque la cambies, por ejemplo de los altavoces a los audífonos.

### Si hay otro dispositivo CH340 conectado

Las luces usan un chip CH340. Si hay otro dispositivo con el mismo chip (por ejemplo, los LED del mini PC AceMagic S1), no se distinguen por su nombre y los `/dev/ttyUSB*` pueden intercambiarse. Por eso las luces se reconocen por su respuesta a la consulta de modelo (`SK0127`) y por el puerto físico al que están conectadas.

`~/.config/sk0127-linux/config.json` permite fijarlo. No existe hasta que lo crees; parte de `skydimo-web/config.example.json`. Después reinicia el servicio (`systemctl --user restart skydimo-web`):

```json
{
  "preferred_port": "/dev/serial/by-path/...",
  "excluded_ports": ["/dev/serial/by-path/..."]
}
```

- `preferred_port` es el primer puerto en el que se buscan las luces.
- `excluded_ports` no se listan, no se consultan y nunca se abren. Pon aquí cualquier otro dispositivo CH340: el chip es muy común y el servidor pregunta a todos los CH340 si son unas luces. Si hay más de uno conectado, el instalador lo avisa.

Las rutas de `/dev/serial/by-path/` dependen del puerto USB físico. Para verlas:

```bash
ls -l /dev/serial/by-path/
```

También se lee `skydimo-web/config.json`, si existe, como en versiones anteriores; el instalador lo copia a `~/.config/sk0127-linux/`. Con los dos, se suman los puertos excluidos.

## API REST

Todas las peticiones con cuerpo usan JSON. Las que encienden un efecto responden **503** si las luces no están conectadas.

### Estado

**GET `/api/status`**

```json
{
  "effect": "audio_vu",
  "area": null,
  "lightsOn": true,
  "resume": null,
  "overlay": false,
  "brightness": 1,
  "color": { "r": 255, "g": 0, "b": 0 },
  "connected": true,
  "model": "SK0127",
  "port": "/dev/serial/by-path/pci-0000:00:14.0-usb-0:2.1:1.0-port0",
  "monitor": 1,
  "audioSource": "@DEFAULT_MONITOR@"
}
```

`effect` es `static`, `ambient`, uno de los efectos de música (`audio_vu`, `audio_visualizer`, `audio_party`, `audio_star`, `audio_sync`, `audio_sine`, `audio_bubbles`, `audio_circles`, `audio_pulse`) o `null` si están apagadas. `area` tiene el área personalizada de Ambient, si la hay. `resume` es el modo que se retomará cuando vuelvan a conectarse las luces, o `null`.

El mismo estado se envía por Socket.IO con el evento `status` cada vez que cambia. Los mensajes del controlador llegan con el evento `log`.

### Luces

| Método y ruta | Cuerpo | Qué hace |
|---|---|---|
| `POST /api/lights/color` | `{"r": 255, "g": 0, "b": 0}` | Color fijo (o cambia el color de Pulse) |
| `POST /api/lights/brightness` | `{"value": 0.8}` | Brillo, de 0 a 1 |
| `POST /api/lights/off` | — | Apaga las luces |

### Efectos

| Método y ruta | Cuerpo | Qué hace |
|---|---|---|
| `POST /api/effects/audio/:id` | — | Efecto de música, del 1 al 9 en el orden de la lista |
| `POST /api/effects/ambient` | `{"monitor": 1}` o `{"area": {"left": 0, "top": 0, "width": 1920, "height": 1080}}`, ambos opcionales | Ambient de un monitor o de un área |
| `POST /api/effects/ambient/custom` | — | Abre el selector de área en pantalla e inicia Ambient con ella |
| `POST /api/effects/ambient/overlay` | `{"enabled": true}` | Muestra u oculta la superposición |
| `POST /api/effects/stop` | — | Detiene el efecto y apaga las luces |

```bash
curl -X POST http://localhost:3000/api/effects/audio/1
```

### Configuración

| Método y ruta | Cuerpo | Qué hace |
|---|---|---|
| `GET /api/ports` | — | Puertos CH340 disponibles (sin los excluidos) |
| `GET /api/monitors` | — | Monitores; el 0 son todos juntos |
| `GET /api/audio-sources` | — | Salidas de audio que se pueden capturar |
| `POST /api/config/port` | `{"port": "/dev/ttyUSB1"}` | Elige un puerto de la lista |
| `POST /api/config/monitor` | `{"monitor": 1}` | Monitor para Ambient |
| `POST /api/config/audio-source` | `{"source": "@DEFAULT_MONITOR@"}` | Fuente de los efectos de música |

## Estructura

```
SK0127-Linux/
├── install.sh                   # Instalador: dependencias, servicio y menú
├── uninstall.sh                 # Quita el servicio y el acceso del menú
├── .venv/                       # Entorno de Python (lo crea install.sh)
├── requirements.txt             # Dependencias de Python
├── select_screen_area.py        # Selector de área para Ambient
└── skydimo-web/
    ├── src/server.js            # Servidor: web, API, Socket.IO y procesos de efectos
    ├── public/                  # Interfaz web (index.html, style.css, app.js)
    ├── skydimo_controller.py    # Controlador: conexión serie, color fijo y Ambient
    ├── audio_analysis.py        # Análisis de audio: niveles y seguimiento del ritmo
    ├── audio_effects.py         # Los 9 efectos de música
    ├── ambient_overlay.py       # Superposición de Ambient (GTK)
    ├── ports.py                 # Detección de las luces
    ├── config.example.json      # Ejemplo de config.json: puerto preferido y excluidos
    ├── arrancar.sh              # Arranca el servicio con acceso a la pantalla
    └── tests/                   # Pruebas (no necesitan las luces)
```

### Cómo funciona

```
navegador ──REST + Socket.IO──> server.js ──lanza──> skydimo_controller.py ──USB serie──> luces
```

- Cada efecto es un proceso de Python. Al cambiar de efecto, el servidor espera a que el anterior suelte el puerto. Si se piden varios seguidos, solo arranca el último.
- El brillo, el color y la superposición se envían al efecto en marcha por su entrada estándar, sin reiniciarlo.
- El servidor comprueba cada segundo si las luces siguen conectadas y las busca cuando aparece un dispositivo nuevo.

## Pruebas

Desde `skydimo-web/`:

```bash
../.venv/bin/python -m unittest discover -s tests
```

Prueban la detección de puertos, el controlador contra unas luces simuladas, el seguimiento del ritmo con música sintética y la correspondencia entre las zonas de Ambient y los LEDs.

## Solución de problemas

### La web dice «Luces desconectadas»
1. Comprueba que estén conectadas y que se detecten:
   ```bash
   cd skydimo-web && ../.venv/bin/python skydimo_controller.py --find-port
   ```
2. Si no se detectan, revisa que pertenezcas al grupo `dialout`: `sudo usermod -aG dialout $USER`, y después cierra la sesión y vuelve a entrar.
3. Si se detectan pero no se encienden, puede que otro programa tenga abierto el puerto (por ejemplo, OpenRGB u otro servidor de Skydimo).

### «Falta el entorno de Python» al iniciar
Ejecuta `./install.sh` en la carpeta del proyecto.

### «El puerto 3000 ya está en uso»
Ya hay otro servidor abierto, quizá el servicio. Detenlo con `systemctl --user stop skydimo-web` o usa otro puerto: `PORT=3001 npm start`.

### La web no abre al iniciar sesión
Revisa el registro con `journalctl --user -u skydimo-web -e`. Si Node se instaló con nvm y cambiaste de versión, vuelve a ejecutar `./install.sh`.

### Los efectos de música no reaccionan
1. Comprueba que se pueda capturar el audio:
   ```bash
   pactl list sources short
   ```
2. En Configuración, elige la salida por la que suena la música si no es la predeterminada.

### El área personalizada no funciona
Instala `slop` (`sudo apt install slop`) o vuelve a ejecutar `./install.sh`, que lo ofrece.

### La superposición no aparece
Necesita GTK 3 para el Python del sistema (`python3-gi` y `gir1.2-gtk-3.0`). El registro de la web muestra el error.

### No puedo acceder desde otro dispositivo
1. Inicia el servidor con `HOST=0.0.0.0 npm start`.
2. Permite el puerto en el firewall: `sudo ufw allow 3000`.
3. Comprueba que ambos estén en la misma red.

## Licencia

MIT
