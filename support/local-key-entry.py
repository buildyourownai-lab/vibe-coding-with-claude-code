#!/usr/bin/env python3
"""Open a local form for missing development-book project keys."""
import argparse
from dataclasses import dataclass
import hmac
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Lock
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import tempfile
from urllib.parse import parse_qs
import webbrowser


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    source: str
    hint: str
    guide: str = ''


DATA_PORTAL = 'https://www.data.go.kr/'
SUPABASE = 'https://supabase.com/dashboard'
UPSTASH = 'https://console.upstash.com/redis'
BOOK = 'https://www.studyailab.com/dev'
CHAPTERS = {
    '06': ('apartment-explorer', (
        Field('MOLIT_SERVICE_KEY', '국토교통부 실거래가 인증키 (Decoding)',
              DATA_PORTAL + 'data/15126469/openapi.do',
              '아파트 매매 실거래가 자료를 활용신청한 뒤, 승인 화면의 일반 인증키(Decoding)를 복사하세요.'),
        Field('KAKAO_REST_API_KEY', 'Kakao REST API 키', 'https://developers.kakao.com/console/app',
              '실습용 앱의 플랫폼 키 화면에서 REST API 키를 복사하세요.'),
    )),
    '09': ('ai-stock-briefing', (
        Field('DATA_GO_KR_SERVICE_KEY', '금융위원회 API용 공공데이터포털 인증키', DATA_PORTAL,
              '주식시세정보·지수시세정보·KRX상장종목정보를 각각 활용신청하세요. '
              '세 서비스가 모두 승인되면 일반 인증키 한 개만 복사하세요.', BOOK + '/09'),
    )),
    '10': ('ai-stock-briefing', (
        Field('OPEN_DART_API_KEY', 'OpenDART 인증키', 'https://opendart.fss.or.kr/',
              '인증키 신청/관리 → 오픈API 이용현황에서 API Key를 복사하세요.', BOOK + '/resources/setup/opendart'),
    )),
    '11': ('ai-stock-briefing', (
        Field('GEMINI_API_KEY', 'Gemini API 키', 'https://aistudio.google.com/apikey',
              'Google AI Studio의 API 키 목록에서 이번 실습에 쓸 키를 복사하세요.', BOOK + '/resources/setup/gemini-key'),
    )),
    '12': ('ai-stock-briefing', (
        Field('SUPABASE_DATABASE_URL', 'Supabase Database URL', SUPABASE,
              '프로젝트 상단의 Connect → Transaction pooler에서 연결 문자열을 복사하세요. '
              '[YOUR-PASSWORD]를 대괄호까지 지우고 프로젝트를 만들 때 정한 DB 비밀번호로 바꿉니다. '
              'postgresql://로 시작하는 한 줄 전체를 붙여넣으세요. '
              'Upstash 값은 Redis를 준비한 뒤 이 창에서 입력합니다.', BOOK + '/resources/setup/database'),
        Field('UPSTASH_REDIS_REST_URL', 'Upstash REST URL', UPSTASH,
              '실습용 Redis Database의 REST 탭에서 https://로 시작하는 REST URL을 복사하세요.'),
        Field('UPSTASH_REDIS_REST_TOKEN', 'Upstash REST Token', UPSTASH,
              '같은 REST 탭에서 Read-Only Token을 끄고 기본 REST Token을 복사하세요. '
              '이 실습은 Cache에 값을 저장합니다.', BOOK + '/resources/setup/cache'),
    )),
}
TARGET = '.env.local'
MAX_ENV_BYTES = 128 * 1024
MAX_REQUEST_BYTES = 24 * 1024
ASSIGNMENT = re.compile(r'^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$')


class FormError(Exception):
    pass


def check_workspace(root, expected):
    if root.name != expected or not root.is_dir() or root.absolute() != root.resolve():
        raise FormError('책에서 지정한 실습 프로젝트 폴더를 다시 확인하세요.')
    ignored = subprocess.run(
        ['git', '-C', str(root), 'check-ignore', '-q', '--', TARGET],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
    )
    if ignored.returncode:
        raise FormError('프로젝트에서 .env.local을 Git 기록에서 제외한 뒤 다시 여세요.')


