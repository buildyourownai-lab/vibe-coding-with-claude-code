import os
import socket
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

SCRIPT = Path(__file__).resolve().parents[1] / "local-key-entry.py"


class LocalKeyEntryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'apartment-explorer'
        self.root.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        (self.root / '.gitignore').write_text('.env*\n', encoding='utf-8')

    def test_idle_browser_socket_does_not_block_form(self):
        command = [sys.executable, str(SCRIPT), '--chapter', '06', '--workspace', str(self.root), '--no-browser']
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
            try:
                url = proc.stdout.readline().strip()
                with socket.create_connection(('127.0.0.1', urlsplit(url).port), timeout=3) as idle:
                    idle.sendall(b'GET / HTTP/1.1\r\n')
                    with urlopen(url, timeout=2) as response:
                        self.assertEqual(response.status, 200)
            finally:
                proc.terminate()

    def test_form_uses_the_chapter_key_and_preserves_existing_values(self):
        settings = self.root / '.env.local'
        initial = b'# preserved\nKAKAO_REST_API_KEY="synthetic-existing"\nMOLIT_SERVICE_KEY=\n'
        settings.write_bytes(initial)
        command = [sys.executable, str(SCRIPT), '--chapter', '06', '--workspace', str(self.root)]
        with subprocess.Popen(command + ['--no-browser'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8') as proc:
            try:
                url = proc.stdout.readline().strip()
                self.assertTrue(url.startswith('http://127.0.0.1:'), url)
                with urlopen(url, timeout=5) as response:
                    page = response.read().decode()
                    self.assertEqual(response.headers['Cache-Control'], 'no-store')
                    self.assertEqual(response.headers['Referrer-Policy'], 'same-origin')
                self.assertIn('name="MOLIT_SERVICE_KEY" type="password"', page)
                self.assertNotIn('KAKAO_REST_API_KEY', page)
                self.assertNotIn('DATA_GO_KR_SERVICE_KEY', page)
                self.assertNotIn('synthetic-existing', page)
                token = re.search(r'name="token" value="([^"]+)"', page)[1]
                body = urlencode({'token': token, 'MOLIT_SERVICE_KEY': 'synthetic-molit'}).encode()
                with self.assertRaises(HTTPError) as denied:
                    urlopen(Request(url, data=body, headers={'Origin': 'https://example.com'}), timeout=5)
                self.assertEqual(denied.exception.code, 403)
                denied.exception.close()
                self.assertEqual(settings.read_bytes(), initial)
                with urlopen(Request(url, data=body, headers={'Origin': url[:-1]}), timeout=5) as response:
                    result = response.read()
                self.assertNotIn(b'synthetic-molit', result)
                self.assertEqual(proc.wait(timeout=5), 0)
                self.assertEqual(proc.stderr.read(), '')
                self.assertEqual(settings.read_text(encoding='utf-8'),
                                 '# preserved\nKAKAO_REST_API_KEY="synthetic-existing"\nMOLIT_SERVICE_KEY="synthetic-molit"\n')
                if os.name == 'posix':
                    self.assertEqual(settings.stat().st_mode & 0o777, 0o600)
            finally:
                if proc.poll() is None:
                    proc.terminate()
        repeat = subprocess.run(command + ['--no-browser'], capture_output=True, encoding='utf-8', timeout=5)
        self.assertEqual(repeat.returncode, 0)
        self.assertNotIn('http://', repeat.stdout)
        self.assertNotIn('synthetic-', repeat.stdout)

    def test_declines_to_write_tracked_or_linked_settings(self):
        settings = self.root / '.env.local'
        command = [sys.executable, str(SCRIPT), '--chapter', '06', '--workspace', str(self.root), '--no-browser']
        settings.write_text('KAKAO_REST_API_KEY=\n', encoding='utf-8')
        subprocess.run(['git', '-C', str(self.root), 'add', '-f', '.env.local'], check=True)
        self.assertEqual(subprocess.run(command, capture_output=True, timeout=5).returncode, 2)
        subprocess.run(['git', '-C', str(self.root), 'rm', '--cached', '-f', '.env.local'], check=True, capture_output=True)
        outside = self.root.parent / 'outside'
        outside.write_bytes(b'unchanged')
        settings.unlink()
        try:
            settings.symlink_to(outside)
        except (NotImplementedError, OSError):
            self.skipTest('Symbolic links are unavailable')
        self.assertEqual(subprocess.run(command, capture_output=True, timeout=5).returncode, 2)
        self.assertEqual(outside.read_bytes(), b'unchanged')
