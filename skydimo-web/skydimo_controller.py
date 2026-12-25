#!/usr/bin/env python3
"""
Skydimo Controller - Script unificado para control de luces LED
Controlado completamente por parámetros, sin interacción por consola
"""
import argparse
import json
import os
import select
import signal
import subprocess
import sys
import threading
import time

import mss
import numpy as np
import serial
from PIL import Image, ImageEnhance

from audio_analysis import CHUNK, DT, RATE, AudioAnalyzer
from audio_effects import EFFECTS
from ports import BAUD_RATE, find_port, is_excluded, list_usb_ports, load_config

# --- CONFIGURACIÓN DEL HARDWARE ---
TOTAL_LEDS = 65

# Distribución de LEDs
LEDS_IZQ = 17
LEDS_TOP = 31
LEDS_DER = 17

# Las luces se apagan si dejan de recibir tramas; OpenRGB usa este mismo periodo
KEEPALIVE_SECONDS = 1.5

# Código de salida cuando se pierden las luces (server.js retoma el efecto)
EXIT_PORT_LOST = 3
# Al iniciar sesión el servidor de sonido puede tardar: se reintenta la captura
AUDIO_RETRY_SECONDS = 1.0
AUDIO_WAIT_SECONDS = 20

# --- CONFIGURACIÓN DE AMBIENT ---
DEPTH = 150
SATURATION = 1.5
SMOOTHING = 0.4
# La tira sube por la derecha, cruza por arriba y baja por la izquierda (así se ve
# en el VU Meter). Las capturas van de arriba abajo: la derecha se invierte
REVERSE_LEFT = False
REVERSE_RIGHT = True

# La superposición usa GTK, que trae el Python del sistema y no el entorno .venv
OVERLAY_PYTHON = '/usr/bin/python3'
OVERLAY_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ambient_overlay.py')
OVERLAY_INTERVAL = 0.1  # segundos entre actualizaciones de sus colores

class PortLostError(Exception):
    """El puerto dejó de responder (por ejemplo, luces desconectadas)"""


class AudioLostError(Exception):
    """La captura de audio se cerró (fuente inexistente o servidor caído)"""


