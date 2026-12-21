"""Análisis de audio para los efectos: niveles suavizados y seguimiento del ritmo.

Los niveles suben rápido y bajan despacio, se ajustan solos al volumen de la
música y van de 0 a 1. El tempo se estima con los últimos segundos de audio y
mantiene un reloj de pulsos, que se corrige poco a poco con los golpes reales.
"""
import math

import numpy as np

RATE = 44100
CHUNK = 1024
DT = CHUNK / RATE        # segundos que representa cada bloque (~23 ms)

WINDOW = 2048            # muestras por análisis; más ventana, graves más precisos
NUM_BANDS = 32
FREQ_MIN, FREQ_MAX = 40, 12000
SILENCE_RMS = 25         # por debajo se considera silencio (escala de 16 bits)

ATTACK = 0.03            # segundos que tarda un nivel en subir
RELEASE = 0.35           # y en bajar
GAIN_MEMORY = 8.0        # segundos que se recuerda el máximo para ajustar el volumen

HISTORY = 6.0            # segundos de música para estimar el tempo
MIN_HISTORY = 4.0        # y los que hacen falta para la primera estimación
BPM_MIN, BPM_MAX = 70, 160
MIN_BEAT_GAP = 0.3       # nunca más de unos 3 pulsos por segundo
MIN_ONSET = 0.15         # subida de energía mínima para considerarla un golpe
LOCK_ON, LOCK_OFF = 0.35, 0.2  # confianza para fiarse del tempo y para dejar de hacerlo


def smoothing(seconds, dt=DT):
    """Fracción que avanza en cada bloque un suavizado de esa duración"""
    return 1 - math.exp(-dt / seconds)