def read_settings(target):
    try:
        fd = os.open(target, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    except FileNotFoundError:
        return b''
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_ENV_BYTES:
            raise FormError('로컬 설정 파일을 안전하게 확인할 수 없습니다.')
        raw = stream.read(MAX_ENV_BYTES + 1)
        if len(raw) > MAX_ENV_BYTES:
            raise FormError('로컬 설정 파일이 너무 큽니다.')
        return raw


def field_positions(raw, names):
    settings = raw.decode('utf-8-sig').splitlines(keepends=True)
    positions = {}
    for index, line in enumerate(settings):
        match = ASSIGNMENT.match(line.rstrip('\r\n'))
        if not match or match[1] not in names:
            continue
        key, value = match.groups()
        if key in positions:
            raise FormError('로컬 설정에 같은 이름이 두 번 적혀 있습니다. 중복을 정리하고 다시 여세요.')
        value = value.strip()
        if value.startswith(('"', "'")):
            pattern = re.escape(value[0]) + r'((?:\\.|[^' + re.escape(value[0]) + r'\\])*)' + re.escape(value[0]) + r'\s*(?:#.*)?'
            parsed = re.fullmatch(pattern, value)
            if not parsed:
                raise FormError('기존 설정의 따옴표를 확인하고 다시 여세요.')
            filled = bool(parsed[1])
        else:
            filled = bool(value.split('#', 1)[0].strip())
        positions[key] = (index, filled)
    return settings, positions


def missing(raw, fields):
    _, positions = field_positions(raw, {field.name for field in fields})
    return [field for field in fields if not positions.get(field.name, (None, False))[1]]


def save_values(root, expected, fields, submitted):
    check_workspace(root, expected)
    target = root / TARGET
    if target.is_symlink():
        raise FormError('링크로 연결된 설정 파일에는 저장할 수 없습니다.')
    values = {key: value.strip() for key, value in submitted.items() if value.strip()}
    if any(len(value) > 4096 or any(ord(character) < 32 or ord(character) == 127 for character in value)
           for value in values.values()):
        raise FormError('발급 화면에서 한 줄로 된 값을 다시 복사해 주세요.')
    raw = read_settings(target)
    remaining = missing(raw, fields)
    allowed = {field.name for field in remaining}
    if not values.keys() <= allowed:
        raise FormError('입력창을 새로고침하고 빠진 항목만 입력하세요.')
    if not values:
        return remaining
    settings, positions = field_positions(raw, allowed)
    newline = '\r\n' if b'\r\n' in raw else '\n'
    for key, value in values.items():
        encoded = value.replace('\\', '\\\\').replace('"', '\\"').replace('$', '\\$')
        line = f'{key}="{encoded}"{newline}'
        if key in positions:
            settings[positions[key][0]] = line
        else:
            if settings and not settings[-1].endswith(('\n', '\r')):
                settings[-1] += newline
            settings.append(line)
    encoding = 'utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
    updated = ''.join(settings).encode(encoding)
    fd, name = tempfile.mkstemp(prefix='.env.local.', dir=root)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        if target.is_symlink() or read_settings(target) != raw:
            raise FormError('다른 작업에서 설정을 바꿨습니다. 입력창을 다시 열어 주세요.')
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)
    return missing(updated, fields)


