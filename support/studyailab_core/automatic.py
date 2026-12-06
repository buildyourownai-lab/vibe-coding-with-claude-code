"""Local cursor and reports for an explicit, host-driven book run."""
from contextlib import contextmanager
from datetime import datetime, timezone
import os
import tempfile

from .core import Invalid, Project, digest, parse_json, read_file, read_json, require, safe_path

STATE = ".studyailab/automatic.json"
REPORTS = ".studyailab/automatic-reports"
MODES = {"chapter", "part", "book"}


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

    def scope_end(self, chapter, mode):
        if mode == "chapter":
            return chapter
        if mode == "book":
            return self.chapters[-1]
        return next(part[-1] for part in self.parts if chapter in part)

    def describe(self, state):
        if state is None:
            return {"status": "not_started"}
        chapter = state["chapter"]
        pending = None
        if chapter and chapter <= state["end"]:
            pending = {"chapter": chapter, "project": self.bundle.chapter(chapter)["project"],
                       **self.steps[chapter][state["index"]]}
        latest = state["history"][-1] if state["history"] else None
        changed = []
        last_files = next((row["outputs"] for row in reversed(state["history"]) if row["outputs"]), {})
        if last_files:
            for path, expected in last_files.items():
                try:
                    actual = digest(read_file(self.root, path, limit=128 * 1024 * 1024))
                except (Invalid, OSError):
                    actual = None
                if actual != expected:
                    changed.append(path)
        return {"status": (latest["status"] if pending and latest and latest["status"] in {"failed", "waiting"}
                           else "ready" if pending else "scope_finished"),
                "mode": state["mode"], "end": state["end"], "pending": pending, "next_chapter": chapter,
                "recheck_outputs": changed,
                "last_receipt": latest,
                "reports": [f"{REPORTS}/{cid}.md" for cid in sorted({row["chapter"] for row in state["history"]})],
                "outcomes": state["outcomes"]}

    def status(self):
        return self.describe(self.load())

    def start(self, chapter, mode, step=None):
        require(chapter in self.chapters and mode in MODES, "Invalid starting chapter or scope")
        self.parent_project(chapter)
        with self.lock():
            state = self.load()
            end = self.scope_end(chapter, mode)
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
            self.save(state)
        return self.describe(state)

    def record(self, chapter, step_id, workspace, receipt):
        require(isinstance(receipt, dict) and set(receipt) <= {"status", "summary", "runs", "outputs"},
                "Use a redacted receipt")
        status = receipt["status"]
        require(status in {"confirmed", "waiting", "failed", "skipped", "reading-only"}, "Unknown step status")
        summary = line(receipt["summary"], 500)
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
            fingerprints[relative_path] = digest(read_file(self.root, relative_path, limit=128 * 1024 * 1024))
        with self.lock():
            state = self.load()
            require(state is not None and chapter == state["chapter"] and chapter <= state["end"],
                    "Chapter is outside the active scope")
            step = self.steps[chapter][state["index"]]
            require(step_id == step["id"], "The receipt is not for the pending step")
            require(status != "skipped" or step["kind"] == "conditional", "Only a conditional step can be skipped")
            require(status != "reading-only" or chapter == "17", "Reading-only is available in chapter 17")
            state["history"].append({"chapter": chapter, "step": step_id, "status": status,
                                     "summary": summary, "runs": runs, "outputs": fingerprints, "at": now()})
            if status in {"confirmed", "skipped", "reading-only"}:
                if step["kind"] == "close" or status == "reading-only":
                    state["outcomes"][chapter] = status
                    offset = self.chapters.index(chapter) + 1
                    state["chapter"] = self.chapters[offset] if offset < len(self.chapters) else None
                    state["index"] = 0
                else:
                    state["index"] += 1
            self.save(state)
        return self.describe(state)

    def save(self, state):
        self.project.atomic_write(STATE, state)
        self.reports(state)

    def reports(self, state):
        outcomes = state["outcomes"]
        index = ["# 자동 진행 보고서", "", f"책 판본 SHA-256: `{self.revision}`", ""]
        labels = {"confirmed": "확인", "waiting": "대기", "failed": "실패", "skipped": "조건에 해당하지 않음",
                  "reading-only": "읽기 완료 · iPhone 실행 미확인"}
        chapters = sorted({row["chapter"] for row in state["history"]})
        for chapter in chapters:
            directory = self.bundle.chapter(chapter)["project"]
            records = [row for row in state["history"] if row["chapter"] == chapter]
            outcome = labels[outcomes[chapter]] if chapter in outcomes else f"진행 중 · {labels[records[-1]['status']]}"
            rows = [f"# {int(chapter)}장 자동 진행 보고서", "", f"작업 폴더: `{directory}`",
                    f"상태: {outcome}", "", "기록은 자동 진행에 넘긴 단계부터 포함합니다.", ""]
            for row in records:
                rows += [f"## {row['step']} · {labels[row['status']]}", "", row["summary"], ""]
                for run in row["runs"]:
                    rows.append(f"- 명령: {run['command']} (종료 코드 {run['exit_code']})")
                for path, value in row["outputs"].items():
                    rows.append(f"- 확인 파일: `{path}` · SHA-256 `{value}`")
                rows.append("")
            write_report(self.root, f"{REPORTS}/{chapter}.md", "\n".join(rows))
            index.append(f"- [{int(chapter)}장](./{chapter}.md) · {outcome}")
        pending = state["chapter"]
        if pending and pending <= state["end"]:
            step = self.steps[pending][state["index"]]["id"]
            index += ["", f"다시 시작할 곳: {int(pending)}장 `{step}`"]
        write_report(self.root, f"{REPORTS}/README.md", "\n".join(index) + "\n")
