"""Pruebas del modo ambient: cada LED toma el color de su zona, y la superposición
lo muestra sin tapar lo que se captura"""
import os
import sys
import types
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import skydimo_controller as ctl
from ambient_overlay import layout

SIZES = ((2560, 1440), (1920, 1080), (800, 600))


def fake_capture(image):
    """Imita a mss: devuelve la imagen en formato BGRA"""
    height, width, _ = image.shape
    bgra = np.dstack([image[..., ::-1], np.zeros((height, width), np.uint8)])
    return types.SimpleNamespace(grab=lambda monitor: types.SimpleNamespace(
        size=(width, height), bgra=bgra.tobytes()))


def overlaps(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


class AmbientTest(unittest.TestCase):
    def test_cada_led_toma_el_color_de_su_zona(self):
        for width, height in SIZES:
            cells = ctl.ambient_cells(width, height)
            self.assertEqual(len(cells), ctl.TOTAL_LEDS)
            controller = ctl.SkydimoCont('x')
            area = {'left': 0, 'top': 0, 'width': width, 'height': height}
            for led, (x, y, w, h) in enumerate(cells):
                with self.subTest(size=(width, height), led=led):
                    image = np.zeros((height, width, 3), np.uint8)
                    image[y + h // 4:y + 3 * h // 4, x + w // 4:x + 3 * w // 4] = 255
                    colors = controller._capture_and_process(
                        fake_capture(image), area, [(0, 0, 0)] * ctl.TOTAL_LEDS)
                    brightness = [sum(c) for c in colors]
                    self.assertEqual(int(np.argmax(brightness)), led)

    def test_orden_fisico_de_la_tira(self):
        cells = ctl.ambient_cells(2560, 1440)
        right, left = cells[:17], cells[-17:]
        self.assertGreater(right[0][1], right[-1][1])   # la derecha sube
        self.assertGreater(cells[17][0], cells[47][0])  # arriba, de derecha a izquierda
        self.assertLess(left[0][1], left[-1][1])        # la izquierda baja

    def test_las_muestras_no_tapan_lo_que_se_captura(self):
        for width, height in SIZES:
            cells = ctl.ambient_cells(width, height)
            bands = [(0, 0, ctl.DEPTH, height), (0, 0, width, ctl.DEPTH),
                     (width - ctl.DEPTH, 0, ctl.DEPTH, height)]
            swatches = layout(width, height, cells, ctl.AMBIENT_ZONES, ctl.DEPTH)
            for i, swatch in enumerate(swatches):
                with self.subTest(size=(width, height), led=i):
                    self.assertFalse(any(overlaps(swatch, band) for band in bands))
                    self.assertTrue(0 <= swatch[0] and swatch[0] + swatch[2] <= width)
                    self.assertTrue(0 <= swatch[1] and swatch[1] + swatch[3] <= height)
                    for other in swatches[:i]:
                        self.assertFalse(overlaps(swatch, other))


if __name__ == '__main__':
    unittest.main()
