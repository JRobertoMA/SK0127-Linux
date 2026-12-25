"""Pruebas de la detección de puertos con dispositivos simulados (sin hardware)"""
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import ports  # noqa: E402


class PortsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dev = tmp.name
        self.by_path = os.path.join(self.dev, 'by-path')
        os.mkdir(self.by_path)
        self.ids = {}
        self.queried = []
        self.models = {}

        real_glob = ports.glob.glob
        self.patch(ports.glob, 'glob', lambda p: real_glob(p.replace('/dev/tty', f'{self.dev}/tty')))
        self.patch(ports, 'BY_PATH_DIR', self.by_path)
        self.patch(ports.serial.tools.list_ports, 'comports', lambda: [
            SimpleNamespace(device=d, vid=v, pid=p) for d, (v, p) in self.ids.items()])
        self.patch(ports, 'query_model', self.fake_query)

    def patch(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def fake_query(self, device):
        self.queried.append(os.path.basename(os.path.realpath(device)))
        return self.models.get(self.queried[-1])

    def plug(self, tty, usb_port, model=None, vid_pid=(0x1a86, 0x7523)):
        path = os.path.join(self.dev, tty)
        open(path, 'w').close()
        for prefix in ('usb', 'usbv2'):
            os.symlink(path, os.path.join(self.by_path, f'pci-{prefix}-0:{usb_port}'))
        self.ids[path] = vid_pid
        self.models[tty] = model

    def link(self, usb_port):
        return os.path.join(self.by_path, f'pci-usb-0:{usb_port}')

    def config(self):
        return {'preferred_port': self.link('2.1'), 'excluded_ports': [self.link('7')]}

    def test_excluye_el_mini_pc_y_encuentra_las_luces(self):
        self.plug('ttyUSB0', '7')
        self.plug('ttyUSB1', '2.1', 'SK0127')
        found = ports.find_port(self.config())
        self.assertEqual((found['device'], found['model']), (self.link('2.1'), 'SK0127'))
        self.assertEqual([p['tty'] for p in ports.list_usb_ports(self.config())],
                         [os.path.join(self.dev, 'ttyUSB1')])
        self.assertEqual(self.queried, ['ttyUSB1'])

    def test_numeros_intercambiados(self):
        self.plug('ttyUSB0', '2.1', 'SK0127')
        self.plug('ttyUSB1', '7')
        self.assertEqual(ports.find_port(self.config())['tty'], os.path.join(self.dev, 'ttyUSB0'))
        self.assertEqual(self.queried, ['ttyUSB0'])

    def test_luces_en_otra_toma(self):
        self.plug('ttyUSB0', '7')
        self.plug('ttyUSB2', '2.3', 'SK0127')
        self.assertEqual(ports.find_port(self.config())['device'], self.link('2.3'))

    def test_prefiere_el_puerto_configurado(self):
        self.plug('ttyUSB0', '2.3', 'SK0124')
        self.plug('ttyUSB1', '2.1', 'SK0127')
        self.assertEqual(ports.find_port(self.config())['model'], 'SK0127')
        self.assertEqual(self.queried, ['ttyUSB1'])

    def test_luces_desconectadas_no_toca_el_mini_pc(self):
        self.plug('ttyUSB0', '7')
        self.assertIsNone(ports.find_port(self.config()))
        self.assertEqual(self.queried, [])

    def test_no_consulta_otros_dispositivos_serie(self):
        self.plug('ttyACM0', '2.2', vid_pid=(0x2341, 0x0043))
        self.assertIsNone(ports.find_port(self.config()))
        self.assertEqual(self.queried, [])

    def test_exclusion_por_cualquier_nombre(self):
        self.plug('ttyUSB0', '7')
        for name in (os.path.join(self.dev, 'ttyUSB0'), self.link('7'),
                     self.link('7').replace('usb-', 'usbv2-')):
            self.assertTrue(ports.is_excluded(name, self.config()), name)

    def test_config_mal_escrito_falla(self):
        path = os.path.join(self.dev, 'config.json')
        with open(path, 'w') as f:
            f.write('{')
        with self.assertRaises(ValueError):
            ports.load_config(path)

    def test_config_del_usuario_y_local_se_suman(self):
        user = os.path.join(self.dev, 'usuario.json')
        local = os.path.join(self.dev, 'local.json')
        with open(user, 'w') as f:
            json.dump({'preferred_port': '/a', 'excluded_ports': ['/x']}, f)
        with open(local, 'w') as f:
            json.dump({'preferred_port': '/b', 'excluded_ports': ['/y', '/x']}, f)
        with mock.patch.object(ports, 'USER_CONFIG_PATH', user), \
                mock.patch.object(ports, 'LOCAL_CONFIG_PATH', local):
            self.assertEqual(ports.load_config(),
                             {'preferred_port': '/a', 'excluded_ports': ['/x', '/y']})
        with mock.patch.object(ports, 'USER_CONFIG_PATH', os.path.join(self.dev, 'no')), \
                mock.patch.object(ports, 'LOCAL_CONFIG_PATH', local):
            self.assertEqual(ports.load_config()['preferred_port'], '/b')


if __name__ == '__main__':
    unittest.main()
