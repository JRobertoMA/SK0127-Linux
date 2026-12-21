#!/usr/bin/env python3
"""
Skydimo Controller - Script unificado para control de luces LED
Controlado completamente por parámetros, sin interacción por consola
"""
import serial
import time
import numpy as np
import subprocess
import colorsys
import math
import sys
import argparse
import json
import mss
from PIL import Image, ImageEnhance
import random

from ports import BAUD_RATE, find_port, is_excluded, list_usb_ports, load_config

# --- CONFIGURACIÓN DEL HARDWARE ---
TOTAL_LEDS = 65

# Distribución de LEDs
LEDS_IZQ = 17
LEDS_TOP = 31
LEDS_DER = 17

# --- CONFIGURACIÓN DE AUDIO ---
CHUNK = 1024
RATE = 44100
FREQ_BASS = (20, 250)
FREQ_MID = (250, 2000)
FREQ_TREBLE = (2000, 8000)

# --- CONFIGURACIÓN DE AMBIENT ---
DEPTH = 150
SATURATION = 1.5
SMOOTHING = 0.4
REVERSE_LEFT = True
REVERSE_RIGHT = False

class PortLostError(Exception):
    """El puerto dejó de responder (por ejemplo, luces desconectadas)"""


class SkydimoCont:
    """Controlador principal de luces Skydimo"""

    def __init__(self, port, brightness=1.0):
        self.port = port
        self.brightness = brightness
        self.ser = None
        self.running = False
        self.parec_process = None
        self.current_color = (255, 0, 0)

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
        """Desconectar y limpiar"""
        self.running = False

        if self.parec_process:
            self.parec_process.terminate()
            try:
                self.parec_process.wait(timeout=2)
            except:
                pass

        if self.ser and self.ser.is_open:
            try:
                self.send_colors([(0, 0, 0)] * TOTAL_LEDS)
                time.sleep(0.1)
            except PortLostError:
                pass
            self.ser.close()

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

    def static_color(self, r, g, b):
        """Color estático - mantiene el color activo"""
        colors = [(r, g, b)] * TOTAL_LEDS
        self.send_colors(colors)
        print(f"✓ Color estático aplicado: RGB({r},{g},{b})", file=sys.stderr)
        print("⏳ Manteniendo color activo (presiona Ctrl+C para detener)...", file=sys.stderr)
        sys.stderr.flush()

        # Mantener el color activo hasta que se detenga
        try:
            counter = 0
            while True:
                time.sleep(5)
                counter += 1
                if counter % 12 == 0:  # Cada minuto
                    print(f"⏱️ Color estático activo por {counter // 12} minuto(s)", file=sys.stderr)
                    sys.stderr.flush()
        except (KeyboardInterrupt, SystemExit) as e:
            print(f"✓ Modo estático detenido: {type(e).__name__}", file=sys.stderr)
            sys.stderr.flush()

    def turn_off(self):
        """Apagar luces"""
        self.send_colors([(0, 0, 0)] * TOTAL_LEDS)
        print("✓ Luces apagadas", file=sys.stderr)

    # ==================== EFECTOS DE AUDIO ====================

    def get_audio_level(self, data):
        """Calcula el nivel de audio"""
        volume = np.abs(data).mean()
        normalized = min(1.0, volume / 5000)
        return normalized

    def get_frequency_bands(self, data):
        """Analiza bandas de frecuencia"""
        fft = np.fft.rfft(data)
        fft_mag = np.abs(fft)
        freqs = np.fft.rfftfreq(len(data), 1/RATE)

        bass_mask = (freqs >= FREQ_BASS[0]) & (freqs < FREQ_BASS[1])
        mid_mask = (freqs >= FREQ_MID[0]) & (freqs < FREQ_MID[1])
        treble_mask = (freqs >= FREQ_TREBLE[0]) & (freqs < FREQ_TREBLE[1])

        bass = np.sum(fft_mag[bass_mask])
        mid = np.sum(fft_mag[mid_mask])
        treble = np.sum(fft_mag[treble_mask])

        total = bass + mid + treble
        if total > 0:
            bass = min(1.0, bass / (total * 0.4))
            mid = min(1.0, mid / (total * 0.4))
            treble = min(1.0, treble / (total * 0.4))

        return bass, mid, treble

    def get_spectrum(self, data, num_bands):
        """Obtiene espectro de frecuencias"""
        fft = np.fft.rfft(data)
        fft_mag = np.abs(fft)

        band_size = len(fft_mag) // num_bands
        spectrum = []

        for i in range(num_bands):
            start = i * band_size
            end = start + band_size
            band_avg = np.mean(fft_mag[start:end])
            spectrum.append(band_avg)

        max_val = max(spectrum) if max(spectrum) > 0 else 1
        normalized = [min(1.0, val / max_val) for val in spectrum]

        return normalized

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
            stderr=subprocess.DEVNULL,
            bufsize=CHUNK * 2
        )

    def audio_vu_meter(self, audio_source):
        """Efecto VU Meter"""
        print("✓ Efecto: VU Meter", file=sys.stderr)
        self._start_parec(audio_source)
        self.running = True

        try:
            while self.running:
                raw_data = self.parec_process.stdout.read(CHUNK * 2)
                if not raw_data or len(raw_data) < CHUNK * 2:
                    continue

                audio_data = np.frombuffer(raw_data, dtype=np.int16)
                level = self.get_audio_level(audio_data)
                num_leds_on = int(level * TOTAL_LEDS)

                colors = []
                for i in range(TOTAL_LEDS):
                    if i < num_leds_on:
                        ratio = i / TOTAL_LEDS
                        if ratio < 0.5:
                            colors.append((0, 255, 0))
                        elif ratio < 0.75:
                            colors.append((255, 255, 0))
                        else:
                            colors.append((255, 0, 0))
                    else:
                        colors.append((0, 0, 0))

                self.send_colors(colors)

        except KeyboardInterrupt:
            pass
        finally:
            if self.parec_process:
                self.parec_process.terminate()

    def audio_visualizer(self, audio_source):
        """Efecto Visualizer - Espectro"""
        print("✓ Efecto: Visualizer", file=sys.stderr)
        self._start_parec(audio_source)
        self.running = True

        try:
            while self.running:
                raw_data = self.parec_process.stdout.read(CHUNK * 2)
                if not raw_data or len(raw_data) < CHUNK * 2:
                    continue

                audio_data = np.frombuffer(raw_data, dtype=np.int16)
                spectrum = self.get_spectrum(audio_data, TOTAL_LEDS)

                colors = []
                for i, level in enumerate(spectrum):
                    hue = i / TOTAL_LEDS
                    r, g, b = colorsys.hsv_to_rgb(hue, 1.0, level)
                    colors.append((int(r * 255), int(g * 255), int(b * 255)))

                self.send_colors(colors)

        except KeyboardInterrupt:
            pass
        finally:
            if self.parec_process:
                self.parec_process.terminate()

    def audio_party(self, audio_source):
        """Efecto Party - Colores aleatorios con beats"""
        print("✓ Efecto: Party", file=sys.stderr)
        self._start_parec(audio_source)
        self.running = True
        current_color = (255, 0, 0)
        last_beat_time = time.time()

        try:
            while self.running:
                raw_data = self.parec_process.stdout.read(CHUNK * 2)
                if not raw_data or len(raw_data) < CHUNK * 2:
                    continue

                audio_data = np.frombuffer(raw_data, dtype=np.int16)
                level = self.get_audio_level(audio_data)

                if level > 0.6 and (time.time() - last_beat_time) > 0.3:
                    current_color = (
                        random.randint(0, 255),
                        random.randint(0, 255),
                        random.randint(0, 255)
                    )
                    last_beat_time = time.time()

                brightness_factor = 0.3 + (level * 0.7)
                colors = [(
                    int(current_color[0] * brightness_factor),
                    int(current_color[1] * brightness_factor),
                    int(current_color[2] * brightness_factor)
                )] * TOTAL_LEDS

                self.send_colors(colors)

        except KeyboardInterrupt:
            pass
        finally:
            if self.parec_process:
                self.parec_process.terminate()

    def audio_star(self, audio_source):
        """Efecto Star - Estrella desde el centro"""
        print("✓ Efecto: Star", file=sys.stderr)
        self._start_parec(audio_source)
        self.running = True

        try:
            while self.running:
                raw_data = self.parec_process.stdout.read(CHUNK * 2)
                if not raw_data or len(raw_data) < CHUNK * 2:
                    continue

                audio_data = np.frombuffer(raw_data, dtype=np.int16)
                level = self.get_audio_level(audio_data)

                colors = []
                center = TOTAL_LEDS // 2

                for i in range(TOTAL_LEDS):
                    distance = abs(i - center) / center
                    brightness = max(0, level - distance)
                    colors.append((
                        int(255 * brightness),
                        int(200 * brightness),
                        int(50 * brightness)
                    ))

                self.send_colors(colors)

        except KeyboardInterrupt:
            pass
        finally:
            if self.parec_process:
                self.parec_process.terminate()

    def audio_sync(self, audio_source):
        """Efecto Sync - RGB por bandas"""
        print("✓ Efecto: Sync", file=sys.stderr)
        self._start_parec(audio_source)
        self.running = True

        try:
            while self.running:
                raw_data = self.parec_process.stdout.read(CHUNK * 2)
                if not raw_data or len(raw_data) < CHUNK * 2:
                    continue

                audio_data = np.frombuffer(raw_data, dtype=np.int16)
                bass, mid, treble = self.get_frequency_bands(audio_data)

                colors = [(int(bass * 255), int(mid * 255), int(treble * 255))] * TOTAL_LEDS
                self.send_colors(colors)

        except KeyboardInterrupt:
            pass
        finally:
            if self.parec_process:
                self.parec_process.terminate()

    def audio_sine(self, audio_source):
        """Efecto Sine - Onda sinusoidal"""
        print("✓ Efecto: Sine", file=sys.stderr)
        self._start_parec(audio_source)
        self.running = True
        offset = 0

        try:
            while self.running:
                raw_data = self.parec_process.stdout.read(CHUNK * 2)
                if not raw_data or len(raw_data) < CHUNK * 2:
                    continue

                audio_data = np.frombuffer(raw_data, dtype=np.int16)
                level = self.get_audio_level(audio_data)

                colors = []
                for i in range(TOTAL_LEDS):
                    position = (i + offset) / TOTAL_LEDS * 2 * math.pi
                    sine_value = (math.sin(position) + 1) / 2
                    brightness = sine_value * level
                    colors.append((
                        int(50 * brightness),
                        int(200 * brightness),
                        int(255 * brightness)
                    ))

                self.send_colors(colors)
                offset += level * 5

        except KeyboardInterrupt:
            pass
        finally:
            if self.parec_process:
                self.parec_process.terminate()

    def audio_bubbles(self, audio_source):
        """Efecto Bubbles - Burbujas con ritmo"""
        print("✓ Efecto: Bubbles", file=sys.stderr)
        self._start_parec(audio_source)
        self.running = True
        bubbles = []

        try:
            while self.running:
                raw_data = self.parec_process.stdout.read(CHUNK * 2)
                if not raw_data or len(raw_data) < CHUNK * 2:
                    continue

                audio_data = np.frombuffer(raw_data, dtype=np.int16)
                level = self.get_audio_level(audio_data)

                if level > 0.5 and random.random() < level:
                    bubble_pos = random.randint(0, TOTAL_LEDS - 1)
                    bubble_color = (
                        random.randint(100, 255),
                        random.randint(100, 255),
                        random.randint(100, 255)
                    )
                    bubbles.append([bubble_pos, bubble_color, 1.0])

                colors = [(0, 0, 0)] * TOTAL_LEDS
                new_bubbles = []

                for bubble in bubbles:
                    pos, color, life = bubble
                    life -= 0.02

                    if life > 0:
                        if 0 <= pos < TOTAL_LEDS:
                            colors[pos] = (
                                int(color[0] * life),
                                int(color[1] * life),
                                int(color[2] * life)
                            )
                        new_bubbles.append([pos, color, life])

                bubbles = new_bubbles
                self.send_colors(colors)

        except KeyboardInterrupt:
            pass
        finally:
            if self.parec_process:
                self.parec_process.terminate()

    def audio_circles(self, audio_source):
        """Efecto Circles - Círculos concéntricos"""
        print("✓ Efecto: Circles", file=sys.stderr)
        self._start_parec(audio_source)
        self.running = True
        phase = 0

        try:
            while self.running:
                raw_data = self.parec_process.stdout.read(CHUNK * 2)
                if not raw_data or len(raw_data) < CHUNK * 2:
                    continue

                audio_data = np.frombuffer(raw_data, dtype=np.int16)
                level = self.get_audio_level(audio_data)

                colors = []
                center = TOTAL_LEDS // 2

                for i in range(TOTAL_LEDS):
                    distance = abs(i - center)
                    wave = math.sin((distance - phase) * 0.3)
                    brightness = max(0, wave * level)
                    colors.append((
                        int(255 * brightness),
                        int(50 * brightness),
                        int(200 * brightness)
                    ))

                self.send_colors(colors)
                phase += level * 2

        except KeyboardInterrupt:
            pass
        finally:
            if self.parec_process:
                self.parec_process.terminate()

    def audio_pulse(self, audio_source, color_r=255, color_g=0, color_b=0):
        """Efecto Pulse - Color que pulsa con bajos"""
        print(f"✓ Efecto: Pulse RGB({color_r},{color_g},{color_b})", file=sys.stderr)
        self._start_parec(audio_source)
        self.running = True
        base_color = (color_r, color_g, color_b)
        smooth_intensity = 0.0

        try:
            while self.running:
                raw_data = self.parec_process.stdout.read(CHUNK * 2)
                if not raw_data or len(raw_data) < CHUNK * 2:
                    continue

                audio_data = np.frombuffer(raw_data, dtype=np.int16)
                bass, mid, treble = self.get_frequency_bands(audio_data)

                target_intensity = bass * 0.8 + mid * 0.2
                smooth_intensity = smooth_intensity * 0.7 + target_intensity * 0.3

                min_intensity = 0.1
                final_intensity = min_intensity + (smooth_intensity * (1.0 - min_intensity))

                colors = [(
                    int(base_color[0] * final_intensity),
                    int(base_color[1] * final_intensity),
                    int(base_color[2] * final_intensity)
                )] * TOTAL_LEDS

                self.send_colors(colors)

        except KeyboardInterrupt:
            pass
        finally:
            if self.parec_process:
                self.parec_process.terminate()

    # ==================== MODO AMBIENT ====================

    def ambient_mode(self, monitor_config):
        """Modo ambient - Sincronización con pantalla"""
        print(f"✓ Modo Ambient: {monitor_config}", file=sys.stderr)
        self.running = True

        try:
            with mss.mss() as sct:
                prev_colors = [(0, 0, 0)] * TOTAL_LEDS

                while self.running:
                    prev_colors = self._capture_and_process(sct, monitor_config, prev_colors)
                    self.send_colors(prev_colors)

        except KeyboardInterrupt:
            pass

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
        left_data = list(left_leds.getdata())
        if REVERSE_LEFT:
            left_data.reverse()

        # Zona superior
        top_crop = img.crop((0, 0, width, DEPTH))
        top_leds = top_crop.resize((LEDS_TOP, 1), resample=Image.Resampling.BOX)
        top_data = list(top_leds.getdata())
        top_data.reverse()

        # Zona derecha
        right_crop = img.crop((width - DEPTH, 0, width, height))
        right_leds = right_crop.resize((1, LEDS_DER), resample=Image.Resampling.BOX)
        right_data = list(right_leds.getdata())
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

