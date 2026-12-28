"""Test stop boundaries, interrupted receipts, workspaces and local reports."""
import json
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studyailab_core.automatic import Automatic, FIRST_LOOKUP, OFFICIAL_MCP, PREREQUISITES, inspect_environment, service_result
from studyailab_core.core import Invalid


class FixtureBundle:
    def __init__(self):
        self.manifest = {"book_id": "develop", "bundle_sha256": "a" * 64,
                         "chapter_ids": [f"{n:02}" for n in range(1, 21)]}

    def payload(self, path):
        if path == PREREQUISITES:
            return json.dumps(self.files[path]).encode()
        if path != "part-sources.json":
            raise AssertionError(path)
        return json.dumps({"parts": [{"chapters": list(range(start, end + 1))}
                                      for start, end in [(1, 5), (6, 8), (9, 14), (15, 17), (18, 20)]]}).encode()

    def chapter(self, chapter):
        n = int(chapter)
        project = ("movie-report" if n <= 5 else "apartment-explorer" if n <= 8
                   else "ai-stock-briefing" if n <= 17 else "ai-shorts-maker")
        return {"project": project, "automatic_steps": [
            {"id": f"P{chapter}-01", "kind": "prompt"},
            {"id": "P15-02", "kind": "prompt"} if n == 17 else
            {"id": f"R{chapter}-01", "kind": "reader", "instruction": "Check evidence"},
            {"id": f"P{chapter}-02", "kind": "conditional"},
            {"id": f"END-{chapter}", "kind": "close"},
        ]}


class AutomaticTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for folder in ("movie-report", "apartment-explorer", "ai-stock-briefing", "ai-shorts-maker"):
            (self.root / folder).mkdir()
        self.bundle = FixtureBundle()
        self.auto = Automatic(self.bundle, self.root)

    def record(self, status="confirmed", **fields):
        pending = self.auto.status()["pending"]
        return self.auto.record(pending["chapter"], pending["id"], self.root / pending["project"],
                                {"status": status, "summary": "Observed result", **fields})

    def finish_chapter(self):
        chapter = self.auto.status()["pending"]["chapter"]
        while self.auto.status()["pending"] and self.auto.status()["pending"]["chapter"] == chapter:
            next_step = self.auto.status()["pending"]
            self.record("skipped" if next_step["kind"] == "conditional" else "confirmed")

    def test_windows_receipt_does_not_relax_bundle_validation(self):
        from studyailab import read_receipt
        from studyailab_core.core import parse_json
        path = self.root / "receipt.json"
        for newline in (b"\n", b"\r\n"):
            path.write_bytes(b'{"status":"confirmed"}' + newline)
            self.assertEqual(read_receipt(self.root, path.name)["status"], "confirmed")
        with self.assertRaises(Invalid):
            parse_json(path.read_bytes())
        for data in (b'{"a":1,"a":2}\r\n', b'{}\r'):
            path.write_bytes(data)
            with self.assertRaises(Invalid):
                read_receipt(self.root, path.name)

    def test_deferred_workbook_check_is_never_reported_as_confirmed(self):
        self.auto.start("01", "part", "R01-01")
        self.assertEqual(self.record("waiting")["pending"]["id"], "R01-01")
        self.assertEqual(self.record("deferred")["pending"]["id"], "P01-02")
        with self.assertRaises(Invalid):
            self.record("deferred")
        self.finish_chapter()
        self.assertEqual(self.auto.status()["outcomes"]["01"], "deferred")
        report = (self.root / ".studyailab/automatic-reports/01.md").read_text(encoding="utf-8")
        self.assertIn("상태: 보고서 화면 미확인", report)
        self.record()
        with self.assertRaises(Invalid):
            self.record("deferred")

    def test_midchapter_scope_stops_at_current_chapter(self):
        state = self.auto.start("02", "chapter", "R02-01")
        self.assertEqual(state["pending"]["id"], "R02-01")
        self.finish_chapter()
        self.assertEqual(self.auto.status()["status"], "scope_finished")
        report = (self.root / ".studyailab/automatic-reports/02.md").read_text(encoding="utf-8")
        self.assertIn("R02-01", report)
        self.assertIn("## 만든 것과 확인 상태\n\nObserved result", report)
        self.assertLess(report.index("## 만든 것과 확인 상태"), report.index("## R02-01"))
        self.assertNotIn("P02-01", report)

    def test_same_midchapter_position_stops_at_part_and_can_extend_into_book(self):
        self.assertEqual(self.auto.start("02", "part", "R02-01")["end"], "05")
        for _ in range(4):
            self.finish_chapter()
        self.assertEqual(list(self.auto.status()["outcomes"]), ["02", "03", "04", "05"])
        self.assertIsNone(self.auto.status()["pending"])
        before = (self.root / ".studyailab/automatic-reports/05.md").read_bytes()
        state = self.auto.start("06", "book")
        self.assertEqual(state["pending"]["project"], "apartment-explorer")
        self.assertEqual(state["end"], "20")
        self.assertEqual((self.root / ".studyailab/automatic-reports/05.md").read_bytes(), before)

    def test_book_crosses_boundary_without_advancing_in_wrong_workspace(self):
        self.auto.start("02", "book", "R02-01")
        for _ in range(4):
            self.finish_chapter()
        self.assertEqual(self.auto.status()["pending"]["chapter"], "06")
        with self.assertRaises(Invalid):
            self.auto.record("06", "P06-01", self.root / "movie-report",
                             {"status": "confirmed", "summary": "Wrong workspace"})
        self.assertEqual(self.auto.status()["pending"]["id"], "P06-01")

    def test_specified_chapter_starts_at_pending_step_and_stops_after_its_close(self):
        state = self.auto.start("02", "chapter", "R02-01", end_chapter="04")
        self.assertEqual((state["pending"]["id"], state["end"]), ("R02-01", "04"))
        for _ in range(3):
            self.finish_chapter()
        state = Automatic(self.bundle, self.root).status()
        self.assertEqual(list(state["outcomes"]), ["02", "03", "04"])
        self.assertEqual(state["next_chapter"], "05")
        self.assertIsNone(state["pending"])
        index = (self.root / ".studyailab/automatic-reports/README.md").read_text(encoding="utf-8")
        self.assertIn("자동 실행 종료 지점: 4장", index)

    def test_specified_part_stops_at_its_last_chapter_and_rejects_later_receipts(self):
        self.assertEqual(self.auto.start("04", "part", end_part=2)["end"], "08")
        for _ in range(5):
            self.finish_chapter()
        self.assertEqual(self.auto.status()["next_chapter"], "09")
        self.assertIsNone(self.auto.status()["pending"])
        with self.assertRaises(Invalid):
            self.auto.record("09", "P09-01", self.root / "ai-stock-briefing",
                             {"status": "confirmed", "summary": "Outside selected PART"})

    def test_invalid_targets_cannot_change_progress_and_retargeting_preserves_waiting_step(self):
        self.auto.start("06", "part", "R06-01")
        self.record("waiting")
        before = self.auto.load()
        for mode, options in (
            ("chapter", {"end_chapter": "05"}),
            ("chapter", {"end_chapter": "21"}),
            ("chapter", {"end_part": 3}),
            ("part", {"end_part": 1}),
            ("part", {"end_part": 0}),
            ("part", {"end_part": 6}),
            ("part", {"end_part": True}),
            ("part", {"end_chapter": "10"}),
            ("book", {"end_chapter": "20"}),
        ):
            with self.subTest(mode=mode, options=options), self.assertRaises(Invalid):
                self.auto.start("06", mode, **options)
        with self.assertRaises(Invalid):
            self.auto.start("07", "chapter", end_chapter="10")
        self.assertEqual(self.auto.load(), before)
        state = self.auto.start("06", "part", end_part=3)
        self.assertEqual((state["status"], state["pending"]["id"], state["end"]), ("waiting", "R06-01", "14"))
        with self.assertRaises(Invalid):
            self.auto.start("06", "chapter", "P06-01", end_chapter="06")
        state = self.auto.start("06", "chapter", end_chapter="06")
        self.assertEqual((state["status"], state["pending"]["id"], state["end"]), ("waiting", "R06-01", "06"))
        self.assertEqual(self.auto.load()["history"], before["history"])

    def test_accepts_verified_manual_position_after_previous_scope_ends(self):
        self.auto.start("01", "chapter")
        self.finish_chapter()
        state = self.auto.start("03", "part", "R03-01")
        self.assertEqual(state["pending"]["id"], "R03-01")
        self.assertEqual(state["outcomes"], {"01": "confirmed"})

    def test_wait_failure_and_actual_command_on_resume_are_reported(self):
        self.auto.start("02", "chapter", "R02-01")
        self.assertEqual(self.record("waiting")["status"], "waiting")
        self.auto = Automatic(self.bundle, self.root)
        self.assertEqual(self.auto.status()["pending"]["id"], "R02-01")
        failed = subprocess.run([sys.executable, "-c", "raise SystemExit(1)"], check=False)
        self.assertEqual(self.record("failed", runs=[{"command": "python -c 'raise SystemExit(1)'",
                                                      "exit_code": failed.returncode}])["status"], "failed")
        success = subprocess.run([sys.executable, "-c", "assert True"], check=False)
        self.record(runs=[{"command": "python -c 'assert True'", "exit_code": success.returncode}])
        self.finish_chapter()
        report = (self.root / ".studyailab/automatic-reports/02.md").read_text(encoding="utf-8")
        self.assertIn("종료 코드 1", report)
        self.assertIn("종료 코드 0", report)

    def test_required_gates_cannot_be_skipped_and_stale_receipts_are_rejected(self):
        self.auto.start("02", "part", "R02-01")
        with self.assertRaises(Invalid):
            self.record("skipped")
        self.record()
        with self.assertRaises(Invalid):
            self.auto.record("02", "R02-01", self.root / "movie-report",
                             {"status": "confirmed", "summary": "Repeated receipt"})
        with self.assertRaises(Invalid):
            self.auto.start("02", "part", "END-02")

    def test_artifact_changes_flag_recheck_even_after_waiting_receipt(self):
        self.auto.start("02", "part")
        output = self.root / "movie-report/result.txt"
        output.write_text("before")
        self.record(outputs=["result.txt"])
        self.record("waiting")
        output.write_text("after")
        self.assertEqual(self.auto.status()["recheck_outputs"], ["movie-report/result.txt"])

    def test_preparation_previews_stay_within_scope_and_only_flag_current_step(self):
        self.bundle.files = {PREREQUISITES: [
            {"chapter": "08", "step": "R08-01"},
            {"chapter": "09", "step": "R09-01"},
        ]}
        self.auto = Automatic(self.bundle, self.root)
        state = self.auto.start("08", "part")
        self.assertEqual(state["reader_preparation"], [
            {"chapter": "08", "step": "R08-01", "needed_now": False},
        ])
        state = self.record()
        self.assertTrue(state["reader_preparation"][0]["needed_now"])
        self.assertEqual(self.record()["reader_preparation"], [])

    def test_book_previews_only_the_current_part_then_the_next_part(self):
        self.bundle.files = {PREREQUISITES: [
            {"chapter": "06", "step": "R06-01"},
            {"chapter": "08", "step": "R08-01"},
            {"chapter": "09", "step": "R09-01"},
        ]}
        self.auto = Automatic(self.bundle, self.root)
        state = self.auto.start("05", "book", "END-05")
        self.assertEqual(state["reader_preparation"], [])
        self.assertEqual([item["chapter"] for item in self.record()["reader_preparation"]], ["06", "08"])
        self.assertEqual(self.auto.start("06", "chapter")["reader_preparation"], [
            {"chapter": "06", "step": "R06-01", "needed_now": False},
        ])

    def test_specified_targets_preview_only_current_part_up_to_selected_end(self):
        self.bundle.files = {PREREQUISITES: [
            {"chapter": "06", "step": "R06-01"},
            {"chapter": "08", "step": "R08-01"},
            {"chapter": "09", "step": "R09-01"},
        ]}
        self.auto = Automatic(self.bundle, self.root)
        state = self.auto.start("05", "part", "END-05", end_part=3)
        self.assertEqual(state["reader_preparation"], [])
        self.assertEqual([item["chapter"] for item in self.record()["reader_preparation"]], ["06", "08"])
        state = self.auto.start("06", "chapter", end_chapter="07")
        self.assertEqual([item["chapter"] for item in state["reader_preparation"]], ["06"])

    def test_result_links_keep_primary_output_and_mark_stale_outputs(self):
        self.auto.start("02", "chapter")
        report = self.root / "movie-report/result.xlsx"
        helper = self.root / "movie-report/test.py"
        report.write_text("reported")
        helper.write_text("helper")
        self.record(outputs=["result.xlsx"])
        self.record(outputs=["test.py"])
        path = self.root / ".studyailab/automatic-reports/README.md"
        self.assertIn("[movie-report/result.xlsx]", path.read_text(encoding="utf-8"))
        report.write_text("changed")
        helper.unlink()
        self.assertCountEqual(self.auto.status()["recheck_outputs"],
                              ["movie-report/result.xlsx", "movie-report/test.py"])
        body = path.read_text(encoding="utf-8")
        self.assertIn("result.xlsx` · 파일이 바뀌었거나 없어 재확인 필요", body)
        self.assertIn("test.py` · 파일이 바뀌었거나 없어 재확인 필요", body)
        self.assertNotIn("[movie-report/result.xlsx]", body)

    def test_reused_result_path_is_checked_against_each_chapter_receipt(self):
        self.auto.start("02", "part", "END-02")
        report = self.root / "movie-report/result.xlsx"
        report.write_text("chapter two")
        self.record(outputs=["result.xlsx"])
        report.write_text("chapter three")
        self.record(outputs=["result.xlsx"])
        reports = self.root / ".studyailab/automatic-reports"
        self.assertIn("재확인 필요", (reports / "02.md").read_text(encoding="utf-8"))
        self.assertIn("[movie-report/result.xlsx]", (reports / "03.md").read_text(encoding="utf-8"))

    def test_chapter_8_requires_fresh_deployed_browser_checks_on_close(self):
        self.bundle.files = {PREREQUISITES: [{"chapter": "08", "step": "R08-01"}]}
        self.auto = Automatic(self.bundle, self.root)
        self.auto.start("08", "chapter")
        local = {"kind": "local", "url": "http://127.0.0.1:8000",
                 "checks": ["page", "search"], "restart": "python app.py"}
        deployed = {"kind": "deployed", "url": "https://older.example.org",
                    "checks": ["page", "search", "trades"]}
        newer = {**deployed, "url": "https://newer.example.org", "checks": []}
        self.record(service=local)
        self.record(service=deployed)
        self.record("skipped")
        self.record("failed", service=newer)
        index = self.root / ".studyailab/automatic-reports/README.md"
        body = index.read_text(encoding="utf-8")
        self.assertIn("로컬 검색 확인 · 배포 확인 대기", body)
        self.assertIn("python app.py", body)
        self.assertNotIn(deployed["url"], body)
        self.assertIn(newer["url"], body)
        for incomplete in ({}, {"service": local}, {"service": {**newer, "checks": ["page"]}}):
            with self.assertRaises(Invalid):
                self.record(**incomplete)
        state = self.record(service={**newer, "checks": deployed["checks"]})
        self.assertEqual(state["outcomes"], {"08": "confirmed"})
        body = index.read_text(encoding="utf-8")
        self.assertIn(f"]({newer['url']})", body)
        self.assertIn(f"]({local['url']})", body)

    def test_deployed_service_url_rejects_credentials_query_fragment_and_private_ip(self):
        for url in ("https://user:pass@example.org", "https://example.org?a=1",
                    "https://example.org#details", "https://192.168.0.1",
                    "http://example.org"):
            with self.subTest(url=url), self.assertRaises(Invalid):
                service_result({"kind": "deployed", "url": url, "checks": ["page"]})

    def test_reading_only_and_book_final_stop(self):
        self.auto.start("17", "book")
        with self.assertRaises(Invalid):
            self.record("reading-only")
        self.record()
        state = self.record("reading-only")
        self.assertEqual(state["outcomes"]["17"], "reading-only")
        self.assertEqual(state["pending"]["chapter"], "18")
        for _ in range(3):
            self.finish_chapter()
        state = self.auto.status()
        self.assertIsNone(state["pending"])
        self.assertEqual(state["outcomes"]["20"], "confirmed")
        self.assertEqual(state["status"], "scope_finished")

    def test_record_stays_pinned_to_original_bundle(self):
        self.auto.start("01", "book")
        self.bundle.manifest["bundle_sha256"] = "b" * 64
        with self.assertRaises(Invalid):
            Automatic(self.bundle, self.root).status()

    def write_preparation(self, stage, **values):
        state = {"schema_version": 1, "mode": "prepare", "platform": "windows",
                 "architecture": "x64", "stage": stage, "summary": "Prepared locally", **values}
        path = self.root / ".studyailab/environment.json"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"\xef\xbb\xbf" + json.dumps(state, indent=2).replace("\n", "\r\n").encode())

    def test_preparation_receipt_survives_native_windows_encoding_and_blocks_premature_start(self):
        self.auto.start("01", "book")
        self.write_preparation("restart")
        receipt = self.root / ".studyailab/environment.json"
        self.assertEqual(inspect_environment(self.root)["stage"], "restart")
        receipt.write_bytes(receipt.read_bytes().decode("utf-8-sig").encode("utf-16"))
        report = inspect_environment(self.root, apply=True)
        self.assertEqual(report["stage"], "restart")
        self.assertTrue((self.root / report["report"]).is_file())
        with self.assertRaises(Invalid):
            self.auto.start("01", "book")
        with self.assertRaises(Invalid):
            self.record()
        self.assertEqual(self.auto.status()["pending"]["id"], "P01-01")

    @patch("studyailab_core.automatic.platform.system", return_value="Windows")
    @patch("studyailab_core.automatic.subprocess.run")
    def test_ready_receipt_rechecks_git_and_requires_canonical_lookup(self, git, _system):
        git.return_value = subprocess.CompletedProcess(["git", "--version"], 0, b"git version 2.50.1\n", b"")
        self.write_preparation("ready", lookup=FIRST_LOOKUP, mcp=OFFICIAL_MCP, git_version="git version 2.50.1")
        result = inspect_environment(self.root, apply=True)
        self.assertEqual(result["status"], "ready")
        self.assertIsNone(self.auto.status().get("pending"))
        self.assertEqual(self.auto.start("01", "book")["end"], "20")
        self.assertIn("실습 환경 준비", (self.root / ".studyailab/automatic-reports/README.md").read_text(encoding="utf-8"))
        self.write_preparation("ready", lookup={**FIRST_LOOKUP, "text": "wrong"}, mcp=OFFICIAL_MCP,
                               git_version="git version 2.50.1")
        with self.assertRaises(Invalid):
            inspect_environment(self.root)

    @patch("studyailab_core.automatic.platform.system", return_value="Darwin")
    def test_native_windows_receipt_cannot_resume_in_a_different_host(self, _system):
        self.write_preparation("ready", lookup=FIRST_LOOKUP, mcp=OFFICIAL_MCP, git_version="git version 2.50.1")
        with self.assertRaises(Invalid):
            inspect_environment(self.root)

    def test_linked_windows_preparation_directory_is_rejected(self):
        self.write_preparation("restart")
        directory = self.root / ".studyailab"
        lstat = Path.lstat

        def with_reparse_point(path):
            result = lstat(path)
            if path == directory:
                return SimpleNamespace(st_mode=result.st_mode, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
            return result

        with patch.object(Path, "lstat", with_reparse_point):
            with self.assertRaises(Invalid):
                inspect_environment(self.root, apply=True)


if __name__ == "__main__":
    unittest.main()
