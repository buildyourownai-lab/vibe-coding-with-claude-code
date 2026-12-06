"""Permanent guards: reader wording, encoding safety and legacy installer boundaries.

These fail when a change reintroduces the kinds of problems that reached readers:
technical options or environment-status wording in the setup requests, text file
operations without an explicit encoding, the Windows-incompatible main-module
check, and an installer that touches MCP configuration.
"""
import ast, io, json, re, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install_tutor as ins

TUTOR = Path(__file__).resolve().parents[1]
ROOT = TUTOR.parent
BANNED = re.compile(r'Windows|macOS|검증 완료|지원 환경|지원하는 환경|지원 목록|SHA|해시')
TECH = re.compile(r'--tool|--apply|--depth|--sparse|filter=blob|python3|sparse-checkout')


def prep_prompts():
    text = (ROOT / 'chapters/getting-started/prompts.md').read_text(encoding='utf-8').replace('\r\n', '\n')
    return re.findall(r'~~~prompt\n(.*?)\n~~~', text, re.S)


def local_check_prompt():
    text = (ROOT / 'chapters/ch01/local-check.md').read_text(encoding='utf-8')
    return re.fullmatch(r'[^~]+~~~prompt\n(.*?)\n~~~\s*', text, re.S)[1]


class ReaderWording(unittest.TestCase):
    def test_setup_requests_have_no_technical_options_or_status_wording(self):
        prompts = prep_prompts()
        self.assertEqual(len(prompts), 6)
        for identifier, prompt in (('P-PREP-05', prompts[4]), ('P-PREP-08', local_check_prompt())):
            self.assertIsNone(TECH.search(prompt), f'technical option in {identifier}')
            self.assertIsNone(BANNED.search(prompt), f'status wording in {identifier}')

    def test_single_mcp_connection_checks_approved_user_scope_in_all_projects(self):
        prompt = prep_prompts()[4]
        for project in ('movie-report', 'apartment-explorer', 'ai-stock-briefing', 'ai-shorts-maker'):
            self.assertIn(project, prompt)
        for safeguard in ('MCP 이름은 studyailab', 'https://mcp.studyailab.com',
                          '이동할 movie-report의 전체 경로', '승인을 기다려줘',
                          '승인 후 없는 폴더만', 'HTTP 사용자 범위(--scope user)',
                          '사용자 범위 등록은 재사용', '기존 설정을 보존',
                          '등록 확인은 studyailab만 하고 Git이나 다른 MCP는 확인하지 마',
                          '폴더 4개와 studyailab 등록을 확인', '설정 확인',
                          '개인 파일·진도·인증값은 원격으로 보내지'):
            self.assertIn(safeguard, prompt)

    def test_local_support_checks_integrity_and_requires_approval(self):
        prompt = local_check_prompt()
        for safeguard in ('/dev/tutor#support-files', '파일 검증에 실패하면 실행하지 말고',
                          '내가 승인한 뒤에만', '덮어쓰지 말고',
                          '별도 튜터나 Skill을 설치하지 마', '실제 파일 상태를 다시 점검', '완료로 기록하거나'):
            self.assertIn(safeguard, prompt)

    def test_missing_python_does_not_reinstall_or_block_public_lookup(self):
        connect, support = prep_prompts()[4], local_check_prompt()
        setup_guide = (TUTOR / 'SETUP.md').read_text(encoding='utf-8')
        self.assertIn('이번 턴에는 자료 조회나 실습을 하지 마', connect)
        self.assertIn('조회에는 Python이 필요하지 않습니다', setup_guide)
        self.assertIn('이동 요청에 대한 답변이 끝나면 같은 Code 대화', setup_guide)
        self.assertIn('/dev/start#P-PREP-09', setup_guide)
        self.assertIn('둘 다 읽었을 때만 **준비 완료**', setup_guide)
        self.assertIn('P01-01 전문과 출처', setup_guide)
        self.assertIn('없다면 설치를 시작하지 말고', support)
        self.assertIn('공개 자료 조회는 계속', support)

    def test_preparation_lookup_uses_the_current_mcp_arguments(self):
        lookup = prep_prompts()[5]
        for item in ('get_development_prompt', 'chapter_url', 'studyailab.com/dev/01',
                     'prompt_id', 'P01-01', '실제 반환된 전문과 출처', '준비 완료', '실습은 하지 마'):
            self.assertIn(item, lookup)
        self.assertLess(lookup.index('기본 작업 폴더'), lookup.index('get_development_prompt'))
        self.assertIn('폴더가 다르거나 조회에 실패하면 다음 행동 하나만', lookup)

    def test_same_session_switch_requires_next_turn_confirmation_and_has_a_fallback(self):
        connect = prep_prompts()[4]
        for term in ('세션 이동 기능', 'movie-report의 절대 경로', '이동은 요청 상태만 보고',
                     '기능이 없거나 실패하면 전체 경로와 수동으로 여는 방법'):
            self.assertIn(term, connect)
        guide = (ROOT / 'current/tutor/TUTOR.md').read_text(encoding='utf-8')
        for term in ('같은 대화의 다음 메시지', '“계속”', '실제 작업 폴더를 다시 확인',
                     '셸에서 `cd`', '같은 대화에서 전환할 수 없다면',
                     'MCP를 다시 등록하거나 다른 MCP를 사용하지'):
            self.assertIn(term, guide)

    def test_project_boundary_start_requires_a_prepared_folder_not_an_open_tab(self):
        boundaries = (
            (TUTOR / 'chapters/ch06', 'P06-01', 'apartment-explorer'),
            (TUTOR / 'chapters/ch09', 'P09-01', 'ai-stock-briefing'),
            (ROOT / 'current/tutor/chapters/ch18', 'P16-01', 'ai-shorts-maker'),
        )
        for path, prompt_id, project in boundaries:
            with self.subTest(chapter=path.name):
                data = json.loads((path / 'prompt-guide.json').read_text(encoding='utf-8'))
                start = next(entry for entry in data['entries'] if entry['id'] == prompt_id)
                self.assertIn(f'{project} 폴더가 있는지 확인', start['before'])
                self.assertNotIn('열려 있', start['before'])
                self.assertIn('다음 입력에서 실제 경로를 확인', start['after'])

    def test_setup_guide_uses_one_product_and_preserves_unverified_boundaries(self):
        text = (TUTOR / 'SETUP.md').read_text(encoding='utf-8')
        for boundary in ('https://mcp.studyailab.com', '/dev/tutor#connect',
                         '/dev/tutor#support-files', '같은 사용자 계정의 Code 프로젝트에 적용',
                         '파일 검증에 실패한 코드를 실행하지', '조회나 미리보기만으로 진도를 저장하지',
                         '이전 진도를 추측하지', '별도 튜터나 필수 Skill을 설치하거나 두 번째 MCP를 등록하지'):
            self.assertIn(boundary, text)
        self.assertNotIn('install_tutor.py', text)
        self.assertNotIn('claude --permission-mode', text)
        self.assertIn('macOS의 Claude Desktop Code에서 같은 세션의 폴더 전환', text)
        self.assertIn('Windows에서의 자동 전환 및 수동 경로는 별도 확인 범위', text)

    def test_installed_skill_never_tells_readers_unconfirmed(self):
        skill = ins.content('claude')
        self.assertIn('"미확인", "모릅니다", "검증되지 않았습니다" 같은 말은 쓰지 않습니다', skill)


