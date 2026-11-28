"""Check CodeIgniter public-address validation and config updates."""

import importlib.util
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

module = types.ModuleType('libinithooks')
module.inithooks_cache = types.SimpleNamespace(read=lambda _: '', write=lambda *_: None)
dialog = types.ModuleType('libinithooks.dialog_wrapper')
dialog.Dialog = object
with patch.dict(sys.modules, {'libinithooks': module, 'libinithooks.dialog_wrapper': dialog}):
    spec = importlib.util.spec_from_file_location('address', Path(__file__).resolve().parents[1] /
        'overlay/usr/lib/inithooks/bin/codeigniter-address.py')
    address = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(address)


class AddressTests(unittest.TestCase):
    def test_valid_addresses(self):
        self.assertEqual(address.address('Example.test'), 'https://example.test/')
        self.assertEqual(address.address('https://[2001:db8::1]:8443/'), 'https://[2001:db8::1]:8443/')

    def test_rejects_unsafe_authorities_and_urls(self):
        for value in ('http://example.test', 'example.test/path', 'a@evil.test',
                      'example.test:0', 'example.test/?x=y', "evil.test';system('id')"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                address.address(value)

    def test_updates_only_the_base_url_and_preserves_other_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / 'App.php'
            env = Path(temporary) / '.env'
            config.write_text("before\n public string $baseURL = 'http://localhost:8080/';\nafter\n")
            with patch.object(address, 'APP_CONFIG', config), patch.object(address, 'ENV_CONFIG', env):
                address.update('https://qa.example.test/')
            self.assertEqual(config.read_text(), "before\n public string $baseURL = 'https://qa.example.test/';\nafter\n")

    def test_respects_an_existing_environment_override(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / 'App.php'
            env = Path(temporary) / '.env'
            config.write_text("public string $baseURL = 'http://localhost:8080/';\n")
            env.write_text("app.baseURL = 'https://custom.example/'\n")
            with patch.object(address, 'APP_CONFIG', config), patch.object(address, 'ENV_CONFIG', env):
                with self.assertRaises(ValueError):
                    address.update('https://new.example/')
            self.assertIn('localhost:8080', config.read_text())

    def test_firstboot_keeps_an_operator_customized_base_url(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / 'App.php'
            env = Path(temporary) / '.env'
            config.write_text("public string $baseURL = 'https://custom.example/';\n")
            with patch.object(address, 'APP_CONFIG', config), patch.object(address, 'ENV_CONFIG', env), \
                 patch.dict('os.environ', {}, clear=True), patch.object(sys, 'argv', ['address', '--domain=DEFAULT']):
                self.assertEqual(address.main(), 0)
            self.assertIn('https://custom.example/', config.read_text())

    def test_reconfigure_prompts_and_replaces_a_previous_address(self):
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / 'App.php'
            env = Path(temporary) / '.env'
            config.write_text("public string $baseURL = 'https://old.example/';\n")
            fake_dialog = types.SimpleNamespace(get_input=lambda *_: 'new.example', error=lambda *_: None)
            with patch.object(address, 'APP_CONFIG', config), patch.object(address, 'ENV_CONFIG', env), \
                 patch.object(address, 'Dialog', return_value=fake_dialog), \
                 patch.dict('os.environ', {'_TURNKEY_RECONFIGURE': '1'}, clear=True), \
                 patch.object(sys, 'argv', ['address', '--domain=old.example']):
                self.assertEqual(address.main(), 0)
            self.assertIn('https://new.example/', config.read_text())


if __name__ == '__main__':
    unittest.main()
