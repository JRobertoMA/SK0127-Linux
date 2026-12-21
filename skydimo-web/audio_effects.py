"""Efectos de audio. Cada uno recibe el análisis y devuelve el color (0-255) de
los 65 LEDs. El movimiento avanza con el tiempo o el pulso, nunca con el volumen
de un solo bloque, para que se vea fluido y siga la música.
"""
import math
import random

import numpy as np

from audio_analysis import DT, smoothing

SIDE, TOP = 17, 31
TOTAL_LEDS = 2 * SIDE + TOP

# Orden de los LEDs laterales. True: la tira sube por la derecha, cruza por arriba
# y baja por la izquierda. Comprobado con las luces (el VU Meter sube desde abajo).
CONTINUOUS_STRIP = True

# PATH[i]: LED que ocupa la posición i yendo de abajo a la derecha a abajo a la izquierda
PATH = np.arange(TOTAL_LEDS)
if not CONTINUOUS_STRIP:
    PATH[:SIDE] = PATH[:SIDE][::-1]
    PATH[-SIDE:] = PATH[-SIDE:][::-1]

# Distancia al centro superior: 0 arriba en el centro, 1 en los extremos de abajo
DISTANCE = abs(np.arange(TOTAL_LEDS) - TOTAL_LEDS // 2) / (TOTAL_LEDS // 2)
HEIGHT = 1 - DISTANCE

GOLDEN = 0.618034  # salto de tono que da colores siempre distintos


def hsv(hue, saturation, value):
    """Convierte tonos (0-1, dan la vuelta) a RGB 0-1. Admite escalares o arrays"""
    hue, saturation, value = np.broadcast_arrays(hue, saturation, value)
    offsets = np.array([0, 2 / 3, 1 / 3])
    ramp = np.clip(np.abs((hue[..., None] + offsets) % 1 * 6 - 3) - 1, 0, 1)
    return value[..., None] * (1 - saturation[..., None] * (1 - ramp))


def ease(x):
    """Transición suave entre 0 y 1"""
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Effect:
    name = ''

    def __init__(self, get_color):
        self.get_color = get_color  # color elegido en la web; puede cambiar en marcha
        self.hue = random.random()

    def frame(self, audio):
        colors = np.empty((TOTAL_LEDS, 3))
        colors[PATH] = np.clip(np.broadcast_to(self.render(audio), (TOTAL_LEDS, 3)), 0, 1)
        return (colors * 255).astype(int).tolist()

    def render(self, audio):
        raise NotImplementedError


class VUMeter(Effect):
    """Sube por ambos lados hasta el centro, con un punto que marca el máximo.
    La altura usa el rango de volumen de los últimos segundos: la música actual
    apenas varía, y comparada con el máximo dejaría la barra siempre a media altura"""
    name = 'VU Meter'
    level = 0.0
    top = 0.0

    def __init__(self, get_color):
        super().__init__(get_color)
        self.history = np.zeros(int(3 / DT))

    def render(self, audio):
        self.history = np.append(self.history[1:], audio.loudness)
        low, high = np.percentile(self.history, [10, 90])
        span = max(high - low, 0.05)
        target = 0.0 if audio.silent else float(np.clip((audio.loudness - low) / span, 0, 1)) * 0.9 + 0.1
        self.level += (target - self.level) * smoothing(0.04 if target > self.level else 0.25)
        self.top = max(self.level, self.top - 0.35 * DT)

        edge = 1 / (TOTAL_LEDS // 2)
        lit = np.clip((self.level - HEIGHT) / edge + 1, 0, 1) * (self.level > 0.01)
        hue = np.interp(HEIGHT, [0, 0.45, 0.75, 1], [1 / 3, 1 / 3, 1 / 7, 0])
        marker = np.clip(1 - abs(HEIGHT - self.top) / edge, 0, 1) * (self.top > 0.03)
        return np.maximum(hsv(hue, 1.0, lit * (0.7 + 0.3 * audio.pulse)), marker[:, None] * 0.8)


class Visualizer(Effect):
    """Espectro simétrico: graves abajo y agudos arriba"""
    name = 'Visualizer'

    def render(self, audio):
        self.hue += 0.02 * DT
        bands = np.linspace(0, 1, len(audio.spectrum))
        value = np.interp(HEIGHT, bands, audio.spectrum) ** 1.3
        return hsv(self.hue + HEIGHT * 0.7, 1.0, value * (0.8 + 0.2 * audio.pulse))


class Party(Effect):
    """Cambia de color en cada pulso, alternando franjas"""
    name = 'Party'
    mix = 1.0
    divisions = 4

    def __init__(self, get_color):
        super().__init__(get_color)
        self.old = self.new = self.pattern(0)

    def pattern(self, beat):
        stripes = (np.arange(TOTAL_LEDS) * self.divisions // TOTAL_LEDS + beat) % 2
        return hsv(self.hue + stripes * 0.33, 1.0, 1.0)

    def render(self, audio):
        if audio.beat:
            self.old = self.old + (self.new - self.old) * ease(self.mix)
            if audio.beats % 4 == 0:  # color nuevo en cada compás
                self.hue += GOLDEN
            if audio.beats % 16 == 0:
                self.divisions = random.choice([2, 4, 6, 8])
            self.new = self.pattern(audio.beats)
            self.mix = 0.0
        self.mix += DT / 0.18
        colors = self.old + (self.new - self.old) * ease(self.mix)
        return colors * min(1.0, 0.15 + 0.35 * audio.level + 0.6 * audio.pulse * (not audio.silent))


class Star(Effect):
    """Destello desde el centro superior que se abre con los graves"""
    name = 'Star'
    reach = 0.0

    def render(self, audio):
        target = min(1.0, 0.75 * audio.bass + 0.45 * audio.pulse * audio.level)
        self.reach += (target - self.reach) * smoothing(0.05 if target > self.reach else 0.3)
        self.hue += 0.03 * DT
        value = ease((self.reach * 1.3 - DISTANCE) / 0.35)
        whiteness = np.clip(1 - DISTANCE / 0.25, 0, 1) * audio.pulse * 0.5
        return hsv(self.hue + DISTANCE * 0.2, 1 - whiteness, value)


class Sync(Effect):
    """Un cometa del color de la nota dominante: salta un tramo en cada pulso,
    deja estela y cruza la tira de punta a punta en cada compás de cuatro"""
    name = 'Sync'
    steps = 0
    position = 0.0

    def __init__(self, get_color):
        super().__init__(get_color)
        self.colors = np.zeros((TOTAL_LEDS, 3))

    def render(self, audio):
        weights = audio.spectrum ** 4
        if weights.sum() > 1e-6:
            dominant = float(weights @ np.linspace(0, 1, len(weights)) / weights.sum())
            self.hue += (dominant * 0.85 - self.hue) * smoothing(0.6)
        if audio.beat:
            self.steps += 1
        # Va y vuelve: 0 → 1 en cuatro pulsos y 1 → 0 en los cuatro siguientes
        target = 1 - abs(self.steps / 4 % 2 - 1)
        self.position += (target - self.position) * smoothing(0.09)

        self.colors *= math.exp(-DT / 0.3)  # la estela se apaga
        if not audio.silent:
            head = np.exp(-((np.arange(TOTAL_LEDS) - self.position * (TOTAL_LEDS - 1)) / 2.5) ** 2)
            value = 0.55 + 0.45 * audio.pulse
            self.colors = np.maximum(self.colors, hsv(self.hue, 1 - 0.4 * head * audio.pulse, head * value))
        return self.colors


class Sine(Effect):
    """Onda que avanza un paso en cada pulso y se queda quieta entre pulsos"""
    name = 'Sine'
    offset = 0.0
    target = 0.0

    def render(self, audio):
        if audio.beat:
            self.target += 0.25  # un cuarto de onda por pulso: vuelve a su sitio cada compás
        if audio.silent:
            self.target += 0.05 * DT
        self.offset += (self.target - self.offset) * smoothing(0.07)
        self.hue += 0.02 * DT
        wave = (1 + np.sin(2 * math.pi * (np.linspace(0, 2, TOTAL_LEDS) - self.offset))) / 2
        strength = 0.0 if audio.silent else min(1.0, 0.35 + 0.3 * audio.level + 0.5 * audio.pulse)
        return hsv(self.hue + 0.15 * wave, 1.0, wave ** 2 * strength)


class Bubbles(Effect):
    """Una burbuja por pulso, alternando lado: aparece con un destello, crece y se
    apaga antes del pulso siguiente. En el primero de cada compás salen dos"""
    name = 'Bubbles'

    def __init__(self, get_color):
        super().__init__(get_color)
        self.bubbles = []  # [centro, tono, tamaño, edad]

    def render(self, audio):
        if audio.beat and not audio.silent:
            count = 2 if audio.beats % 4 == 0 else 1
            for k in range(count):
                half = (audio.beats + k) % 2  # izquierda y derecha por turnos
                center = (half + random.uniform(0.2, 0.8)) * TOTAL_LEDS / 2
                self.hue += GOLDEN
                self.bubbles.append([center, self.hue, 5 + 7 * audio.level, 0.0])

        colors = np.zeros((TOTAL_LEDS, 3))
        life = 1.3 * audio.period
        for bubble in self.bubbles:
            center, hue, size, age = bubble
            radius = 1 + size * ease(age * 2.5)
            shape = ease((radius - abs(np.arange(TOTAL_LEDS) - center)) / 1.5)
            flash = max(0.0, 1 - age * 5)  # blanca al nacer
            colors = np.maximum(colors, hsv(hue, 1 - 0.7 * flash, shape * (1 - age) ** 2))
            bubble[3] += DT / life
        self.bubbles = [b for b in self.bubbles if b[3] < 1]
        return colors


class Circles(Effect):
    """Cada pulso lanza un anillo del centro hacia los extremos"""
    name = 'Circles'

    def __init__(self, get_color):
        super().__init__(get_color)
        self.rings = []  # [tono, fuerza, posición]

    def render(self, audio):
        if audio.beat and not audio.silent:
            self.hue += 0.08
            self.rings.append([self.hue, 0.5 + 0.5 * audio.level, 0.0])

        colors = hsv(self.hue + 0.5, 1.0, 0.12 * audio.level * np.ones(TOTAL_LEDS))
        for ring in self.rings:
            hue, strength, position = ring
            shape = np.exp(-((DISTANCE - position) / 0.11) ** 2)
            colors = np.maximum(colors, hsv(hue, 1.0, shape * strength * (1 - 0.6 * min(1, position))))
            ring[2] += DT / (2 * audio.period)  # cruza en dos pulsos
        self.rings = [r for r in self.rings if r[2] < 1.25]
        return colors


class Pulse(Effect):
    """El color elegido late con el pulso de la música"""
    name = 'Pulse'
    value = 0.0

    def render(self, audio):
        target = 0.1 if audio.silent else min(1.0, 0.12 + 0.25 * audio.bass + 0.7 * audio.pulse)
        self.value += (target - self.value) * smoothing(0.04 if target > self.value else 0.12)
        return np.array(self.get_color()) / 255 * self.value


EFFECTS = {
    'audio_vu': VUMeter,
    'audio_visualizer': Visualizer,
    'audio_party': Party,
    'audio_star': Star,
    'audio_sync': Sync,
    'audio_sine': Sine,
    'audio_bubbles': Bubbles,
    'audio_circles': Circles,
    'audio_pulse': Pulse,
}
