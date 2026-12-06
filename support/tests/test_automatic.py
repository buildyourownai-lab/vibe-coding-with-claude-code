"""Test stop boundaries, interrupted receipts, workspaces and local reports."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studyailab_core.automatic import Automatic
from studyailab_core.core import Invalid


class FixtureBundle:
    def __init__(self):
        self.manifest = {"book_id": "develop", "bundle_sha256": "a" * 64,
                         "chapter_ids": [f"{n:02}" for n in range(1, 21)]}

    def payload(self, path):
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

    def test_midchapter_scope_stops_at_current_chapter(self):
        state = self.auto.start("02", "chapter", "R02-01")
        self.assertEqual(state["pending"]["id"], "R02-01")
        self.finish_chapter()
        self.assertEqual(self.auto.status()["status"], "scope_finished")
        report = (self.root / ".studyailab/automatic-reports/02.md").read_text()
        self.assertIn("R02-01", report)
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
        report = (self.root / ".studyailab/automatic-reports/02.md").read_text()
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

    def test_reading_only_and_book_final_stop(self):
        self.auto.start("17", "book")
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


if __name__ == "__main__":
    unittest.main()