class SkydimoCont:
    """Controlador principal de luces Skydimo"""

    def __init__(self, port, brightness=1.0):
        self.port = port
        self.brightness = brightness
        self.ser = None
        self.parec_process = None
        self.current_color = (255, 0, 0)
        self.updated = threading.Event()  # llegó una orden de brillo o color
        self.stopping = False
        self.keep_lights = False
        self.overlay_wanted = False
        self.overlay = None

    # ==================== CONTROL DEL PROCESO ====================

    def handle_signals(self):
        """SIGTERM y SIGINT apagan las luces al salir. SIGUSR1 sale dejándolas como
        están, para que el siguiente efecto las releve sin un parpadeo negro"""
        def stop(signum, frame):
            if self.stopping:
                return  # no interrumpir el apagado
            self.stopping = True
            self.keep_lights = signum == signal.SIGUSR1
            raise KeyboardInterrupt

        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGUSR1):
            signal.signal(signum, stop)

    def listen_commands(self):
        """Lee órdenes JSON de stdin, una por línea: {"brightness": 0.5} o
        {"color": [r, g, b]} o {"overlay": true}. Si se cierra (el servidor murió), detiene el efecto"""
        def listen():
            # Sin búfer: un hilo bloqueado en sys.stdin impide cerrar Python limpiamente
            with open(0, 'rb', buffering=0, closefd=False) as stdin:
                for line in stdin:
                    try:
                        command = json.loads(line)
                        if 'brightness' in command:
                            self.set_brightness(float(command['brightness']))
                        if 'color' in command:
                            self.set_color(*(int(c) for c in command['color']))
                        if 'overlay' in command:
                            self.overlay_wanted = bool(command['overlay'])
                    except (ValueError, TypeError) as e:
                        print(f"Orden no válida {line!r}: {e}", file=sys.stderr)
                    self.updated.set()
            os.kill(os.getpid(), signal.SIGTERM)

        threading.Thread(target=listen, daemon=True).start()

    def connect(self):
        """Conectar al puerto serial"""
        if is_excluded(self.port, load_config()):
            print(f"ERROR: {self.port} está excluido en config.json (no son las luces)", file=sys.stderr)
            return False

        # Acceso exclusivo: dos procesos a la vez mezclarían sus tramas. Se
        # reintenta porque el efecto anterior puede tardar en soltar el puerto.
        deadline = time.monotonic() + 2
        while True:
            try:
                self.ser = serial.Serial(self.port, BAUD_RATE, timeout=0.05, exclusive=True)
                time.sleep(0.5)
                return True
            except (OSError, serial.SerialException) as e:
                if time.monotonic() > deadline:
                    print(f"ERROR: No se pudo conectar al puerto {self.port}: {e}", file=sys.stderr)
                    return False
                time.sleep(0.1)

    def disconnect(self):
        """Desconectar y limpiar. Devuelve True si se apagaron las luces"""
        self._stop_overlay()
        if self.parec_process:
            self.parec_process.terminate()
            try:
                self.parec_process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.parec_process.kill()

        if not self.ser or not self.ser.is_open:
            return False

        turned_off = False
        if not self.keep_lights:
            try:
                self.turn_off()
                turned_off = True
            except PortLostError:
                pass
        self.ser.close()
        return turned_off

    def send_colors(self, colors):
        """Envía colores a las luces"""
        if not self.ser or not self.ser.is_open:
            return False

        try:
            header = b'Ada\x00\x00' + bytes([TOTAL_LEDS])
            data = bytearray()

            for r, g, b in colors:
                data.append(int(min(255, max(0, r * self.brightness))))
                data.append(int(min(255, max(0, g * self.brightness))))
                data.append(int(min(255, max(0, b * self.brightness))))

            self.ser.write(header + data)
            self.ser.flush()
            return True
        except (OSError, serial.SerialException) as e:
            raise PortLostError(str(e)) from e

    def set_brightness(self, value):
        """Actualiza el brillo dinámicamente"""
        self.brightness = max(0.1, min(1.0, value))

    def set_color(self, r, g, b):
        """Actualiza el color actual"""
        self.current_color = (r, g, b)

    # ==================== EFECTOS ESTÁTICOS ====================

    def static_color(self):
        """Color estático: reenvía el color actual hasta que se detenga"""
        print(f"Color estático: RGB{self.current_color}", file=sys.stderr)
        while True:
            self.updated.clear()
            self.send_colors([self.current_color] * TOTAL_LEDS)
            self.updated.wait(KEEPALIVE_SECONDS)

    def turn_off(self):
        """Apagar luces"""
        # Dos veces: si se interrumpió una trama a medias, el controlador toma
        # el principio de la primera como el resto de aquella
        for _ in range(2):
            self.send_colors([(0, 0, 0)] * TOTAL_LEDS)
        time.sleep(0.1)

    # ==================== EFECTOS DE AUDIO ====================

    def _start_parec(self, audio_source):
        """Inicia captura de audio"""
        cmd = [
            'parec',
            '--device', audio_source,
            '--rate', str(RATE),
            '--channels', '1',
            '--format', 's16le',
            '--latency-msec', '50'
        ]

        self.parec_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            bufsize=0
        )

    def _stop_parec(self):
        if self.parec_process:
            self.parec_process.stdout.close()
            try:
                self.parec_process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.parec_process.kill()
                self.parec_process.wait()
            self.parec_process = None

    def _audio_frames(self, audio_source):
        """Entrega bloques de CHUNK muestras. Cuando no suena nada, el sistema deja
        de enviar datos: se entrega silencio para que las luces sigan recibiendo tramas.
        Si la captura se corta (el servidor de sonido aún no arrancó o se reinició),
        se reintenta cada segundo; tras AUDIO_WAIT_SECONDS sin audio, se abandona"""
        size = CHUNK * 2
        pending = b''
        timeout = 0.25
        stream = None
        retry_at = 0.0
        give_up = time.monotonic() + AUDIO_WAIT_SECONDS
        warned = False

        while True:
            if stream is None:
                if time.monotonic() < retry_at:
                    time.sleep(DT)
                    yield np.zeros(CHUNK, dtype=np.int16)
                    continue
                self._start_parec(audio_source)
                stream = self.parec_process.stdout.fileno()
                pending = b''

            ready, _, _ = select.select([stream], [], [], timeout)
            if not ready:
                timeout = DT  # en silencio se mantiene el ritmo de tramas, para apagarse suave
                yield np.zeros(CHUNK, dtype=np.int16)
                continue

            timeout = 0.25
            data = os.read(stream, size - len(pending))
            if not data:
                self._stop_parec()
                stream = None
                if time.monotonic() >= give_up:
                    raise AudioLostError(f"No se pudo capturar el audio de {audio_source}")
                if not warned:
                    print("El audio aún no está disponible; se reintenta", file=sys.stderr)
                    warned = True
                retry_at = time.monotonic() + AUDIO_RETRY_SECONDS
                continue
            give_up = time.monotonic() + AUDIO_WAIT_SECONDS
            warned = False
            pending += data
            if len(pending) == size:
                yield np.frombuffer(pending, dtype=np.int16)
                pending = b''

    def audio_effect(self, mode, audio_source):
        """Ejecuta uno de los efectos de audio_effects.py"""
        analyzer = AudioAnalyzer()
        effect = EFFECTS[mode](lambda: self.current_color)
        print(f"Efecto: {effect.name}", file=sys.stderr)
        for block in self._audio_frames(audio_source):
            self.send_colors(effect.frame(analyzer.process(block)))

    # ==================== MODO AMBIENT ====================

    def ambient_mode(self, monitor_config):
        """Modo ambient - Sincronización con pantalla"""
        print("Modo Ambient: {width}x{height} en ({left}, {top})".format(**monitor_config), file=sys.stderr)
        cells = ambient_cells(monitor_config['width'], monitor_config['height'])
        with mss.MSS() as sct:
            prev_colors = [(0, 0, 0)] * TOTAL_LEDS
            last_overlay = 0.0

            while True:
                prev_colors = self._capture_and_process(sct, monitor_config, prev_colors)
                self.send_colors(prev_colors)
                if time.monotonic() - last_overlay >= OVERLAY_INTERVAL:
                    self._update_overlay(monitor_config, cells, prev_colors)
                    last_overlay = time.monotonic()

    def _update_overlay(self, area, cells, colors):
        """Abre, actualiza o cierra la superposición según se haya pedido"""
        if not self.overlay_wanted:
            self._stop_overlay()
            return
        try:
            if not self.overlay:
                self.overlay = subprocess.Popen([OVERLAY_PYTHON, OVERLAY_SCRIPT],
                                                stdin=subprocess.PIPE, text=True)
                area = {k: area[k] for k in ('left', 'top', 'width', 'height')}
                print(json.dumps({'area': area, 'cells': cells, 'zones': AMBIENT_ZONES, 'depth': DEPTH}),
                      file=self.overlay.stdin, flush=True)
                print("Superposición visible", file=sys.stderr)
            print(json.dumps({'colors': colors}), file=self.overlay.stdin, flush=True)
        except OSError as e:
            print(f"ERROR: No se pudo mostrar la superposición: {e}", file=sys.stderr)
            self.overlay_wanted = False
            self._stop_overlay()

    def _stop_overlay(self):
        if not self.overlay:
            return
        overlay, self.overlay = self.overlay, None
        try:
            overlay.stdin.close()
            overlay.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            overlay.kill()
        print("Superposición oculta", file=sys.stderr)

    def _capture_and_process(self, sct, monitor, prev_colors):
        """Captura y procesa pantalla"""
        sct_img = sct.grab(monitor)
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")

        if SATURATION != 1.0:
            converter = ImageEnhance.Color(img)
            img = converter.enhance(SATURATION)

        width, height = img.size

        # Zona izquierda
        left_crop = img.crop((0, 0, DEPTH, height))
        left_leds = left_crop.resize((1, LEDS_IZQ), resample=Image.Resampling.BOX)
        left_data = list(left_leds.get_flattened_data())
        if REVERSE_LEFT:
            left_data.reverse()

        # Zona superior
        top_crop = img.crop((0, 0, width, DEPTH))
        top_leds = top_crop.resize((LEDS_TOP, 1), resample=Image.Resampling.BOX)
        top_data = list(top_leds.get_flattened_data())
        top_data.reverse()

        # Zona derecha
        right_crop = img.crop((width - DEPTH, 0, width, height))
        right_leds = right_crop.resize((1, LEDS_DER), resample=Image.Resampling.BOX)
        right_data = list(right_leds.get_flattened_data())
        if REVERSE_RIGHT:
            right_data.reverse()

        current_colors = right_data + top_data + left_data

        # Suavizado
        final_colors = []
        for i in range(len(current_colors)):
            old_r, old_g, old_b = prev_colors[i]
            new_r, new_g, new_b = current_colors[i]
            final_colors.append((
                int(old_r * SMOOTHING + new_r * (1 - SMOOTHING)),
                int(old_g * SMOOTHING + new_g * (1 - SMOOTHING)),
                int(old_b * SMOOTHING + new_b * (1 - SMOOTHING))
            ))

        return final_colors


