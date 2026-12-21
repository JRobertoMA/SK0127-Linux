"""Pruebas del ritmo y de los efectos con música sintética de tempo conocido"""
import os
import random
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from audio_analysis import CHUNK, DT, RATE, AudioAnalyzer
from audio_effects import EFFECTS, TOTAL_LEDS


def song(bpm, seconds=14, volume=9000):
    """Bombo en cada pulso y platillo a contratiempo sobre un acorde"""
    rng = np.random.default_rng(1)
    t = np.arange(int(0.3 * RATE)) / RATE
    kick = np.exp(-t / 0.09) * np.sin(2 * np.pi * 55 * t)
    hat = 0.2 * np.exp(-t / 0.02) * rng.normal(size=len(t))
    n = int(seconds * RATE)
    out = 0.08 * np.sin(2 * np.pi * 220 * np.arange(n) / RATE)
    for i in range(int(seconds * bpm / 30) - 2):
        start = int(i * 30 / bpm * RATE)
        part = (hat if i % 2 else kick)[:n - start]
        out[start:start + len(part)] += part
    return blocks(out * volume)


def blocks(samples):
    samples = np.clip(samples, -32767, 32767).astype(np.int16)
    return [samples[i:i + CHUNK] for i in range(0, len(samples) - CHUNK + 1, CHUNK)]


SILENCE = [np.zeros(CHUNK, np.int16)] * int(3 / DT)


class RhythmTest(unittest.TestCase):
    def beats(self, audio):
        analyzer = AudioAnalyzer()
        return analyzer, np.array([(i + 1) * DT for i, block in enumerate(audio)
                                   if analyzer.process(block).beat])

    def test_sigue_el_compas(self):
        for bpm, volume in ((90, 9000), (120, 9000), (120, 600), (140, 9000)):
            with self.subTest(bpm=bpm, volume=volume):
                analyzer, beats = self.beats(song(bpm, volume=volume))
                self.assertTrue(analyzer.locked)
                self.assertAlmostEqual(analyzer.bpm, bpm, delta=bpm * 0.02)
                late = beats[beats > 8]
                error = (late * bpm / 60 + 0.5) % 1 - 0.5  # en fracciones de pulso
                self.assertLess(abs(error).max(), 0.12)
                self.assertAlmostEqual(np.diff(late).mean(), 60 / bpm, delta=0.01)

    def test_sin_golpes_no_inventa_un_ritmo(self):
        t = np.arange(10 * RATE) / RATE
        analyzer, beats = self.beats(blocks(3000 * np.sin(2 * np.pi * 220 * t)))
        self.assertFalse(analyzer.locked)
        self.assertLess(len(beats), 3)
        self.assertEqual(len(self.beats(SILENCE)[1]), 0)

    def test_nunca_hay_pulsos_demasiado_seguidos(self):
        noise = np.random.default_rng(0).normal(size=10 * RATE) * 4000
        for audio in (blocks(noise), song(160), song(90) + song(140)):
            self.assertGreater(np.diff(self.beats(audio)[1]).min(), 0.29)


class EffectsTest(unittest.TestCase):
    def test_efectos(self):
        music = song(120, 10)
        for mode, effect_class in EFFECTS.items():
            with self.subTest(mode):
                random.seed(1)
                analyzer, effect = AudioAnalyzer(), effect_class(lambda: (255, 0, 80))
                frames = np.array([effect.frame(analyzer.process(b)) for b in music + SILENCE])
                self.assertEqual(frames.shape[1:], (TOTAL_LEDS, 3))
                self.assertTrue(((frames >= 0) & (frames <= 255)).all())

                playing = frames[len(music) // 2:len(music)]
                self.assertGreater(playing.max(), 100)
                # Las subidas de luz caen en el pulso (2 por segundo) o a contratiempo,
                # donde suena el platillo (0: sin relación, 1: coincidencia total)
                # Sync se mide en el centro: su luz tarda dos pulsos en recorrer la tira
                area = playing[:, 30:35] if mode == 'audio_sync' else playing
                rise = np.maximum(0, np.diff(area.mean(axis=(1, 2))))
                times = np.arange(len(rise)) * DT
                match = max(abs(rise @ np.exp(-2j * np.pi * rate * times)) for rate in (2, 4))
                self.assertGreater(match / rise.sum(), 0.5)

                # Al callar la música se atenúa, sin cortes bruscos
                self.assertLess(frames[-1].mean(), 30)


if __name__ == '__main__':
    unittest.main()
