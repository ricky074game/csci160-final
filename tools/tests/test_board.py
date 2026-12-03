"""Tests for tools/board.py (the Logic Board server/CLI) and the board's JS (via node, if available).

Run:  python3 -m unittest discover -s tools/tests
The server tests run board.py as a subprocess with BOARD_NO_WINDOW=1 (no window/browser) and
BOARD_ANSWERS_DIR pointing at a temp dir, then play the browser's part with urllib.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOARD_PY = ROOT / "tools" / "board.py"
sys.path.insert(0, str(ROOT / "tools"))
import board  # noqa: E402

PNG_1PX = "data:image/png;base64," + base64.b64encode(bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")).decode()

QUESTION = {
    "id": "boardtest-q1", "topic": "boolean", "points": 10,
    "prompt": "Draw a half adder.",
    "parts": [
        {"id": "a", "prompt": "Logic diagram", "answer_kind": "circuit",
         "config": {"inputs": ["x", "y"], "outputs": ["S", "C"]}, "answer": {"secret": 1}},
        {"id": "b", "prompt": "S = ?", "answer_kind": "expr", "answer": "x'y + xy'"},
        {"id": "c", "prompt": "Truth table", "answer_kind": "truthtable",
         "config": {"inputs": ["x", "y"], "outputs": ["C"]}},
    ],
}
HALF_ADDER = {"kind": "circuit", "components": [
    {"id": "x", "type": "IN", "name": "x", "x": 40, "y": 40}, {"id": "y", "type": "IN", "name": "y", "x": 40, "y": 100},
    {"id": "g1", "type": "XOR", "n": 2, "x": 160, "y": 40}, {"id": "g2", "type": "AND", "n": 2, "x": 160, "y": 120},
    {"id": "S", "type": "OUT", "name": "S", "x": 320, "y": 50}, {"id": "C", "type": "OUT", "name": "C", "x": 320, "y": 130}],
    "wires": [{"from": "x.out", "to": "g1.in0"}, {"from": "y.out", "to": "g1.in1"}, {"from": "x.out", "to": "g2.in0"},
              {"from": "y.out", "to": "g2.in1"}, {"from": "g1.out", "to": "S.in"}, {"from": "g2.out", "to": "C.in"}]}


def node_bin():
    return board.node_bin()


class Session:
    """board.py run in the background; the test acts as the browser."""

    def __init__(self, tmp, *args):
        self.tmp = Path(tmp)
        env = dict(os.environ, BOARD_NO_WINDOW="1", BOARD_ANSWERS_DIR=str(self.tmp / "answers"),
                   BOARD_HEARTBEAT_TIMEOUT="60")
        self.proc = subprocess.Popen([sys.executable, str(BOARD_PY)] + list(args), cwd=str(ROOT), env=env,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        line = self.proc.stdout.readline().strip()
        if not line.startswith("BOARD URL: "):
            self.proc.kill()
            raise AssertionError("bad first line %r / %s" % (line, self.proc.stderr.read()))
        self.url = line.split(": ", 1)[1].rstrip("/")

    def get(self, path):
        with urllib.request.urlopen(self.url + path, timeout=10) as r:
            return r.read()

    def post(self, path, data):
        req = urllib.request.Request(self.url + path, data=json.dumps(data).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read() or b"{}")

    def finish(self):
        out, err = self.proc.communicate(timeout=30)
        return self.proc.returncode, out, err


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="boardtest-")
        self.qfile = Path(self.tmp) / "q.json"
        self.qfile.write_text(json.dumps(QUESTION))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_answer_submit(self):
        s = Session(self.tmp, "answer", "--json", str(self.qfile), "--fresh")
        sess = json.loads(s.get("/session"))
        self.assertEqual(sess["mode"], "answer")
        self.assertEqual(sess["questions"][0]["id"], "boardtest-q1")
        self.assertIn(b"board.js", s.get("/"))
        self.assertIn(b"LogicRender", s.get("/render.js"))
        answers = {"boardtest-q1": {"a": HALF_ADDER, "b": "x'y + xy'",
                                    "c": {"inputs": ["x", "y"], "outputs": ["C"], "rows": [["0"], ["0"], ["0"], ["1"]]}}}
        self.assertTrue(s.post("/autosave", {"answers": answers, "seconds": 5, "current": 0})["ok"])
        self.assertTrue((Path(self.tmp) / "answers" / "autosave" / "boardtest-q1.json").exists())
        r = s.post("/submit", {"answers": answers, "pngs": {"boardtest-q1": {"a": PNG_1PX}}, "seconds": 42})
        self.assertTrue(r["ok"])
        code, out, err = s.finish()
        self.assertEqual(code, 0, err)
        self.assertIn("SUBMITTED boardtest-q1", out)
        self.assertIn("g1 XOR(x, y) -> S", out)
        self.assertIn("x'y + xy'", out)
        self.assertRegex(out, r"1 1 \| 0 1|1 1 \| 1")
        saved = json.loads((Path(self.tmp) / "answers" / "boardtest-q1.json").read_text())
        self.assertEqual(saved["id"], "boardtest-q1")
        self.assertEqual(saved["seconds"], 42)
        self.assertFalse(saved["exam_mode"])
        self.assertEqual(saved["parts"]["b"], "x'y + xy'")
        self.assertTrue(saved["pngs"]["a"].endswith("boardtest-q1-a.png"))
        self.assertTrue((Path(self.tmp) / "answers" / "boardtest-q1-a.png").read_bytes().startswith(b"\x89PNG"))
        self.assertFalse((Path(self.tmp) / "answers" / "autosave" / "boardtest-q1.json").exists())

    def test_out_keeps_pngs_next_to_it(self):
        out = Path(self.tmp) / "elsewhere" / "run1.json"
        s = Session(self.tmp, "answer", "--json", str(self.qfile), "--fresh", "--out", str(out))
        s.post("/submit", {"answers": {"boardtest-q1": {"a": HALF_ADDER}}, "pngs": {"boardtest-q1": {"a": PNG_1PX}}, "seconds": 1})
        code, outp, err = s.finish()
        self.assertEqual(code, 0, err)
        self.assertTrue(out.exists())
        self.assertTrue((out.parent / "run1-a.png").exists())
        self.assertFalse((Path(self.tmp) / "answers" / "boardtest-q1-a.png").exists())
        self.assertTrue(json.loads(out.read_text())["pngs"]["a"].endswith("run1-a.png"))
        self.assertIn("run1-a.png", outp)

    def test_close_without_submit_pauses(self):
        s = Session(self.tmp, "answer", "--json", str(self.qfile), "--fresh", "--exam", "--minutes", "5")
        sess = json.loads(s.get("/session"))
        self.assertTrue(sess["exam"])
        self.assertEqual(sess["minutes"], 5)
        self.assertNotIn("answer", sess["questions"][0]["parts"][0])  # exam mode hides answers
        s.post("/close", {"reason": "pause", "state": {"answers": {"boardtest-q1": {"b": "xy"}}, "seconds": 7}})
        code, out, _ = s.finish()
        self.assertEqual(code, 3)
        self.assertIn("PAUSED", out)
        self.assertIn("--resume", out)
        # resume brings the saved answer back
        s2 = Session(self.tmp, "answer", "--json", str(self.qfile))
        sess2 = json.loads(s2.get("/session"))
        self.assertEqual(sess2["resume"]["answers"]["boardtest-q1"]["b"], "xy")
        s2.post("/close", {"reason": "pause"})
        self.assertEqual(s2.finish()[0], 3)

    def test_reload_is_not_a_pause(self):
        s = Session(self.tmp, "answer", "--json", str(self.qfile), "--fresh")
        s.post("/close", {"reason": "unload", "state": {"answers": {}, "seconds": 1}})
        s.get("/session")          # the page came back (reload)
        s.post("/heartbeat", {})
        r = s.post("/submit", {"answers": {"boardtest-q1": {"b": "x"}}, "seconds": 3})
        self.assertTrue(r["ok"])
        self.assertEqual(s.finish()[0], 0)

    def test_draw(self):
        s = Session(self.tmp, "draw", "--kind", "kmap", "--vars", "x,y,z")
        sess = json.loads(s.get("/session"))
        self.assertEqual(sess["questions"][0]["parts"][0]["answer_kind"], "kmap")
        qid = sess["questions"][0]["id"]
        s.post("/submit", {"answers": {qid: {"a": {"vars": ["x", "y", "z"], "cells": {"1": "1", "3": "1"},
                                                    "groups": [[1, 3]], "expr": "x'z"}}}, "seconds": 2})
        code, out, _ = s.finish()
        self.assertEqual(code, 0)
        self.assertIn("groups: (1,3)", out.replace(", ", ","))


class HelperTests(unittest.TestCase):
    def test_static_page_inlines_everything(self):
        html = board.static_page({"mode": "view", "questions": [], "figures": []})
        self.assertIn("window.BOARD_SESSION", html)
        self.assertNotIn('<script src="board.js">', html)
        self.assertIn("LogicSim", html)

    def test_strip_secrets(self):
        q = board.strip_secrets(json.loads(json.dumps(QUESTION)))
        self.assertNotIn("answer", q["parts"][0])

    def test_summary_dedupes_repeated_inputs(self):
        net = {"components": [{"id": "a1", "type": "IN", "name": "A"}, {"id": "a2", "type": "IN", "name": "A"},
                              {"id": "b", "type": "IN", "name": "B"}, {"id": "g", "type": "AND", "n": 2, "invert": [1]},
                              {"id": "F", "type": "OUT", "name": "F"}],
               "wires": [{"from": "a1.out", "to": "g.in0"}, {"from": "b.out", "to": "g.in1"}, {"from": "g.out", "to": "F.in"}]}
        lines = board.summarize_circuit(net, {})
        text = "\n".join(lines)
        self.assertIn("inputs: A, B", text)
        self.assertIn("AND(A, B′)", text.replace("B'", "B′"))


@unittest.skipUnless(node_bin(), "node not installed")
class NodeTests(unittest.TestCase):
    def run_js(self, path):
        r = subprocess.run([node_bin(), str(path)], cwd=str(ROOT), capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_sim(self):
        self.assertIn("OK", self.run_js(ROOT / "tools" / "board" / "test" / "sim.test.js"))

    def test_render_pins_match_sim(self):
        self.assertIn("OK", self.run_js(ROOT / "tools" / "board" / "test" / "render.test.js"))


if __name__ == "__main__":
    unittest.main()
