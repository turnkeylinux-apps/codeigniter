"""Check unattended firstboot does not open an interactive dialog."""

import os
import pty
from pathlib import Path
import subprocess
import tempfile
import unittest

HOOK = Path(__file__).resolve().parents[1] / 'overlay/usr/lib/inithooks/firstboot.d/40codeigniter-address'


class AddressHookTests(unittest.TestCase):
    def run_hook(self, domain, tty=False, auto_run=True, reconfigure=False, preseed=False):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'bin').mkdir()
            (root / 'defaults').write_text(f'INITHOOKS_PATH={root}\nINITHOOKS_CONF={root}/preseed\n')
            if preseed:
                (root / 'preseed').write_text('export AUTO_RUN=TRUE\nexport APP_DOMAIN=DEFAULT\n')
            helper = root / 'bin/codeigniter-address.py'
            helper.write_text('#!/bin/sh\necho "$*" > "$RESULT"\n')
            helper.chmod(0o755)
            hook = root / 'hook'
            hook.write_text(HOOK.read_text().replace('/etc/default/inithooks', str(root / 'defaults')))
            env = dict(os.environ, _TURNKEY_INIT='1', RESULT=str(root / 'result'))
            env.pop('_TURNKEY_RECONFIGURE', None)
            if auto_run:
                env['AUTO_RUN'] = 'TRUE'
            else:
                env.pop('AUTO_RUN', None)
            if reconfigure:
                env['_TURNKEY_RECONFIGURE'] = '1'
            if domain is None:
                env.pop('APP_DOMAIN', None)
            else:
                env['APP_DOMAIN'] = domain
            if tty:
                master, slave = pty.openpty()
                try:
                    result = subprocess.run(['bash', str(hook)], env=env, stdin=slave,
                                            capture_output=True, text=True, timeout=5)
                finally:
                    os.close(slave)
                    os.close(master)
            else:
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

    def test_headless_autorun_with_tty_skips_default(self):
        for domain in ('DEFAULT', None):
            with self.subTest(domain=domain):
                result, helper = self.run_hook(domain, tty=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIsNone(helper)
                self.assertIn('needs its public address', result.stdout)

    def test_sourced_headless_preseed_with_tty_skips_default(self):
        result, helper = self.run_hook(None, tty=True, auto_run=False, preseed=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIsNone(helper)
        self.assertIn('needs its public address', result.stdout)

    def test_interactive_and_reconfigure_still_prompt(self):
        for auto_run, reconfigure in ((False, False), (True, True)):
            with self.subTest(auto_run=auto_run, reconfigure=reconfigure):
                result, helper = self.run_hook('DEFAULT', tty=True, auto_run=auto_run, reconfigure=reconfigure)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(helper, '--domain=DEFAULT\n')

    def test_hub_domain_with_tty_reaches_helper(self):
        result, helper = self.run_hook('qa.example.test', tty=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(helper, '--domain=qa.example.test\n')

    def test_explicit_address_reaches_helper(self):
        result, helper = self.run_hook('qa.example.test')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(helper, '--domain=qa.example.test\n')


if __name__ == '__main__':
    unittest.main()