# ==================== FUNCIONES AUXILIARES ====================

def ambient_cells(width, height):
    """Zona de la pantalla [x, y, ancho, alto] de la que sale cada LED, en el
    orden de la trama. Sigue los mismos recortes y giros que _capture_and_process"""
    def split(x, y, w, h, count, vertical):
        size = (h if vertical else w) / count
        return [[x, round(y + i * size), w, round(y + (i + 1) * size) - round(y + i * size)] if vertical
                else [round(x + i * size), y, round(x + (i + 1) * size) - round(x + i * size), h]
                for i in range(count)]

    left = split(0, 0, DEPTH, height, LEDS_IZQ, True)
    top = split(0, 0, width, DEPTH, LEDS_TOP, False)[::-1]
    right = split(width - DEPTH, 0, DEPTH, height, LEDS_DER, True)
    if REVERSE_LEFT:
        left.reverse()
    if REVERSE_RIGHT:
        right.reverse()
    return right + top + left


AMBIENT_ZONES = ['right'] * LEDS_DER + ['top'] * LEDS_TOP + ['left'] * LEDS_IZQ


def list_monitors():
    """Lista todos los monitores disponibles"""
    with mss.MSS() as sct:
        monitors = []
        for i, mon in enumerate(sct.monitors):
            if i == 0:
                monitors.append({
                    'id': i,
                    'name': 'Todos los Monitores',
                    'width': mon['width'],
                    'height': mon['height'],
                    'left': mon['left'],
                    'top': mon['top']
                })
            else:
                monitors.append({
                    'id': i,
                    'name': f'Monitor {i}',
                    'width': mon['width'],
                    'height': mon['height'],
                    'left': mon['left'],
                    'top': mon['top']
                })
        return monitors