def list_monitors():
    """Lista todos los monitores disponibles"""
    with mss.mss() as sct:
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
    """Lista fuentes de audio de PulseAudio"""
    try:
        result = subprocess.run(['pactl', 'list', 'sources', 'short'],
                              capture_output=True, text=True, timeout=5)
        sources = []
        for line in result.stdout.strip().split('\n'):
            if line:
                parts = line.split('\t')
                if len(parts) >= 2:
                    source_name = parts[1]
                    if '.monitor' in source_name:
                        sources.append({
                            'name': source_name,
                            'description': parts[1] if len(parts) > 1 else source_name
                        })
        return sources
    except:
        return []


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
        'static', 'off',
        'audio_vu', 'audio_visualizer', 'audio_party', 'audio_star',
        'audio_sync', 'audio_sine', 'audio_bubbles', 'audio_circles', 'audio_pulse',
        'ambient'
    ], help='Modo de operación')

    # Parámetros para color estático
    parser.add_argument('--color-r', type=int, default=255, help='Rojo (0-255)')
    parser.add_argument('--color-g', type=int, default=0, help='Verde (0-255)')
    parser.add_argument('--color-b', type=int, default=0, help='Azul (0-255)')

    # Parámetros para audio
    parser.add_argument('--audio-source', type=str, help='Fuente de audio')

    # Parámetros para ambient
    parser.add_argument('--monitor', type=int, default=1, help='ID del monitor')
    parser.add_argument('--area-left', type=int, default=0)
    parser.add_argument('--area-top', type=int, default=0)
    parser.add_argument('--area-width', type=int, default=0)
    parser.add_argument('--area-height', type=int, default=0)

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

    # Verificar puerto
    if not args.port:
        found = find_port()
        if not found:
            print("ERROR: No se encontraron las luces Skydimo", file=sys.stderr)
            sys.exit(1)
        args.port = found['device']

    # Crear controlador
    controller = SkydimoCont(args.port, args.brightness)

    if not controller.connect():
        sys.exit(1)

    try:
        if args.mode == 'static':
            controller.static_color(args.color_r, args.color_g, args.color_b)

        elif args.mode == 'off':
            controller.turn_off()

        elif args.mode.startswith('audio_'):
            if not args.audio_source:
                print("ERROR: --audio-source es requerido para efectos de audio", file=sys.stderr)
                sys.exit(1)

            effect_map = {
                'audio_vu': controller.audio_vu_meter,
                'audio_visualizer': controller.audio_visualizer,
                'audio_party': controller.audio_party,
                'audio_star': controller.audio_star,
                'audio_sync': controller.audio_sync,
                'audio_sine': controller.audio_sine,
                'audio_bubbles': controller.audio_bubbles,
                'audio_circles': controller.audio_circles,
            }

            if args.mode == 'audio_pulse':
                controller.audio_pulse(args.audio_source, args.color_r, args.color_g, args.color_b)
            else:
                effect_func = effect_map.get(args.mode)
                if effect_func:
                    effect_func(args.audio_source)

        elif args.mode == 'ambient':
            # Configurar monitor
            with mss.mss() as sct:
                monitors = sct.monitors

                if args.area_width > 0 and args.area_height > 0:
                    monitor_config = {
                        'left': args.area_left,
                        'top': args.area_top,
                        'width': args.area_width,
                        'height': args.area_height
                    }
                else:
                    monitor_config = monitors[args.monitor]

                controller.ambient_mode(monitor_config)

    except KeyboardInterrupt:
        print("\n✓ Detenido", file=sys.stderr)
    except PortLostError as e:
        print(f"ERROR: Se perdió la conexión con las luces: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        controller.disconnect()


if __name__ == "__main__":
    main()
