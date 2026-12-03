"""Unit tests for tools/study.py (tracker) — run: python3 -m unittest discover -s tools/tests -v

Every test runs against a temporary progress file, bank and mocks folder (study.PROGRESS etc. are monkeypatched),
so the real progress/progress.json is never touched.
"""

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import study  # noqa: E402

BANK = {
    "topic": "kmaps",
    "title": "K-maps",
    "questions": [
        {"id": "kmaps-001", "type": "kmap", "points": 4, "difficulty": 1, "source": "quiz6", "tags": ["3var"],
         "prompt": "Reduce F(x,y,z) = Σ(1,2,3).",
         "figures": [{"kind": "kmap", "vars": ["x", "y", "z"], "cells": {"1": "1", "2": "1", "3": "1"}}],
         "parts": [{"id": "a", "prompt": "Minimal SOP", "points": 4, "answer_kind": "expr",
                    "config": {"vars": ["x", "y", "z"], "label": "F ="}, "answer": {"text": "x'z + x'y"},
                    "check": {"equiv": "x'z + x'y", "vars": ["x", "y", "z"]}, "rubric": "4 = minimal"}],
         "answer": "F = x'z + x'y", "rubric": ["full credit: minimal SOP"]},
        {"id": "kmaps-002", "type": "kmap", "points": 4, "difficulty": 3, "source": "final-f25", "tags": [],
         "prompt": "Old-final K-map.", "answer": "…", "rubric": ["…"]},
    ],
}
STRETCH = {
    "topic": "msi", "title": "MSI",
    "questions": [{"id": "msi-001", "type": "circuit", "points": 4, "difficulty": 3, "source": "final-s26", "tags": [],
                   "prompt": "Implement F with a 4-to-1 MUX.", "answer": "…", "rubric": ["…"]}],
}
MOCK = {"id": "mock-1", "title": "Mock 1", "minutes": 120, "points": 8,
        "questions": [dict(BANK["questions"][0], id="mock1-q1", topic="kmaps"),
                      dict(BANK["questions"][1], id="mock1-q2", topic="kmaps")]}


def run(*argv):
    """Run `study <argv>` in-process; returns (exit_code, stdout)."""
    out = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            study.main(list(argv))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    return code, out.getvalue()


class StudyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="studytest-"))
        (self.tmp / "bank").mkdir()
        (self.tmp / "mocks").mkdir()
        (self.tmp / "bank" / "kmaps.json").write_text(json.dumps(BANK), encoding="utf-8")
        (self.tmp / "bank" / "msi.json").write_text(json.dumps(STRETCH), encoding="utf-8")
        (self.tmp / "mocks" / "mock-1.json").write_text(json.dumps(MOCK), encoding="utf-8")
        self.saved = {k: getattr(study, k) for k in ("PROGRESS", "BANK_DIR", "MOCK_DIR", "CLOCK_FILE", "ANSWER_DIR",
                                                     "SCRATCH", "run_tool")}
        study.PROGRESS = self.tmp / "progress" / "progress.json"
        study.BANK_DIR = self.tmp / "bank"
        study.MOCK_DIR = self.tmp / "mocks"
        study.CLOCK_FILE = self.tmp / ".focus" / "clock.json"
        study.ANSWER_DIR = self.tmp / "answers"
        study.SCRATCH = self.tmp / "scratch"
        study.run_tool = lambda script, argv, capture=False: 0   # no subprocesses (grade.py, board.py) in unit tests

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(study, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ------------------------------------------------------------ record + Leitner boxes
    def test_record_and_boxes(self):
        code, out = run("record", "kmaps-001", "4", "--note", "clean")
        self.assertEqual(code, 0, out)
        p = study.load_progress()
        rec = p["questions"]["kmaps-001"]
        self.assertEqual(rec["box"], 2)
        self.assertEqual(rec["due"], (date.today() + timedelta(days=2)).isoformat())
        self.assertEqual(rec["attempts"][0]["note"], "clean")
        run("record", "kmaps-001", "4")
        self.assertEqual(study.load_progress()["questions"]["kmaps-001"]["box"], 3)
        run("record", "kmaps-001", "1", "--note", "wrong group")
        rec = study.load_progress()["questions"]["kmaps-001"]
        self.assertEqual(rec["box"], 0)
        self.assertEqual(len(rec["attempts"]), 3)

    def test_record_rejects_bad_input(self):
        self.assertNotEqual(run("record", "kmaps-001", "7")[0], 0)
        self.assertNotEqual(run("record", "nope-999", "3")[0], 0)

    def test_record_mock_question(self):
        self.assertEqual(run("record", "mock1-q1", "3")[0], 0)
        self.assertIn("mock1-q1", study.load_progress()["questions"])

    def test_record_generated_infers_topic(self):
        code, out = run("record", "gen:kmap3:123", "3", "--topic", "kmaps")
        self.assertEqual(code, 0, out)
        g = study.load_progress()["generated"][-1]
        self.assertEqual((g["id"], g["topic"], g["score"]), ("gen:kmap3:123", "kmaps", 3))
        study.GEN_TOPIC["zzkind"] = "codes"
        try:
            run("record", "gen:zzkind:5", "4")
            self.assertEqual(study.load_progress()["generated"][-1]["topic"], "codes")
        finally:
            del study.GEN_TOPIC["zzkind"]

    def test_record_uses_clock(self):
        run("clock", "start", "kmaps-001")
        run("clock", "stop")
        run("record", "kmaps-001", "4")
        self.assertIn("seconds", study.load_progress()["questions"]["kmaps-001"]["attempts"][-1])

    # ------------------------------------------------------------ next (80/20 + stretch gate)
    def test_next_holds_stretch_back(self):
        code, out = run("next", "--n", "5")
        self.assertEqual(code, 0)
        self.assertIn("kmaps-001", out)
        self.assertNotIn("msi-001", out)       # quiz topics < 70%: stretch topics wait
        self.assertIn("msi-001", run("next", "--topic", "msi")[1])   # unless asked for explicitly

    def test_next_prefers_quiz_source_and_due(self):
        p, bank = study.load_progress(), study.load_bank()
        chosen = study.pick_questions(p, bank, 1, mode="new")
        self.assertEqual(chosen[0]["id"], "kmaps-001")
        run("record", "kmaps-001", "1")
        self.assertIn("kmaps-001", run("next", "--mode", "due")[1])

    # ------------------------------------------------------------ status / readiness
    def test_status(self):
        run("record", "kmaps-001", "4")
        code, out = run("status")
        self.assertEqual(code, 0, out)
        self.assertIn("CSCI 160 Final Exam", out)
        self.assertIn("Quiz topics", out)
        self.assertIn("Stretch/extra", out)
        self.assertIn("kmaps", out)
        stats = study.topic_stats(study.load_progress(), study.load_bank())
        self.assertGreater(stats["kmaps"]["mastery"], 0)
        self.assertGreater(study.readiness(stats), 0)
        self.assertAlmostEqual(study.readiness(stats, study.STRETCH_TOPICS), 0.0)

    def test_exam_setup(self):
        p = study.load_progress()
        self.assertTrue(p["exam"]["time"].startswith("2026-12-15T11:30"))
        code, out = run("setup", "exam", "2026-12-17 13:00", "--minutes", "100", "--room", "HN 1001")
        self.assertEqual(code, 0, out)
        ex = study.load_progress()["exam"]
        self.assertEqual((ex["time"], ex["minutes"], ex["room"], ex["confirmed"]),
                         ("2026-12-17T13:00", 100, "HN 1001", True))
        self.assertIn("Dec 17", run("status")[1])
        self.assertNotEqual(run("setup", "exam", "next tuesday")[0], 0)

    # ------------------------------------------------------------ weak spots / learner profile / sessions
    def test_weak(self):
        run("weak", "add", "swaps Σ and Π", "--topic", "canonical")
        run("weak", "add", "no timing diagram", "--topic", "boolean")
        w = study.load_progress()["weak_spots"]
        self.assertEqual([x["n"] for x in w], [1, 2])
        run("weak", "resolve", "1")
        w = study.load_progress()["weak_spots"]
        self.assertTrue(w[0]["resolved"])
        self.assertIsNone(w[1]["resolved"])
        out = run("status")[1]
        self.assertIn("no timing diagram", out)
        self.assertNotIn("swaps Σ and Π", out)

    def test_style(self):
        run("style", "add", "pictures first", "--kind", "works")
        run("style", "add", "long text", "--kind", "avoid")
        run("style", "retire", "2")
        out = run("style", "list")[1]
        self.assertIn("pictures first", out)
        self.assertNotIn("long text", out)
        self.assertIn("How this student learns (1 notes)", run("status")[1])

    def test_session(self):
        run("session", "start", "--minutes", "45")
        s = study.load_progress()["sessions"][-1]
        self.assertEqual(s["planned_minutes"], 45)
        self.assertIsNone(s["end"])
        self.assertIn("session:", run("clock")[1])
        run("session", "end", "--summary", "K-maps")
        s = study.load_progress()["sessions"][-1]
        self.assertEqual(s["summary"], "K-maps")
        self.assertTrue(s["end"])

    def test_studied_and_topics(self):
        run("studied", "kmaps")
        self.assertEqual(study.load_progress()["topics"]["kmaps"]["learn_sessions"], 1)
        self.assertNotEqual(run("studied", "heaps")[0], 0)
        self.assertEqual(sum(t["weight"] for t in study.TOPICS.values()), 100)

    # ------------------------------------------------------------ show / mock / validate
    def test_show(self):
        code, out = run("show", "kmaps-001")
        self.assertEqual(code, 0)
        self.assertIn("Reduce F", out)
        self.assertIn("study view kmaps-001", out)
        self.assertNotIn("x'z + x'y", out)                # never the answer without --answer
        self.assertIn("x'z + x'y", run("show", "kmaps-001", "--answer")[1])

    def test_mock(self):
        self.assertIn("mock-1", run("mock", "list")[1])
        code, out = run("mock", "record", "mock-1", "--scores", "mock1-q1=3,mock1-q2=4", "--minutes", "90")
        self.assertEqual(code, 0, out)
        m = study.load_progress()["mocks"][-1]
        self.assertEqual((m["score"], m["max"]), (7, 8))
        self.assertNotEqual(run("mock", "record", "mock-1", "--scores", "mock1-q1=3")[0], 0)

    def test_validate(self):
        code, out = run("validate")
        self.assertIn("kmaps.json", out)
        self.assertNotIn("missing", out)
        bad = dict(BANK, questions=[dict(BANK["questions"][0], type="essay")])
        (self.tmp / "bank" / "kmaps.json").write_text(json.dumps(bad), encoding="utf-8")
        code, out = run("validate")
        self.assertEqual(code, 1)
        self.assertIn("bad type", out)

    def test_safe_ids_and_gen_parse(self):
        self.assertEqual(study.parse_gen("gen:kmap3:48213"), ("kmap3", 48213))
        self.assertEqual(study.answer_file("gen:kmap3:5").name, "gen_kmap3_5.json")
        with self.assertRaises(ValueError):
            study.parse_gen("kmaps-001")


class HelpTest(unittest.TestCase):
    def test_every_subcommand_help(self):
        parser = study.build_parser()
        names = [a for a in parser._subparsers._group_actions[0].choices]
        self.assertGreater(len(names), 25)
        for name in names:
            code, out = run(name, "--help")
            if name in study.FORWARD and study.engine(study.FORWARD[name][0], quiet=True) is None:
                self.assertIn("not available", out, name)
                continue
            self.assertEqual(code, 0, f"study {name} --help failed:\n{out}")
            self.assertIn("usage", out.lower(), name)

    def test_top_level_help(self):
        code, out = run("--help")
        self.assertEqual(code, 0)
        for cmd in ("answer", "grade", "sheet", "view", "snap", "draw", "gen", "solve", "notes", "status"):
            self.assertIn(cmd, out)


if __name__ == "__main__":
    unittest.main()
