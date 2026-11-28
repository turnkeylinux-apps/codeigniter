#!/usr/bin/python3
"""Configure the public CodeIgniter address used by framework links."""

import argparse
import ipaddress
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

from libinithooks import inithooks_cache
from libinithooks.dialog_wrapper import Dialog

APP_CONFIG = Path('/var/local/codeigniter/app/Config/App.php')
ENV_CONFIG = Path('/var/local/codeigniter/.env')
SETTING = re.compile(r"(?m)^(\s*public\s+string\s+\$baseURL\s*=\s*)'([^']*)'(\s*;)")


def address(value):
    value = value.strip()
    try:
        parsed = urlsplit(value if '://' in value else '//' + value)
        host, port = parsed.hostname, parsed.port
    except ValueError:
        raise ValueError('Enter a valid HTTPS hostname or IP address.') from None
    if (not host or parsed.scheme not in ('', 'https') or parsed.username or
            parsed.password or parsed.path not in ('', '/') or parsed.query or
            parsed.fragment or port == 0):
        raise ValueError('Enter a hostname or IP address, optionally with an HTTPS port.')
    host = host.lower().rstrip('.')
    try:
        ip = ipaddress.ip_address(host)
        host = f'[{ip}]' if ip.version == 6 else str(ip)
    except ValueError:
        if (len(host) > 253 or not all(re.fullmatch(
                r'(?!-)[a-z0-9-]{1,63}(?<!-)', label) for label in host.split('.'))):
            raise ValueError('Enter a valid hostname or IP address.') from None
    return 'https://' + host + (f':{port}' if port and port != 443 else '') + '/'


def update(value):
    if ENV_CONFIG.exists() and re.search(r'(?m)^\s*app[._]baseURL\s*=', ENV_CONFIG.read_text()):
        raise ValueError('An existing app.baseURL setting in .env takes precedence; update it manually.')
    text = APP_CONFIG.read_text()
    replacement, count = SETTING.subn(lambda match: match.group(1) + "'" + value + "'" + match.group(3), text)
    if count != 1:
        raise ValueError('Could not identify the CodeIgniter baseURL setting; update it manually.')
    APP_CONFIG.write_text(replacement)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--domain', default='')
    args = parser.parse_args()
    value = args.domain
    reconfigure = bool(os.environ.get('_TURNKEY_RECONFIGURE'))
    if reconfigure:
        value = ''
    elif not value or value.upper() == 'DEFAULT':
        existing = SETTING.findall(APP_CONFIG.read_text())
        if len(existing) == 1 and existing[0][1] != 'http://localhost:8080/':
            print('Keeping the existing CodeIgniter baseURL.')
            return 0
        if ENV_CONFIG.exists() and re.search(r'(?m)^\s*app[._]baseURL\s*=', ENV_CONFIG.read_text()):
            print('Keeping the existing CodeIgniter app.baseURL setting.')
            return 0
    if value.upper() == 'DEFAULT':
        value = ''
    if not value:
        dialog = Dialog('TurnKey Linux - CodeIgniter configuration')
        while True:
            value = dialog.get_input('CodeIgniter address',
                'Enter the hostname or IP address visitors will use. You can change it later in Reconfigure.',
                inithooks_cache.read('APP_DOMAIN') or '')
            try:
                url = address(value)
                break
            except ValueError as error:
                dialog.error(str(error))
    else:
        try:
            url = address(value)
        except ValueError as error:
            print(f'Invalid CodeIgniter address: {error}', file=sys.stderr)
            return 1
    try:
        update(url)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    inithooks_cache.write('APP_DOMAIN', value)
    return 0


if __name__ == '__main__':
    sys.exit(main())
