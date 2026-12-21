"""Superposición del modo ambient: marca en pantalla la zona de la que sale cada
LED y, junto a ella, el color calculado. Deja pasar los clics.

La lanza skydimo_controller.py con el Python del sistema, que trae GTK (el
entorno .venv no lo tiene). Lee por stdin líneas JSON: primero
{"area": {...}, "cells": [[x, y, w, h], ...], "zones": ["right", ...], "depth": n} y después
{"colors": [[r, g, b], ...]}. Termina cuando stdin se cierra.

Las muestras de color se dibujan por dentro, fuera de las franjas que se
capturan, para no alterar lo que se mide; en las franjas solo hay líneas finas.
"""
import json
import sys
import threading

SWATCH = 22   # tamaño máximo de cada muestra de color
GAP = 6       # separación entre la franja capturada y las muestras


def layout(width, height, cells, zones, depth):
    """Rectángulo de la muestra de cada LED: en un marco interior, a la altura (o
    anchura) de su zona, pero sin entrar en ninguna franja capturada"""
    inner_left = inner_top = depth + GAP
    inner_width = width - 2 * (depth + GAP)
    tops, sides = zones.count('top'), max(zones.count('left'), zones.count('right'))
    # Más pequeñas si no caben (pantallas o áreas chicas)
    size = min(SWATCH, inner_width / (tops + 2) - 2, (height - inner_top) / (sides + 1) - 2)
    size = max(size, 4)
    step_x = (inner_width - size) / (tops + 1)            # las esquinas quedan para los lados
    side_top = inner_top + size + GAP                     # debajo de la fila superior
    step_y = (height - side_top - size - GAP) / max(sides - 1, 1)

    swatches = []
    for (x, y, w, h), zone in zip(cells, zones):
        if zone == 'top':
            index = (x + w / 2) / width * tops            # 0 a la izquierda
            sx, sy = inner_left + step_x * (index + 0.5) + size / 2, inner_top
        else:
            index = (y + h / 2) / height * sides - 0.5    # 0 arriba
            sx = inner_left if zone == 'left' else width - depth - GAP - size
            sy = side_top + step_y * index
        swatches.append((sx, sy, size, size))
    return swatches


def draw(cr, width, height, cells, zones, depth, colors):
    """Dibuja la superposición en un contexto de cairo transparente"""
    import cairo
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0, 0, 0, 0)
    cr.paint()
    cr.set_operator(cairo.OPERATOR_OVER)

    cr.set_line_width(1)
    for x, y, w, h in cells:
        cr.set_source_rgba(1, 1, 1, 0.12)  # tenue: está dentro de lo que se captura
        cr.rectangle(x + 0.5, y + 0.5, w - 1, h - 1)
        cr.stroke()

    for (x, y, w, h), (sx, sy, sw, sh), color in zip(cells, layout(width, height, cells, zones, depth), colors):
        # Línea tenue que une la muestra con su zona
        cr.set_source_rgba(1, 1, 1, 0.25)
        cr.move_to(sx + sw / 2, sy + sh / 2)
        side = w < h and (x == 0 or x + w == width)
        cr.line_to((x + w - 1 if x == 0 else x) if side else sx + sw / 2,
                   sy + sh / 2 if side else y + h - 1)
        cr.stroke()
        cr.set_source_rgb(*(c / 255 for c in color))
        cr.rectangle(sx, sy, sw, sh)
        cr.fill_preserve()
        cr.set_source_rgba(0, 0, 0, 0.8)
        cr.stroke()

    cr.select_font_face('Sans')
    cr.set_font_size(16)
    text = 'Superposición de Ambient: cada cuadro muestra el color calculado de su zona'
    extents = cr.text_extents(text)
    x, y = (width - extents.width) / 2, depth + 3 * SWATCH + 30
    cr.set_source_rgba(0, 0, 0, 0.6)
    cr.rectangle(x - 10, y - extents.height - 8, extents.width + 20, extents.height + 16)
    cr.fill()
    cr.set_source_rgb(1, 1, 1)
    cr.move_to(x, y)
    cr.show_text(text)


def main():
    import cairo
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import GLib, Gtk

    setup = json.loads(sys.stdin.readline())
    area, cells, zones, depth = setup['area'], setup['cells'], setup['zones'], setup['depth']
    state = {'colors': [(0, 0, 0)] * len(cells)}

    window = Gtk.Window(type=Gtk.WindowType.POPUP)
    window.set_app_paintable(True)
    window.set_visual(window.get_screen().get_rgba_visual())
    window.move(area['left'], area['top'])
    window.resize(area['width'], area['height'])
    window.set_keep_above(True)
    window.set_accept_focus(False)

    def on_draw(widget, cr):
        draw(cr, area['width'], area['height'], cells, zones, depth, state['colors'])

    def on_realize(widget):
        widget.input_shape_combine_region(cairo.Region())  # los clics la atraviesan

    window.connect('draw', on_draw)
    window.connect('realize', on_realize)
    window.show_all()

    def receive(colors):
        state['colors'] = colors
        window.queue_draw()

    def listen():
        for line in sys.stdin:
            try:
                GLib.idle_add(receive, json.loads(line)['colors'])
            except (ValueError, KeyError):
                pass
        GLib.idle_add(Gtk.main_quit)

    threading.Thread(target=listen, daemon=True).start()
    Gtk.main()


if __name__ == '__main__':
    main()