def page(chapter, fields, token, message=''):
    controls = ''.join(
        f'<div><label for="{field.name}">{escape(field.label)}</label>'
        f'<a href="{field.source}" target="_blank" rel="noreferrer">공식 발급 안내 ↗</a>'
        + (f' · <a href="{field.guide}" target="_blank" rel="noreferrer">실습 상세 안내 ↗</a>' if field.guide else '')
        + f'<p class="hint" id="{field.name}-hint">{escape(field.hint)}</p>'
        f'<input id="{field.name}" name="{field.name}" type="password" '
        f'aria-describedby="{field.name}-hint" autocomplete="off" spellcheck="false" maxlength="4096"></div>'
        for field in fields
    )
    form = (f'<form method="post"><input type="hidden" name="token" value="{token}">'
            f'{controls}<button type="submit">입력한 값 저장</button></form>') if fields else ''
    return f'''<!doctype html>
<html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{int(chapter)}장 인증키 입력</title>
<style>
body{{font:17px/1.55 system-ui,sans-serif;margin:0;background:#f0f5f9;color:#17364e}}
main{{max-width:38rem;margin:2.5rem auto;padding:1.7rem;background:white;border-radius:12px}}
form div{{margin:1rem 0 1.4rem}}label{{display:block;font-weight:700}}
.hint{{font-size:.9rem;margin:.35rem 0}}
a{{color:#235c8f;font-size:.9rem}}input:not([type=hidden]){{display:block;box-sizing:border-box;width:100%;
margin-top:.5rem;padding:.65rem;font-size:1rem;border:1px solid #61798d;border-radius:6px}}
button{{padding:.7rem 1rem;border:0;border-radius:6px;background:#235c8f;color:white;font:inherit}}
@media(max-width:45rem){{main{{margin:1rem}}}}
</style><main><h1>{int(chapter)}장 인증키 입력</h1>
<p>이 컴퓨터에만 저장됩니다. 이번에 넣을 값만 붙여넣으세요.</p>
<p role="status">{escape(message)}</p>{form}</main></html>'''.encode('utf-8')


def serve(chapter, root, open_browser=True):
    expected, fields = CHAPTERS[chapter]
    check_workspace(root, expected)
    target = root / TARGET
    if target.is_symlink():
        raise FormError('링크로 연결된 설정 파일에는 저장할 수 없습니다.')
    if not missing(read_settings(target), fields):
        print('이미 필요한 항목이 설정돼 있습니다. 연결 확인을 이어가세요.')
        return
    token = secrets.token_urlsafe(24)
    finished = Event()
    save_lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def send_page(self, remaining, message='', status=200):
            content = page(chapter, remaining, token, message)
            self.send_response(status)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            # Keep Origin on the local form submission while suppressing cross-origin referrers.
            self.send_header('Referrer-Policy', 'same-origin')
            self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(content)

        def local_request(self):
            return self.path == '/' and self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

        def do_GET(self):
            if not self.local_request():
                self.send_error(404)
                return
            try:
                self.send_page(missing(read_settings(target), fields))
            except (FormError, ValueError, OSError):
                self.send_page([], '로컬 설정을 안전하게 읽지 못했습니다.', 409)

        def do_POST(self):
            if not self.local_request() or self.headers.get('Origin') != url.rstrip('/'):
                self.send_error(403)
                return
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= MAX_REQUEST_BYTES or self.headers.get_content_type() != 'application/x-www-form-urlencoded':
                    raise ValueError
                form = parse_qs(self.rfile.read(size).decode('utf-8'), keep_blank_values=True, strict_parsing=True, max_num_fields=8)
                supplied = form.pop('token', [''])
                if len(supplied) != 1 or not hmac.compare_digest(supplied[0].encode(), token.encode()):
                    self.send_error(403)
                    return
                if any(len(values) != 1 for values in form.values()):
                    raise ValueError
                with save_lock:
                    if finished.is_set():
                        self.send_error(409)
                        return
                    remaining = save_values(root, expected, fields, {key: values[0] for key, values in form.items()})
                    message = ('저장했습니다. 빠진 항목은 이 창에서 이어서 입력할 수 있습니다.' if remaining
                               else '저장했습니다. Code 대화에 “계속”이라고 보내세요.')
                    try:
                        self.send_page(remaining, message)
                    finally:
                        if not remaining:
                            finished.set()
            except FormError as error:
                self.send_page(fields, str(error), 409)
            except (ValueError, OSError):
                self.send_page(fields, '저장할 수 없습니다. 입력한 값을 확인하고 다시 시도하세요.', 400)

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        url = f'http://127.0.0.1:{server.server_port}/'
        server.timeout = 1
        print(url, flush=True)
        if open_browser:
            try:
                webbrowser.open(url)
            except webbrowser.Error:
                pass
        while not finished.is_set():
            server.handle_request()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chapter', choices=CHAPTERS, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    try:
        serve(args.chapter, args.workspace.absolute(), not args.no_browser)
    except KeyboardInterrupt:
        return 0
    except FormError as error:
        print(error)
        return 2
    except (OSError, ValueError, subprocess.SubprocessError):
        print('로컬 입력창을 열 수 없습니다. 실습 폴더와 Git 상태를 확인하세요.')
        return 2
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