class McpSeparation(unittest.TestCase):
    def test_installer_only_writes_inside_the_work_folder_and_never_mcp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / 'work'
            project.mkdir()
            with redirect_stdout(io.StringIO()):
                self.assertEqual(ins.main(['--project', str(project), '--tool', 'claude', '--apply']), 0)
            created = {p.relative_to(project).as_posix() for p in project.rglob('*') if p.is_file()}
            self.assertNotIn('.mcp.json', created)
            self.assertFalse(any(name.endswith('.claude.json') for name in created))
            allowed = {'.claude/skills/book-tutor/SKILL.md', '.claude/settings.local.json', 'CLAUDE.local.md', '.gitignore', '.book-tutor-state/install.json'}
            self.assertLessEqual(created, allowed)


class EncodingSafety(unittest.TestCase):
    def _python_sources(self):
        for f in (ROOT / 'chapters').rglob('*.py'):
            if any(part in ('node_modules', '__pycache__', '.venv') for part in f.parts):
                continue
            yield f

    def test_text_file_operations_name_their_encoding(self):
        missing = []
        for f in self._python_sources():
            try:
                tree = ast.parse(f.read_text(encoding='utf-8'))
            except (SyntaxError, UnicodeDecodeError):
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, 'id', None)
                if name not in ('read_text', 'write_text', 'open'):
                    continue
                if name == 'open' and isinstance(func, ast.Attribute) and ast.unparse(func.value) in ('os', 'webbrowser', 'io', 'zipfile', 'tarfile', 'gzip', 'opener', 'urllib.request', 'Image', 'img'):
                    continue
                mode = None
                if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                    mode = node.args[1].value
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str) and name == 'open' and isinstance(func, ast.Attribute):
                    mode = node.args[0].value
                for kw in node.keywords:
                    if kw.arg == 'mode' and isinstance(kw.value, ast.Constant):
                        mode = kw.value.value
                if isinstance(mode, str) and 'b' in mode:
                    continue
                if name == 'open' and not isinstance(func, ast.Attribute) and not node.args:
                    continue
                if not any(kw.arg == 'encoding' for kw in node.keywords):
                    missing.append(f'{f.relative_to(ROOT).as_posix()}:{node.lineno}')
        self.assertEqual(missing, [], 'text file operation without encoding="utf-8"')

    def test_no_windows_incompatible_main_module_check(self):
        bad = re.compile(r'import\.meta\.url\s*===?\s*[`"\']file://')
        found = [f.relative_to(ROOT).as_posix() for f in (ROOT / 'chapters').rglob('*.mjs') if 'node_modules' not in f.parts and bad.search(f.read_text(encoding='utf-8'))]
        self.assertEqual(found, [], 'use pathToFileURL(process.argv[1]).href instead of file://${argv[1]}')


if __name__ == '__main__':
    unittest.main()
