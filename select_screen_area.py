#!/usr/bin/env python3
"""
Herramienta para seleccionar área de pantalla visualmente
Usa scrot o gnome-screenshot para capturar y permite seleccionar el área
"""
import subprocess
import sys
import json
import tempfile
import os
from PIL import Image

def select_area_with_scrot():
    """Usa scrot para seleccionar área interactivamente"""
    try:
        # Crear archivo temporal
        temp_file = tempfile.mktemp(suffix='.png')

        # scrot con selección interactiva
        result = subprocess.run(
            ['scrot', '-s', '-f', temp_file],
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            return None

        # Leer la imagen para obtener dimensiones
        if os.path.exists(temp_file):
            img = Image.open(temp_file)
            width, height = img.size

            # scrot guarda en el nombre del archivo info sobre la geometría
            # Pero es más confiable usar xdotool o slop para obtener coordenadas

            # Limpieza
            os.remove(temp_file)

            # Por ahora retornamos solo dimensiones (necesitamos slop para coordenadas exactas)
            return {
                'width': width,
                'height': height,
                'left': 0,
                'top': 0
            }

    except FileNotFoundError:
        return None

def select_area_with_slop():
    """Usa slop para seleccionar área (más preciso)"""
    try:
        # slop retorna: x y width height
        result = subprocess.run(
            ['slop', '-f', '%x %y %w %h'],
            capture_output=True,
            text=True
        )

        if result.returncode == 0:
            x, y, w, h = result.stdout.strip().split()
            return {
                'left': int(float(x)),
                'top': int(float(y)),
                'width': int(float(w)),
                'height': int(float(h))
            }

    except FileNotFoundError:
        return None

def select_area_with_xdotool():
    """Fallback usando xdotool para obtener posición del mouse"""
    try:
        # Este es un método más manual pero funciona sin dependencias extra
        print("Haz clic en la esquina superior izquierda del área...", file=sys.stderr)

        # Esperar click
        subprocess.run(['xdotool', 'click', '1'], capture_output=True)

        # Obtener posición
        result = subprocess.run(
            ['xdotool', 'getmouselocation', '--shell'],
            capture_output=True,
            text=True
        )

        x1, y1 = 0, 0
        for line in result.stdout.split('\n'):
            if line.startswith('X='):
                x1 = int(line.split('=')[1])
            elif line.startswith('Y='):
                y1 = int(line.split('=')[1])

        print("Ahora haz clic en la esquina inferior derecha...", file=sys.stderr)

        subprocess.run(['xdotool', 'click', '1'], capture_output=True)

        result = subprocess.run(
            ['xdotool', 'getmouselocation', '--shell'],
            capture_output=True,
            text=True
        )

        x2, y2 = 0, 0
        for line in result.stdout.split('\n'):
            if line.startswith('X='):
                x2 = int(line.split('=')[1])
            elif line.startswith('Y='):
                y2 = int(line.split('=')[1])

        return {
            'left': min(x1, x2),
            'top': min(y1, y2),
            'width': abs(x2 - x1),
            'height': abs(y2 - y1)
        }

    except FileNotFoundError:
        return None

def main():
    """Intenta diferentes métodos para seleccionar el área"""

    print("⏳ Espera 3 segundos para cambiar de ventana/pestaña...", file=sys.stderr)
    import time
    time.sleep(3)
    print("✓ Ahora selecciona el área de la pantalla", file=sys.stderr)

    # Intentar con slop (más preciso)
    area = select_area_with_slop()

    if area:
        print("✓ Área seleccionada con slop", file=sys.stderr)
        print(json.dumps(area))
        return

    # Fallback a scrot
    area = select_area_with_scrot()

    if area:
        print("✓ Área seleccionada con scrot", file=sys.stderr)
        print(json.dumps(area))
        return

    # Último recurso: xdotool manual
    area = select_area_with_xdotool()

    if area:
        print("✓ Área seleccionada con xdotool", file=sys.stderr)
        print(json.dumps(area))
        return

    # No hay herramientas disponibles
    print("ERROR: No se encontró slop, scrot ni xdotool", file=sys.stderr)
    print("Instala una de estas herramientas:", file=sys.stderr)
    print("  sudo apt install slop", file=sys.stderr)
    print("  sudo apt install scrot", file=sys.stderr)
    sys.exit(1)

if __name__ == "__main__":
    main()
