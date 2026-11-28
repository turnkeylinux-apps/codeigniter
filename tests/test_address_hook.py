"""Check unattended firstboot does not open an interactive dialog."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HOOK = Path(__file__).resolve().parents[1] / 'overlay/usr/lib/inithooks/firstboot.d/40codeigniter-address'


class AddressHookTests(unittest.TestCase):
    def run_hook(self, domain):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'bin').mkdir()
            (root / 'defaults').write_text(f'INITHOOKS_PATH={root}\nINITHOOKS_CONF={root}/absent\n')
            helper = root / 'bin/codeigniter-address.py'
            helper.write_text('#!/bin/sh\necho "$*" > "$RESULT"\n')
            helper.chmod(0o755)
            hook = root / 'hook'
            hook.write_text(HOOK.read_text().replace('/etc/default/inithooks', str(root / 'defaults')))
            env = dict(os.environ, AUTO_RUN='TRUE', _TURNKEY_INIT='1', RESULT=str(root / 'result'))
            if domain is None:
                env.pop('APP_DOMAIN', None)
            else:
                env['APP_DOMAIN'] = domain
            result = subprocess.run(['bash', str(hook)], env=env, stdin=subprocess.DEVNULL,
                                    capture_output=True, text=True, timeout=5)
            return result, (root / 'result').read_text() if (root / 'result').exists() else None

    def test_default_or_unset_address_does_not_prompt(self):
        for domain in ('DEFAULT', None):
            with self.subTest(domain=domain):
                result, helper = self.run_hook(domain)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIsNone(helper)
                self.assertIn('needs its public address', result.stdout)

    def test_explicit_address_reaches_helper(self):
        result, helper = self.run_hook('qa.example.test')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(helper, '--domain=qa.example.test\n')


if __name__ == '__main__':
    unittest.main()
