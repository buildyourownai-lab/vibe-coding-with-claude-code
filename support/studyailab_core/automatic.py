"""Local cursor and reports for an explicit, host-driven book run."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from ipaddress import ip_address
from urllib.parse import quote, urlsplit
import os
import platform
import stat
import subprocess
import tempfile

from .core import Invalid, Project, parse_json, read_file, read_json, require, safe_path as checked_path

STATE = ".studyailab/automatic.json"
REPORTS = ".studyailab/automatic-reports"
MODES = {"chapter", "part", "book"}
ENVIRONMENT = ".studyailab/environment.json"
PROJECTS = ("movie-report", "apartment-explorer", "ai-stock-briefing", "ai-shorts-maker")
FIRST_LOOKUP = {"text": "1장 시작해.", "source": "https://www.studyailab.com/dev/01#P01-01"}
OFFICIAL_MCP = {"name": "studyailab", "url": "https://mcp.studyailab.com", "scope": "user"}
PREREQUISITES = "guidance/automatic-preparation.json"
APARTMENT_CHECKS = {"page", "search", "trades"}


def safe_path(root, name, allow_state=False):
    target = checked_path(root, name, allow_state)
    for component in (target, *target.parents):
        try:
            attributes = getattr(component.lstat(), "st_file_attributes", 0)
        except FileNotFoundError:
            continue
        require(not attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, "Linked Windows path is unavailable")
    return target


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_report(root, name, body):
    target = safe_path(root, name, True)
    target.parent.mkdir(parents=True, exist_ok=True)
    safe_path(root, name, True)
    fd, temp = tempfile.mkstemp(prefix=".pending-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(body.encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, target)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def line(value, limit):
    require(isinstance(value, str) and 0 < len(value) <= limit
            and bool(value.strip()) and all(char.isprintable() for char in value),
            "Expected a short redacted line")
    return value.strip()


def service_result(value):
    require(isinstance(value, dict) and set(value) <= {"kind", "url", "checks", "restart"},
            "Invalid service result")
    kind = value["kind"]
    url = line(value["url"], 1000)
    require(not any(char.isspace() or char in "<>\\()" for char in url), "Invalid service URL")
    address = urlsplit(url)
    require(address.hostname and not address.username and address.password is None
            and not address.query and not address.fragment and "?" not in url and "#" not in url,
            "Use a redacted service URL")
    require(address.port is None or address.port > 0, "Invalid service port")
    host = address.hostname.lower()
    loopback = host in {"localhost", "127.0.0.1", "::1"}
    if kind == "local":
        require(loopback and address.scheme in {"http", "https"}, "Use the verified loopback URL")
    else:
        require(kind == "deployed" and address.scheme == "https" and not loopback and "." in host,
                "Use the verified public HTTPS URL")
        try:
            literal_address = ip_address(host)
        except ValueError:
            require(not host.endswith((".localhost", ".local", ".internal")), "Use a public hostname")
        else:
            require(literal_address.is_global, "Use a public address")
    checks = value.get("checks")
    require(isinstance(checks, list) and len(checks) <= 10, "List the observed browser checks")
    checks = [line(check, 80) for check in checks]
    require(len(set(checks)) == len(checks) and (not checks or "page" in checks),
            "Missing browser page check")
    result = {"kind": kind, "url": url, "checks": checks}
    if kind == "local":
        result["restart"] = line(value.get("restart"), 1000)
    else:
        require("restart" not in value, "Restart command applies to local services")
    return result


def output_digest(root, name):
    path = safe_path(root, name)
    require(path.is_file(), "Missing output file")
    checksum = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def summary_files(records):
    files = {}
    for row in reversed(records):
        for path, expected in row["outputs"].items():
            files.setdefault(path, expected)
    priority = (".xlsx", ".mp4", ".mov", ".apk", ".aab", ".pdf")
    return {path: files[path] for path in sorted(files, key=lambda name: not name.lower().endswith(priority))[:3]}


def observed_services(records):
    latest = {}
    for row in records:
        service = row.get("service")
        if service:
            latest[service["kind"]] = row
    return latest


def inspect_environment(root, apply=False):
    """Read the native bootstrap record and optionally produce its local report."""
    if not safe_path(root, ENVIRONMENT, True).exists():
        require(not apply, "No environment record to report")
        return {"status": "not_started"}
    raw = read_file(root, ENVIRONMENT, True, limit=65536)
    # Native Windows PowerShell writers can emit UTF-8 or UTF-16 with a BOM.
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        raw = raw.decode("utf-16").encode("utf-8")
    state = parse_json(raw.removeprefix(b"\xef\xbb\xbf").replace(b"\r\n", b"\n"))
    require(isinstance(state, dict) and state.get("schema_version") == 1
            and state.get("mode") in {"prepare", "book"}
            and state.get("platform") in {"windows", "macos", "wsl"}
            and state.get("stage") in {"folders", "git", "mcp", "restart", "ready"},
            "Invalid environment record")
    architecture = line(state["architecture"], 50)
    summary = line(state["summary"], 500)
    steps = state.get("steps", [])
    require(isinstance(steps, list) and len(steps) <= 50, "Invalid environment steps")
    entries = []
    for step in steps:
        require(isinstance(step, dict) and step.get("status") in {"confirmed", "waiting", "failed"},
                "Invalid environment step")
        entry = {"name": line(step["name"], 120), "status": step["status"], "result": line(step["result"], 500)}
        if "command" in step:
            entry["command"] = line(step["command"], 1000)
        entries.append(entry)
    stage = state["stage"]
    status = "pending"
    git_version = None
    if stage == "ready":
        system = platform.system()
        actual_platform = {"Windows": "windows", "Darwin": "macos"}.get(system)
        if system == "Linux" and ("microsoft" in platform.release().lower() or os.environ.get("WSL_DISTRO_NAME")):
            actual_platform = "wsl"
        require(actual_platform == state["platform"], "Recheck environment in the current Code shell")
        require(all(safe_path(root, folder).is_dir() for folder in PROJECTS), "Prepared project folder is missing")
        require(state.get("lookup") == FIRST_LOOKUP and state.get("mcp") == OFFICIAL_MCP,
                "Missing the official MCP registration and lookup observations")
        require(line(state.get("git_version"), 150).startswith("git version "), "Missing Git version observation")
        result = subprocess.run(["git", "--version"], cwd=root / "movie-report", capture_output=True, timeout=5)
        require(result.returncode == 0 and result.stdout.startswith(b"git version "), "Git cannot run in this environment")
        git_version = line(result.stdout.decode("utf-8").strip(), 150)
        status = "ready"
    reply = {"status": status, "mode": state["mode"], "stage": stage, "platform": state["platform"],
             "architecture": architecture, "summary": summary}
    if git_version:
        reply["git_version"] = git_version
    if apply:
        labels = {"confirmed": "확인", "waiting": "대기", "failed": "실패"}
        rows = ["# 실습 환경 준비 보고서", "", f"- 환경: {state['platform']} · {architecture}",
                f"- 상태: {'준비 완료' if status == 'ready' else '준비 중'}", "", summary, ""]
        for entry in entries:
            rows.append(f"- {entry['name']} · {labels[entry['status']]} · {entry['result']}")
            if "command" in entry:
                rows.append(f"  - 명령: {entry['command']}")
        if git_version:
            rows += ["", f"- 다시 확인한 Git: {git_version}", f"- MCP 조회 출처: {FIRST_LOOKUP['source']}"]
        report = f"{REPORTS}/preparation.md"
        write_report(root, report, "\n".join(rows) + "\n")
        reply["report"] = report
    return reply


class Automatic:
    def __init__(self, bundle, root):
        self.bundle = bundle
        self.project = Project(root)
        self.root = self.project.root
        self.revision = bundle.manifest["bundle_sha256"]
        self.chapters = list(bundle.manifest["chapter_ids"])
        require(bundle.manifest["book_id"] == "develop" and self.chapters == [f"{n:02}" for n in range(1, 21)],
                "Automatic mode requires the current development book")
        self.parts = [list(map(lambda n: f"{n:02}", part["chapters"]))
                      for part in parse_json(bundle.payload("part-sources.json"))["parts"]]
        require([chapter for part in self.parts for chapter in part] == self.chapters,
                "Invalid PART boundaries")
        self.steps = {}
        self.preparation = (parse_json(bundle.payload(PREREQUISITES))
                            if PREREQUISITES in getattr(bundle, "files", {}) else [])
        for chapter in self.chapters:
            contract = bundle.chapter(chapter)
            steps = contract.get("automatic_steps")
            require(isinstance(steps, list) and steps and steps[-1]["kind"] == "close"
                    and all(step["kind"] in {"prompt", "conditional", "reader"} for step in steps[:-1]),
                    "Missing automatic chapter steps")
            require(len({step["id"] for step in steps}) == len(steps), "Duplicate automatic step")
            self.steps[chapter] = steps

    @contextmanager
    def lock(self):
        safe_path(self.root, ".studyailab", True).mkdir(exist_ok=True)
        lock = safe_path(self.root, ".studyailab/automatic.lock", True)
        fd = os.open(lock, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "r+b") as stream:
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise Invalid("Automatic record busy; retry after the other caller finishes") from None
            yield

    def load(self):
        if not safe_path(self.root, STATE, True).exists():
            return None
        state = read_json(self.root, STATE, True)
        require(isinstance(state, dict) and state.get("schema_version") == 1
                and state.get("bundle_sha256") == self.revision, "Automatic record requires its pinned bundle")
        require(state["mode"] in MODES and state["end"] in self.chapters
                and (state["chapter"] is None or state["chapter"] in self.chapters)
                and type(state["index"]) is int and isinstance(state["history"], list),
                "Invalid automatic record")
        if state["chapter"]:
            require(0 <= state["index"] < len(self.steps[state["chapter"]]), "Invalid pending position")
        return state

    def parent_project(self, chapter):
        expected = self.bundle.chapter(chapter)["project"]
        directory = safe_path(self.root, expected)
        require(directory.is_dir(), "Prepared project folder is missing")
        return directory

    def scope_end(self, chapter, mode, *, end_chapter=None, end_part=None):
        require(end_chapter is None or mode == "chapter", "Ending chapter requires chapter mode")
        require(end_part is None or mode == "part", "Ending PART requires PART mode")
        if mode == "chapter":
            end = end_chapter if end_chapter is not None else chapter
            require(end in self.chapters, "Unknown ending chapter")
        elif mode == "book":
            return self.chapters[-1]
        elif end_part is None:
            return next(part[-1] for part in self.parts if chapter in part)
        else:
            require(type(end_part) is int and 1 <= end_part <= len(self.parts), "Unknown ending PART")
            end = self.parts[end_part - 1][-1]
        require(end >= chapter, "Ending chapter precedes the current chapter")
        return end

    def describe(self, state, changed=()):
        if state is None:
            return {"status": "not_started"}
        chapter = state["chapter"]
        pending = None
        if chapter and chapter <= state["end"]:
            pending = {"chapter": chapter, "project": self.bundle.chapter(chapter)["project"],
                       **self.steps[chapter][state["index"]]}
        latest = state["history"][-1] if state["history"] else None
        ready = self.preparation_for(state)
        return {"status": (latest["status"] if pending and latest and latest["status"] in {"failed", "waiting"}
                           else "ready" if pending else "scope_finished"),
                "mode": state["mode"], "end": state["end"], "pending": pending, "next_chapter": chapter,
                "recheck_outputs": list(changed),
                "last_receipt": latest,
                "reader_preparation": ready,
                "reports": [f"{REPORTS}/{cid}.md" for cid in sorted({row["chapter"] for row in state["history"]})],
                "outcomes": state["outcomes"]}

    def preparation_for(self, state):
        chapter = state["chapter"]
        if chapter is None or chapter > state["end"]:
            return []
        end = min(self.scope_end(chapter, "part"), state["end"])
        next_steps = {step["id"] for step in self.steps[chapter][state["index"]:]}
        return [{**item, "needed_now": item["chapter"] == chapter
                 and item["step"] == self.steps[chapter][state["index"]]["id"]}
                for item in self.preparation
                if chapter <= item["chapter"] <= end
                and (item["chapter"] != chapter or item["step"] in next_steps)]

    def status(self):
        if self.load() is None:
            return self.describe(None)
        with self.lock():
            state = self.load()
            return self.describe(state, self.reports(state))

    def start(self, chapter, mode, step=None, *, end_chapter=None, end_part=None):
        require(chapter in self.chapters and mode in MODES, "Invalid starting chapter or scope")
        end = self.scope_end(chapter, mode, end_chapter=end_chapter, end_part=end_part)
        require(inspect_environment(self.root)["status"] != "pending", "Complete the recorded environment preparation first")
        self.parent_project(chapter)
        with self.lock():
            state = self.load()
            if state is None:
                state = {"schema_version": 1, "bundle_sha256": self.revision, "history": [], "outcomes": {},
                         "chapter": chapter, "index": 0}
            elif state["chapter"] and state["chapter"] <= state["end"]:
                require(chapter == state["chapter"], "Resume at the recorded chapter")
                # A scope change must never move an active cursor backward or forward.
                if step:
                    require(self.steps[chapter][state["index"]]["id"] == step, "Resolve the recorded pending step first")
                step = None
            else:
                require(chapter > state["end"], "That automatic scope is already finished")
                # The user may have completed more steps manually after the previous scope ended.
                state.update(chapter=chapter, index=0)
            if step:
                index = next((i for i, row in enumerate(self.steps[chapter]) if row["id"] == step), None)
                require(index is not None, "Unknown starting step")
                state["index"] = index
            state.update(mode=mode, end=end)
            return self.save(state)

    def record(self, chapter, step_id, workspace, receipt):
        require(isinstance(receipt, dict) and set(receipt) <= {"status", "summary", "runs", "outputs", "service"},
                "Use a redacted receipt")
        status = receipt["status"]
        require(status in {"confirmed", "waiting", "failed", "skipped", "reading-only", "deferred"}, "Unknown step status")
        summary = line(receipt["summary"], 500)
        service = service_result(receipt["service"]) if "service" in receipt else None
        require(not service or status != "confirmed" or "page" in service["checks"],
                "A confirmed service requires an observed browser page")
        runs = receipt.get("runs", [])
        require(isinstance(runs, list) and len(runs) <= 20, "Invalid command list")
        for run in runs:
            require(isinstance(run, dict) and set(run) == {"command", "exit_code"}
                    and type(run["exit_code"]) is int, "Invalid command result")
            line(run["command"], 1000)
        outputs = receipt.get("outputs", [])
        require(isinstance(outputs, list) and len(outputs) <= 50, "Invalid output list")
        directory = self.parent_project(chapter)
        require(Project(workspace).root == directory, "Code workspace must match the current chapter")
        fingerprints = {}
        for path in outputs:
            relative_path = f"{directory.name}/{path}"
            fingerprints[relative_path] = output_digest(self.root, relative_path)
        with self.lock():
            require(inspect_environment(self.root)["status"] != "pending", "Complete the recorded environment preparation first")
            state = self.load()
            require(state is not None and chapter == state["chapter"] and chapter <= state["end"],
                    "Chapter is outside the active scope")
            step = self.steps[chapter][state["index"]]
            require(step_id == step["id"], "The receipt is not for the pending step")
            require(status != "skipped" or step["kind"] == "conditional", "Only a conditional step can be skipped")
            require(status != "deferred" or (chapter == "01" and step_id == "R01-01" and step["kind"] == "reader"),
                    "Only the chapter 1 workbook display check may be deferred")
            require(status != "reading-only" or (chapter == "17" and step_id == "P15-02"),
                    "Reading-only is available at chapter 17 step P15-02")
            entry = {"chapter": chapter, "step": step_id, "status": status,
                     "summary": summary, "runs": runs, "outputs": fingerprints, "at": now()}
            if service:
                entry["service"] = {**service, "at": entry["at"]}
            if self.preparation and chapter == "08" and step["kind"] == "close" and status == "confirmed":
                require(service and service["kind"] == "deployed" and APARTMENT_CHECKS.issubset(service["checks"]),
                        "Confirm search and trades at the deployed address before closing chapter 8")
            state["history"].append(entry)
            if status in {"confirmed", "skipped", "reading-only", "deferred"}:
                if step["kind"] == "close" or status == "reading-only":
                    deferred = chapter == "01" and any(row["step"] == "R01-01" and row["status"] == "deferred"
                                                       for row in state["history"])
                    state["outcomes"][chapter] = "deferred" if deferred else status
                    offset = self.chapters.index(chapter) + 1
                    state["chapter"] = self.chapters[offset] if offset < len(self.chapters) else None
                    state["index"] = 0
                else:
                    state["index"] += 1
            return self.save(state)

    def save(self, state):
        self.project.atomic_write(STATE, state)
        return self.describe(state, self.reports(state))

    def reports(self, state):
        outcomes = state["outcomes"]
        index = ["# 자동 실행 보고서", "", f"자동 실행 종료 지점: {int(state['end'])}장",
                 f"책 판본 SHA-256: `{self.revision}`", ""]
        if safe_path(self.root, f"{REPORTS}/preparation.md", True).is_file():
            index.append("- [실습 환경 준비](./preparation.md)")
        labels = {"confirmed": "확인", "waiting": "대기", "failed": "실패", "skipped": "조건에 해당하지 않음",
                  "reading-only": "읽기 완료 · iPhone 실행 미확인", "deferred": "보고서 화면 미확인"}
        by_chapter = {}
        for row in state["history"]:
            by_chapter.setdefault(row["chapter"], []).append(row)
        summaries = {chapter: summary_files(records) for chapter, records in by_chapter.items()}
        latest_outputs = next((row["outputs"] for row in reversed(state["history"]) if row["outputs"]), {})
        actual = {}
        changed = {}
        for outputs in [latest_outputs, *summaries.values()]:
            for path, expected in outputs.items():
                if path not in actual:
                    try:
                        actual[path] = output_digest(self.root, path)
                    except (Invalid, OSError):
                        actual[path] = None
                if actual[path] != expected:
                    changed[path] = None
        for chapter, records in sorted(by_chapter.items()):
            directory = self.bundle.chapter(chapter)["project"]
            outcome = labels[outcomes[chapter]] if chapter in outcomes else f"진행 중 · {labels[records[-1]['status']]}"
            rows = [f"# {int(chapter)}장 자동 실행 보고서", "", f"작업 폴더: `{directory}`",
                    f"상태: {outcome}", "", "기록은 자동 진행에 넘긴 단계부터 포함합니다.", ""]
            final_step = self.steps[chapter][-1]
            result = next((row for row in reversed(records)
                           if row["step"] == final_step["id"] or row["status"] == "reading-only"), None)
            if result:
                rows += ["## 만든 것과 확인 상태", "", result["summary"], ""]
            primary = self.result_links(records, chapter, summaries[chapter], actual)
            if primary:
                rows += ["## 결과물 열기", "", *primary, ""]
            for row in records:
                rows += [f"## {row['step']} · {labels[row['status']]}", ""]
                if row is not result:
                    rows += [row["summary"], ""]
                if service := row.get("service"):
                    checks = ", ".join(service["checks"]) or "확인 없음"
                    rows.append(f"- 웹 확인 기록: {service['url']} · {checks} · {service['at']}")
                for run in row["runs"]:
                    rows.append(f"- 명령: {run['command']} (종료 코드 {run['exit_code']})")
                for path, value in row["outputs"].items():
                    rows.append(f"- 확인 파일: `{path}` · SHA-256 `{value}`")
                rows.append("")
            write_report(self.root, f"{REPORTS}/{chapter}.md", "\n".join(rows))
            index.append(f"- [{int(chapter)}장](./{chapter}.md) · {outcome}")
            index.extend(f"  {item}" for item in primary)
        pending = state["chapter"]
        if pending and pending <= state["end"]:
            step = self.steps[pending][state["index"]]["id"]
            index += ["", f"다시 시작할 곳: {int(pending)}장 `{step}`"]
        write_report(self.root, f"{REPORTS}/README.md", "\n".join(index) + "\n")
        return changed

    def result_links(self, records, chapter, expected_files, actual_files):
        links = []
        services = observed_services(records)
        public = services.get("deployed")
        public_verified = bool(public and public["status"] == "confirmed" and
                               (chapter != "08" or APARTMENT_CHECKS.issubset(public["service"]["checks"])))
        check_names = {"page": "화면 열기", "search": "검색 결과", "trades": "거래 내역"}
        for kind in ("deployed", "local"):
            if kind not in services:
                continue
            row = services[kind]
            service = row["service"]
            checks = " · ".join(check_names.get(check, check) for check in service["checks"]) or "확인 없음"
            title = "아파트 찾기" if chapter == "08" else "서비스"
            if kind == "deployed":
                if public_verified:
                    links.append(f"- [{title} 웹 열기]({service['url']}) · 배포 확인")
                else:
                    links.append(f"- 배포 확인 대기 · {service['url']}")
            elif row["status"] == "confirmed":
                description = "로컬 실행 확인"
                if chapter == "08" and not public_verified:
                    description = ("로컬 검색 확인 · 배포 확인 대기" if "search" in service["checks"]
                                   else "로컬 화면 확인 · 배포 확인 대기")
                links.append(f"- [{title} 로컬에서 열기]({service['url']}) · {description}")
            else:
                links.append(f"- 로컬 실행 확인 대기 · {service['url']}")
            links.append(f"- 브라우저에서 확인한 동작: {checks} · 마지막 확인 {service['at']}")
            if kind == "local":
                links.append(f"- 다시 켜는 명령: {service['restart']}")

        for path, expected in expected_files.items():
            if actual_files[path] == expected:
                links.append(f"- [{path}](../../{quote(path)})")
            else:
                links.append(f"- `{path}` · 파일이 바뀌었거나 없어 재확인 필요")
        return links
