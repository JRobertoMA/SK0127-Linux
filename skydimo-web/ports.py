"""
Detección del puerto de las luces Skydimo.

El CH340 de las luces tiene el mismo VID/PID que el de los LED del mini PC
(AceMagic S1) y ninguno trae número de serie, así que se distinguen por:
  1. la conexión física (/dev/serial/by-path), que no cambia al reiniciar;
  2. la respuesta del controlador a la consulta "Moni-A" ("SK0127,...").

Los puertos de "excluded_ports" (config.json) nunca se listan ni se abren.
"""
import glob
import json
import os
import sys
import time

import serial
import serial.tools.list_ports

BAUD_RATE = 115200
SKYDIMO_VID = 0x1a86
SKYDIMO_PID = 0x7523
MODEL_QUERY = b'Moni-A'

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')
BY_PATH_DIR = '/dev/serial/by-path'


def load_config(path=CONFIG_PATH):
    """Lee config.json. Si existe pero está mal escrito, falla: seguir sin
    las exclusiones podría enviar datos al adaptador equivocado."""
    try:
        with open(path, encoding='utf-8') as f:
            config = json.load(f)
    except FileNotFoundError:
        config = {}
    return {
        'preferred_port': config.get('preferred_port'),
        'excluded_ports': config.get('excluded_ports', []),
    }


def is_excluded(device, config):
    """True si el puerto, por cualquiera de sus nombres, está excluido"""
    real = os.path.realpath(device)
    return any(os.path.realpath(p) == real for p in config['excluded_ports'])


def stable_path(tty):
    """Ruta por conexión física de un /dev/ttyUSB*, o el propio tty si no tiene"""
    links = [link for link in sorted(glob.glob(f'{BY_PATH_DIR}/*'))
             if os.path.realpath(link) == os.path.realpath(tty)]
    # udev crea dos alias por puerto (usb- y usbv2-); se prefiere el clásico
    links.sort(key=lambda link: '-usbv' in link)
    return links[0] if links else tty


def list_usb_ports(config=None):
    """Lista los puertos serie USB utilizables, sin abrirlos"""
    config = config or load_config()
    ids = {p.device: (p.vid, p.pid) for p in serial.tools.list_ports.comports()}
    ports = []
    for tty in sorted(glob.glob('/dev/ttyUSB*') + glob.glob('/dev/ttyACM*')):
        if is_excluded(tty, config):
            continue
        vid, pid = ids.get(tty, (None, None))
        is_ch340 = (vid, pid) == (SKYDIMO_VID, SKYDIMO_PID)
        ports.append({
            'device': stable_path(tty),
            'tty': tty,
            'description': 'CH340' if is_ch340 else 'USB Serial',
            'vid': vid,
            'pid': pid,
        })
    return ports


def query_model(device, tries=3):
    """Pregunta el modelo al controlador. Devuelve 'SK0127' o None"""
    try:
        with serial.Serial(device, BAUD_RATE, timeout=0.4, write_timeout=1,
                           exclusive=True) as ser:
            for _ in range(tries):
                ser.reset_input_buffer()
                ser.write(MODEL_QUERY)
                model = ser.read_until(b'\n', 64).split(b',')[0].strip()
                if model[:2].upper() == b'SK':
                    return model.decode('ascii', 'replace').upper()
                time.sleep(0.1)
    except (OSError, serial.SerialException) as e:
        print(f"No se pudo consultar {device}: {e}", file=sys.stderr)
    return None


def find_port(config=None):
    """Busca las luces: primero el puerto preferido y luego los demás CH340"""
    config = config or load_config()
    candidates = [p for p in list_usb_ports(config)
                  if (p['vid'], p['pid']) == (SKYDIMO_VID, SKYDIMO_PID)]
    if config['preferred_port']:
        preferred = os.path.realpath(config['preferred_port'])
        candidates.sort(key=lambda p: os.path.realpath(p['tty']) != preferred)
    for port in candidates:
        model = query_model(port['device'])
        if model:
            return {**port, 'model': model}
    return None