class AudioAnalyzer:
    def __init__(self):
        self.samples = np.zeros(WINDOW)
        self.window = np.hanning(WINDOW)
        freqs = np.fft.rfftfreq(WINDOW, 1 / RATE)
        edges = np.geomspace(FREQ_MIN, FREQ_MAX, NUM_BANDS + 1)
        self.weights = np.zeros((NUM_BANDS, len(freqs)))
        for i in range(NUM_BANDS):
            inside = (freqs >= edges[i]) & (freqs < edges[i + 1])
            if not inside.any():  # las bandas graves son más estrechas que un punto de la FFT
                inside[np.argmin(abs(freqs - (edges[i] + edges[i + 1]) / 2))] = True
            self.weights[i] = inside / inside.sum()
        centers = np.sqrt(edges[:-1] * edges[1:])
        self.tilt = np.sqrt(centers / centers[0])  # los agudos llevan menos energía
        self.groups = [centers < 200, (centers >= 200) & (centers < 2000), centers >= 2000]
        self.flux_weights = np.where(centers < 200, 3.0, 1.0)

        self.peak = 0.0
        self.band_peaks = np.zeros(NUM_BANDS)
        self.rms_peak = 1.0
        self.loudness = 0.0      # volumen instantáneo, sin suavizar
        self.previous = np.zeros(NUM_BANDS)
        self.spectrum = np.zeros(NUM_BANDS)
        self.bass = self.mid = self.treble = self.level = 0.0
        self.silent = True

        # Ritmo
        size = int(HISTORY / DT)
        self.flux = np.zeros(size)
        self.heard = 0           # bloques con música desde el último silencio
        self.bpm = 0.0
        self.confidence = 0.0
        self.locked = False
        self.period = 0.5        # segundos entre pulsos
        self.phase = 0.0         # 0 en el pulso, casi 1 justo antes del siguiente
        self.beat = False        # hay pulso en este bloque
        self.beats = 0
        self.since_beat = 10.0
        self.pulse = 0.0         # 1 en el pulso y decae hasta el siguiente
        self._candidate = 0.0
        self._votes = 0
        self._blocks = 0
        self._bpms = np.arange(BPM_MIN, BPM_MAX + 0.5, 0.5)
        # Los tempos medios son los más habituales: desempata entre mitad y doble
        self._prior = np.exp(-0.5 * (np.log2(self._bpms / 125) / 0.7) ** 2)

    def process(self, block):
        """Analiza un bloque de CHUNK muestras y actualiza todos los valores"""
        self.samples = np.concatenate((self.samples[CHUNK:], block))
        rms = math.sqrt(np.mean(np.square(block, dtype=np.float64)))
        self.silent = rms < SILENCE_RMS

        magnitudes = np.abs(np.fft.rfft(self.samples * self.window)) / WINDOW
        bands = (self.weights @ magnitudes) * self.tilt
        if self.silent:
            bands = np.zeros(NUM_BANDS)

        self.rms_peak = max(rms, self.rms_peak * math.exp(-DT / GAIN_MEMORY), SILENCE_RMS)
        self.loudness = 0.0 if self.silent else rms / self.rms_peak

        self._update_levels(bands)
        self._update_flux(bands)
        self._update_beat()
        return self

    def _update_levels(self, bands):
        self.peak = max(bands.max(), self.peak * math.exp(-DT / GAIN_MEMORY), 1.0)
        # Cada banda se compara a medias con su propio máximo, para que las débiles se vean
        self.band_peaks = np.maximum(bands, self.band_peaks * math.exp(-DT / GAIN_MEMORY))
        reference = np.sqrt(self.peak * np.maximum(self.band_peaks, self.peak * 0.01))
        target = np.sqrt(bands / reference)
        rate = np.where(target > self.spectrum, smoothing(ATTACK), smoothing(RELEASE))
        self.spectrum = self.spectrum + (target - self.spectrum) * rate

        self.bass, self.mid, self.treble = (float(self.spectrum[g].mean()) for g in self.groups)
        self.level = min(1.0, 0.5 * self.bass + 0.35 * self.mid + 0.3 * self.treble)

    def _update_flux(self, bands):
        """Cuánto sube la energía respecto al bloque anterior: marca los golpes"""
        current = np.log1p(100 * bands / self.peak)
        rise = np.maximum(0, current - self.previous)
        self.previous = current
        self.flux = np.append(self.flux[1:], (rise * self.flux_weights).mean())

    def _update_beat(self):
        self._blocks += 1
        self.heard = 0 if self.silent else min(self.heard + 1, len(self.flux))
        self.since_beat += DT
        if self._blocks % 10 == 0:
            self._estimate_tempo()

        self.beat = False
        if self.silent:
            self.locked = False
        elif self.locked:
            self.phase += DT / self.period
            if self.phase >= 1:
                self.phase -= 1
                self.beat = self.since_beat >= MIN_BEAT_GAP
        elif self._is_onset() and self.since_beat >= 2 * MIN_BEAT_GAP:
            self.phase = 0.0
            self.beat = True

        if self.beat:
            self.beats += 1
            self.since_beat = 0.0
            self.pulse = 1.0
        else:
            self.pulse *= math.exp(-DT / (0.45 * self.period))

    def _is_onset(self):
        recent = self.flux[-65:]  # ~1,5 s
        return self.flux[-1] > recent.mean() + 2 * recent.std() and self.flux[-1] > MIN_ONSET

    def _estimate_tempo(self):
        if self.heard < MIN_HISTORY / DT:
            return
        flux = self.flux[-self.heard:]
        flux = flux - flux.mean()
        energy = float(flux @ flux)
        if self.flux.max() < MIN_ONSET:  # sonido sostenido, sin golpes
            self.confidence = 0.0
            self.locked = False
            return

        n = len(flux)
        spectrum = np.fft.rfft(flux, 2 * n)
        correlation = np.fft.irfft(np.abs(spectrum) ** 2)[:n] / energy
        correlation *= n / (n - np.arange(n)).clip(n / 4)  # compensa el menor solape

        # Un tempo es bueno si la música se parece a sí misma 1, 2, 3 y 4 pulsos después
        lags = 60 / self._bpms / DT
        matches = [np.interp(lags * k, np.arange(n), correlation) for k in (1, 2, 3, 4)]
        # Contar el peor descarta tempos dobles o a contratiempo, que solo coinciden a ratos
        support = (np.mean(matches, axis=0) + np.min(matches, axis=0)) / 2
        best = int(np.argmax(support * self._prior))
        self.confidence = float(support[best])
        self._choose_tempo(float(self._bpms[best]))

        threshold = LOCK_OFF if self.locked else LOCK_ON
        was_locked = self.locked
        self.locked = self.confidence > threshold and self.bpm > 0
        if self.locked:
            self.period = 60 / self.bpm
            measured = self._measure_phase()
            error = (measured - self.phase + 0.5) % 1 - 0.5
            # Correcciones pequeñas: el pulso no debe dar saltos
            self.phase = (self.phase + error * (0.25 if was_locked else 1.0)) % 1

    def _choose_tempo(self, bpm):
        """Ajusta el tempo; un cambio grande debe repetirse antes de aceptarlo"""
        if self.bpm and abs(bpm / self.bpm - 1) < 0.04:
            self.bpm += (bpm - self.bpm) * 0.3
            self._votes = 0
            return
        if self._candidate and abs(bpm / self._candidate - 1) < 0.04:
            self._votes += 1
        else:
            self._votes = 1
        self._candidate = bpm
        if self._votes >= (8 if self.locked else 3):
            self.bpm = bpm
            self._votes = 0

    def _measure_phase(self):
        """Fase del pulso ahora mismo, según dónde cayeron los últimos golpes"""
        n = len(self.flux)
        period = self.period / DT
        phases = np.arange(0, 1, 0.02)
        count = min(8, int(n / period) - 1)
        score = np.zeros(len(phases))
        for k in range(count):
            position = n - 1 - (phases + k) * period
            score += np.interp(position, np.arange(n), self.flux) * 0.85 ** k
        return float(phases[np.argmax(score)])
