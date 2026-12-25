"""Pruebas del controlador real contra unas luces simuladas (pseudoterminal)"""
import json
import os
import pty
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FRAME = 6 + 65 * 3
BLACK = (0, 0, 0)


class ControllerTest(unittest.TestCase):
    def start(self, *args, env=None):
        self.master, slave = pty.openpty()
        self.addCleanup(self.unplug)
        self.buffer = b''
        self.proc = subprocess.Popen(
            [sys.executable, 'skydimo_controller.py', '--port', os.ttyname(slave),
             '--stdin-control', *args],
            cwd=ROOT, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        self.addCleanup(self.finish)
        # El extremo esclavo se mantiene abierto hasta que el proceso lo abre
        first = self.next_color()
        os.close(slave)
        return first

    def finish(self):
        self.proc.kill()
        self.proc.wait()
        self.proc.stdin.close()

    def unplug(self):
        if self.master is not None:
            os.close(self.master)
            self.master = None

    def next_color(self, timeout=5):
        """Color del primer LED de la siguiente trama, o None si no llega"""
        end = time.monotonic() + timeout
        while len(self.buffer) < FRAME:
            ready, _, _ = select.select([self.master], [], [], max(0, end - time.monotonic()))
            if not ready:
                return None
            try:
                self.buffer += os.read(self.master, 4096)
            except OSError:  # el proceso cerró el puerto
                return None
        frame, self.buffer = self.buffer[:FRAME], self.buffer[FRAME:]
        self.assertEqual(frame[:6], b'Ada\x00\x00\x41')
        return tuple(frame[6:9])

    def send(self, **command):
        self.proc.stdin.write(json.dumps(command).encode() + b'\n')
        self.proc.stdin.flush()

    def static(self):
        self.assertEqual(
            self.start('--mode', 'static', '--color-r', '200', '--color-g', '100', '--color-b', '0'),
            (200, 100, 0))

    def last_color(self):
        color = last = self.next_color(1)
        while color is not None:
            last, color = color, self.next_color(1)
        return last

    def test_brillo_y_color_sin_reiniciar(self):
        self.static()
        self.send(brightness=0.5)
        self.assertEqual(self.next_color(1), (100, 50, 0))
        self.send(color=[0, 0, 200])
        self.assertEqual(self.next_color(1), (0, 0, 100))
        self.assertIsNone(self.proc.poll())

    def test_reenvia_el_color(self):
        self.static()
        self.assertEqual(self.next_color(2), (200, 100, 0))

    def test_orden_invalida_no_detiene_el_efecto(self):
        self.static()
        self.proc.stdin.write(b'basura\n{"color": 3}\n')
        self.send(color=[1, 2, 3])
        colors = [self.next_color(2) for _ in range(3)]
        self.assertIn((1, 2, 3), colors)

    def test_detener_apaga_las_luces(self):
        for signum in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(signum):
                self.static()
                self.proc.send_signal(signum)
                self.assertEqual(self.last_color(), BLACK)
                self.assertEqual(self.proc.wait(3), 0)

    def test_varias_senales_no_cortan_el_apagado(self):
        """systemd y el servidor pueden enviar SIGTERM a la vez"""
        self.static()
        for _ in range(5):
            self.proc.send_signal(signal.SIGTERM)
        self.assertEqual(self.last_color(), BLACK)
        self.assertEqual(self.proc.wait(3), 0)

    def test_relevo_deja_las_luces_como_estan(self):
        self.static()
        self.proc.send_signal(signal.SIGUSR1)
        self.assertIsNone(self.next_color(1))
        self.assertEqual(self.proc.wait(3), 0)

    def test_si_muere_el_servidor_apaga_las_luces(self):
        self.static()
        self.proc.stdin.close()
        self.assertEqual(self.last_color(), BLACK)
        self.assertEqual(self.proc.wait(3), 0)

    def test_desconexion_sale_con_codigo_propio(self):
        self.static()
        self.unplug()
        self.assertEqual(self.proc.wait(4), 3)

    def test_modo_off(self):
        self.assertEqual(self.start('--mode', 'off'), BLACK)
        self.assertEqual(self.proc.wait(3), 0)

    def test_audio_en_silencio_sigue_enviando(self):
        self.assertIsNotNone(self.start('--mode', 'audio_pulse', '--color-g', '200'))
        colors = [self.next_color(1) for _ in range(5)]
        self.assertNotIn(None, colors)
        self.proc.send_signal(signal.SIGTERM)
        self.assertEqual(self.last_color(), BLACK)
        self.assertEqual(self.proc.wait(3), 0)

    def test_audio_reintenta_si_el_sonido_no_esta_listo(self):
        """Al iniciar sesión, parec puede fallar unas veces antes de funcionar"""
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        count = os.path.join(tmp, 'veces')
        fake = os.path.join(tmp, 'parec')
        with open(fake, 'w') as f:
            # Falla las dos primeras veces; después envía audio sin parar
            f.write(f"""#!/bin/sh
n=$(cat '{count}' 2>/dev/null || echo 0); n=$((n + 1)); echo $n > '{count}'
[ $n -le 2 ] && exit 1
exec cat /dev/zero
""")
        os.chmod(fake, 0o755)
        env = {**os.environ, 'PATH': tmp + os.pathsep + os.environ['PATH']}

        self.assertIsNotNone(self.start('--mode', 'audio_pulse', env=env))
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline and self.read_count(count) < 3:
            self.assertIsNotNone(self.next_color(1))
        self.assertGreaterEqual(self.read_count(count), 3)
        self.assertIsNone(self.proc.poll())
        self.assertIsNotNone(self.next_color(1))

    @staticmethod
    def read_count(path):
        try:
            with open(path) as f:
                return int(f.read() or 0)
        except FileNotFoundError:
            return 0


if __name__ == '__main__':
    unittest.main()