def get_audio_sources():
    """Lista las salidas de audio que se pueden capturar. La primera sigue a la
    salida predeterminada del sistema"""
    sources = [{'name': '@DEFAULT_MONITOR@', 'description': 'Salida predeterminada del sistema'}]
    try:
        # LC_ALL=C para que el prefijo sea siempre "Monitor of"
        result = subprocess.run(['pactl', '-f', 'json', 'list', 'sources'],
                                capture_output=True, text=True, timeout=5,
                                env={**os.environ, 'LC_ALL': 'C'})
        for source in json.loads(result.stdout):
            if source['name'].endswith('.monitor'):
                description = source.get('description')
                if description in (None, '(null)'):  # pactl omite los textos con acentos
                    props = source.get('properties', {})
                    description = (props.get('node.nick') or props.get('device.product.name')
                                   or source['name'])
                sources.append({
                    'name': source['name'],
                    'description': description.removeprefix('Monitor of ')
                })
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        print(f"No se pudieron listar las fuentes de audio: {e}", file=sys.stderr)
    return sources


def run_mode(controller, args):
    """Ejecuta el modo pedido hasta que se detenga"""
    if args.mode == 'static':
        controller.static_color()

    elif args.mode.startswith('audio_'):
        controller.audio_effect(args.mode, args.audio_source)

    elif args.mode == 'ambient':
        if args.area_width > 0 and args.area_height > 0:
            monitor_config = {
                'left': args.area_left,
                'top': args.area_top,
                'width': args.area_width,
                'height': args.area_height
            }
        else:
            with mss.MSS() as sct:
                monitor_config = sct.monitors[args.monitor]
        controller.overlay_wanted = args.overlay
        controller.ambient_mode(monitor_config)

    # 'off' no hace nada más: disconnect() apaga las luces


