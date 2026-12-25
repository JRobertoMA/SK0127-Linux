# Changelog - SK0127-Linux

## 1.1.1 (2026-12-25)

### Corregido
- **Apagado al cerrar la sesión o detener el servicio.** systemd enviaba la señal de cierre al servidor y también al efecto, y la segunda interrumpía el envío del apagado: el efecto terminaba con un error y las luces podían quedar encendidas. Ahora el servicio solo avisa al servidor (`KillMode=mixed`), y el efecto bloquea las señales mientras apaga las luces. Para aplicarlo a una instalación anterior, vuelve a ejecutar `./install.sh`.

## 1.1.0 (2026-12-25)

### Añadido
- **Recuerda el último modo** con su brillo, su color, el monitor, la fuente de audio y la superposición, y lo retoma al arrancar en cuanto encuentra las luces. Si se apagaron desde la web, siguen apagadas. Se guarda en `~/.local/state/sk0127-linux/estado.json`; cerrar la sesión no cuenta como apagarlas.

### Cambiado
- **`config.json` se lee de `~/.config/sk0127-linux/`**, para que sobreviva a las actualizaciones. Se sigue leyendo `skydimo-web/config.json` (se suman las exclusiones) y el instalador lo copia a la ruta nueva.

### Corregido
- **Efectos de música al iniciar sesión:** si el servidor de sonido aún no está listo, la captura se reintenta durante 20 s en lugar de terminar el efecto.

## 1.0.0 (2026-12-25)

Primera versión publicada.

### Añadido
- **Instalador** (`install.sh`): comprueba los requisitos y ofrece instalarlos con apt, ofrece añadir el usuario al grupo `dialout`, prepara Python y Node, deja la web arrancando sola al iniciar sesión (servicio de usuario de systemd) y añade «Luces Skydimo» al menú. `uninstall.sh` lo deshace.
- **`config.example.json`**, como punto de partida para `config.json`, que ya no forma parte del repositorio porque depende de cada equipo.
- **Licencia MIT** (`LICENSE`).
- **Interfaz web nueva**, sobria como los ajustes del sistema y sin emojis: secciones en una barra lateral, una franja fija con el estado, lo que suena, el brillo y un interruptor de encendido, y tema claro u oscuro según el sistema. Sin luces o sin servidor, la franja cambia de color y los modos se desactivan. Muestra «En espera» cuando un efecto se retomará al reconectar las luces.
- **`resume` en el estado** (`GET /api/status`): el modo que se retomará al reconectar las luces.
- **Efectos de música al compás.** Un análisis nuevo (`audio_analysis.py`) estima el tempo y lleva un reloj de pulsos; los niveles suben rápido, bajan despacio y se ajustan solos al volumen. Los efectos pasan a `audio_effects.py`.
- **Superposición de Ambient** (`ambient_overlay.py`): muestra en pantalla la zona de la que sale cada LED y su color calculado. Se activa con un botón en la web o con `POST /api/effects/ambient/overlay`.
- **Detección de las luces por su respuesta** a la consulta de modelo (`SK0127`) y por su puerto físico (`/dev/serial/by-path`), aunque cambie el número de `/dev/ttyUSB*`.
- **`config.json`**, con `preferred_port` y `excluded_ports`. Los puertos excluidos nunca se abren.
- **Aviso de conexión** en la web («Luces conectadas», «Luces desconectadas» o «Sin conexión con el servidor») que se actualiza solo, sin recargar la página.
- **Retomar el efecto** al volver a conectar las luces.
- **Pruebas** en `tests/`: puertos, controlador con luces simuladas, ritmo y efectos, y zonas de Ambient.
- **Entorno de Python propio** en `.venv/` (`requirements.txt`). `install.sh` lo crea y el servidor lo usa sin activarlo.

### Cambiado
- **El brillo y el color** se aplican al efecto en marcha sin reiniciarlo, así que ya no parpadea ni pierde el área personalizada.
- **Al cambiar de efecto** el servidor espera a que el anterior suelte el puerto, sin un parpadeo negro entre uno y otro. Si se piden varios seguidos, solo arranca el último.
- **Los efectos de música, rediseñados**, porque antes se veían acelerados y sin ritmo:
  - Sync es un cometa que salta en cada pulso.
  - Sine avanza un paso por pulso.
  - Bubbles saca una burbuja por pulso.
  - VU Meter usa el rango de volumen reciente, para que los laterales no queden siempre llenos.
- **La fuente de audio por defecto** es la salida predeterminada del sistema (`@DEFAULT_MONITOR@`), y la lista muestra nombres legibles.
- **El servidor escucha solo en `127.0.0.1`.** Con `HOST=0.0.0.0` acepta conexiones de la red; `PORT` cambia el puerto.
- **Dependencias de Node actualizadas**: `npm audit` pasa de 13 avisos a 0.

### Corregido
- **El color fijo** se apagaba a los pocos segundos: ahora se reenvía cada 1,5 s.
- **Apagar** ahora apaga las luces de verdad, también al cerrar el servidor.
- **El modo Ambient** tenía invertidos los dos laterales.
- **Desconectar las luces** ya no deja la web marcándolas como conectadas.

### Eliminado
- **`skydimo-web.service`, `install.sh` e `install-tools.sh` de `skydimo-web/`**: el servicio no funcionaba; los sustituye el instalador de la raíz.
- **Los scripts de consola antiguos** (`ambient_monitor_linux.py`, `ambient_monitor_headless.py`, `audio_reactive_full.py`) y `server-old.js`. Se guardaron fuera del proyecto, en `../skydimo_historico/`.

## Versión anterior: modos de Ambient

- **Área personalizada**: se elige con el ratón mediante `slop`, `scrot` o `xdotool` (`select_screen_area.py`, `install-tools.sh`).
- **Botones separados** en la web para cada modo de Ambient.
- **Endpoints** `/api/effects/ambient/primary` y `/all`. Después se unieron en `POST /api/effects/ambient`, que acepta `monitor` (el 0 son todos juntos) o `area`.