# ==================== MAIN ====================

def main():
    parser = argparse.ArgumentParser(description='Skydimo Controller')
    parser.add_argument('--list-ports', action='store_true', help='Listar puertos USB')
    parser.add_argument('--find-port', action='store_true', help='Buscar las luces y mostrar su puerto y modelo')
    parser.add_argument('--list-monitors', action='store_true', help='Listar monitores')
    parser.add_argument('--list-audio', action='store_true', help='Listar fuentes de audio')

    parser.add_argument('--port', type=str, help='Puerto USB (por defecto, se busca)')
    parser.add_argument('--brightness', type=float, default=1.0, help='Brillo (0.1-1.0)')

    parser.add_argument('--mode', type=str, choices=[
        'static', 'off', *EFFECTS, 'ambient'
    ], help='Modo de operación')

    # Parámetros para color estático
    parser.add_argument('--color-r', type=int, default=255, help='Rojo (0-255)')
    parser.add_argument('--color-g', type=int, default=0, help='Verde (0-255)')
    parser.add_argument('--color-b', type=int, default=0, help='Azul (0-255)')

    # Parámetros para audio
    parser.add_argument('--audio-source', type=str, default='@DEFAULT_MONITOR@', help='Fuente de audio')

    # Parámetros para ambient
    parser.add_argument('--monitor', type=int, default=1, help='ID del monitor')
    parser.add_argument('--area-left', type=int, default=0)
    parser.add_argument('--area-top', type=int, default=0)
    parser.add_argument('--area-width', type=int, default=0)
    parser.add_argument('--area-height', type=int, default=0)

    parser.add_argument('--overlay', action='store_true',
                        help='Ambient: mostrar en pantalla de dónde sale cada color')
    parser.add_argument('--stdin-control', action='store_true',
                        help='Recibir cambios de brillo y color por stdin')

    args = parser.parse_args()

    # Comandos de listado
    if args.list_ports:
        ports = list_usb_ports()
        print(json.dumps(ports, indent=2))
        return

    if args.find_port:
        print(json.dumps(find_port(), indent=2))
        return

    if args.list_monitors:
        monitors = list_monitors()
        print(json.dumps(monitors, indent=2))
        return

    if args.list_audio:
        sources = get_audio_sources()
        print(json.dumps(sources, indent=2))
        return

    if not args.mode:
        parser.error('falta --mode')

    # Verificar puerto
    if not args.port:
        found = find_port()
        if not found:
            print("ERROR: No se encontraron las luces Skydimo", file=sys.stderr)
            sys.exit(1)
        args.port = found['device']

    controller = SkydimoCont(args.port, args.brightness)
    controller.set_color(args.color_r, args.color_g, args.color_b)
    controller.handle_signals()

    exit_code = 1
    try:
        if controller.connect():
            if args.stdin_control:
                controller.listen_commands()
            run_mode(controller, args)
            exit_code = 0
    except KeyboardInterrupt:
        exit_code = 0
    except PortLostError as e:
        print(f"ERROR: Se perdió la conexión con las luces: {e}", file=sys.stderr)
        exit_code = EXIT_PORT_LOST
    except AudioLostError as e:
        print(f"ERROR: {e}", file=sys.stderr)
    finally:
        controller.stopping = True
        # Otra señal a mitad del apagado cortaría el envío (tcdrain no se reintenta)
        signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT, signal.SIGUSR1})
        turned_off = controller.disconnect()

    # 0 garantiza que las luces quedaron apagadas (o que se pidió dejarlas)
    if exit_code == 0 and not turned_off and not controller.keep_lights:
        exit_code = 1
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
