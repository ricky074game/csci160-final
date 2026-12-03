"""grade.py: per-part checks, forgiving normalisation, answer files, selfcheck.
Run from the repo root: python3 -m unittest discover -s tools/tests"""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import boolalg as ba  # noqa: E402
import grade  # noqa: E402
import numsys as ns  # noqa: E402

XYZ = ["x", "y", "z"]


def part(kind, check, config=None, answer=None):
    p = {"id": "a", "answer_kind": kind, "check": check, "config": config or {}}
    if answer is not None:
        p["answer"] = answer
    return p


class TestTextChecks(unittest.TestCase):
    def v(self, p, ans):
        return grade.grade_part(p, ans)[0]

    def test_bits_forgiving(self):
        p = part("number", {"text_any": ["1100"], "normalize": "bits"})
        for s in ["1100", " 11 00 ", "(1100)2", "1100₂", "0b1100"]:
            self.assertEqual(self.v(p, {"text": s}), "PASS", s)
        self.assertEqual(self.v(p, {"text": "1101"}), "FAIL")

    def test_bits_missing_leading_zero_passes_with_note(self):
        p = part("number", {"text_any": ["0100"], "normalize": "bits", "width": 4})
        v, r = grade.grade_part(p, {"text": "100"})
        self.assertEqual(v, "PASS")
        self.assertIn("4 bits", r[0])
        p = part("number", {"text_any": ["1100"], "normalize": "bits", "width": 4})
        self.assertEqual(self.v(p, {"text": "100"}), "FAIL")

    def test_numbers(self):
        p = part("number", {"text_any": ["−95"], "normalize": "number"})
        for s in ["-95", "−95", "(-95)10", "−95₁₀", " - 95 "]:
            self.assertEqual(self.v(p, {"text": s}), "PASS", s)
        self.assertEqual(self.v(p, {"text": "95"}), "FAIL")
        p = part("number", {"text_any": ["161"], "normalize": "number"})
        self.assertEqual(self.v(p, {"text": "+161"}), "PASS")
        self.assertEqual(self.v(p, {"text": "1,61"}), "FAIL")

    def test_base_values(self):
        p = part("number", {"text_any": ["10011100.01"], "normalize": "base", "base": 2})
        for s in ["10011100.01", "010011100.010", "(10011100.01)2"]:
            self.assertEqual(self.v(p, {"text": s}), "PASS", s)
        p = part("number", {"text_any": ["2C6B.F2"], "normalize": "base", "base": 16})
        self.assertEqual(self.v(p, {"text": "2c6b.f2"}), "PASS")

    def test_quiz3_ranges(self):
        p = part("text", {"text_any": ns.range_text(64)["accept"], "normalize": "range"})
        for s in ["0 to 2^64 - 1", "0 - 18,446,744,073,709,551,615", "[0, 2⁶⁴−1]", "0 to 18446744073709551615",
                  "0 to 2^64 − 1 = 0 to 18,446,744,073,709,551,615", "0 ... 2**64-1"]:
            self.assertEqual(self.v(p, {"text": s}), "PASS", s)
        self.assertEqual(self.v(p, {"text": "0 to 2^64"}), "FAIL")
        p = part("text", {"text_any": ns.range_text(32, True)["accept"], "normalize": "range"})
        for s in ["-2^31 to 2^31-1", "−2,147,483,648 to +2,147,483,647", "-(2^31 - 1) to +(2^31 - 1)"]:
            self.assertEqual(self.v(p, {"text": s}), "PASS", s)
        self.assertEqual(self.v(p, {"text": "-2^32 to 2^32-1"}), "FAIL")

    def test_invalid_bcd_keywords(self):
        p = part("text", {"text_any": ns.BCD_INVALID_WORDS, "normalize": "keywords"})
        self.assertEqual(self.v(p, {"text": "Invalid BCD (1010 is not a digit)"}), "PASS")
        self.assertEqual(self.v(p, {"text": "not valid"}), "PASS")
        self.assertEqual(self.v(p, {"text": "A1"}), "FAIL")

    def test_groups(self):
        p = part("text", {"text_any": ["0,2,8,10; 5,7"], "normalize": "groups"})
        self.assertEqual(self.v(p, {"text": "(5, 7) (0, 2, 8, 10)"}), "PASS")
        self.assertEqual(self.v(p, {"text": "m0 m2 m8 m10 | m5 m7"}), "PASS")
        self.assertEqual(self.v(p, {"text": "0,2,8,10"}), "FAIL")

    def test_choice_and_registers(self):
        p = part("choice", {"choice": "Yes"}, {"options": ["Yes", "No"]})
        self.assertEqual(self.v(p, {"choice": "yes"}), "PASS")
        self.assertEqual(self.v(p, {"choice": "Y"}), "PASS")
        self.assertEqual(self.v(p, {"choice": "No"}), "FAIL")
        p = part("bits", {"registers": ["11000010"]}, {"registers": [{"label": "B", "width": 8}]})
        self.assertEqual(self.v(p, {"registers": ["1100 0010"]}), "PASS")
        v, r = grade.grade_part(p, {"registers": ["11000001"]})
        self.assertEqual(v, "FAIL")
        self.assertIn("B:", r[0])

    def test_no_check_is_manual_and_missing_answer_fails(self):
        self.assertEqual(grade.grade_part({"id": "a", "answer_kind": "text"}, {"text": "x"})[0], "MANUAL")
        self.assertEqual(grade.grade_part(part("choice", {"choice": "No"}), None)[0], "FAIL")


class TestExprChecks(unittest.TestCase):
    def test_equiv_forgiving_notation(self):
        p = part("expr", {"equiv": "x'z + x'y", "vars": XYZ})
        for s in ["x′y + x′z", "F = x'(y+z)", "~x z + !x y", "x'y+x'z"]:
            self.assertEqual(grade.grade_part(p, {"text": s})[0], "PASS", s)
        v, r = grade.grade_part(p, {"text": "x'z + y"})
        self.assertEqual(v, "FAIL")
        self.assertIn("wrong function", r[0])

    def test_minimal_sop_form(self):
        p = part("expr", {"equiv": "x'z + x'y", "vars": XYZ, "form": "minimal-sop"})
        self.assertEqual(grade.grade_part(p, {"text": "x'z+x'y"})[0], "PASS")
        v, r = grade.grade_part(p, {"text": "x'y'z + x'y"})
        self.assertEqual(v, "FAIL")
        self.assertIn("not minimal", r[0])
        self.assertEqual(grade.grade_part(p, {"text": "x'(y + z)"})[0], "FAIL")      # not SOP

    def test_canonical_pos_accepts_pi_shorthand(self):
        pos = ba.canonical_pos([0, 1, 2, 4], XYZ)
        p = part("expr", {"equiv": pos, "vars": XYZ, "form": "canonical-pos"})
        for s in ["Π(0,1,2,4)", "ΠM(0, 1, 2, 4)", "prod(0,1,2,4)", pos.replace("'", "′")]:
            self.assertEqual(grade.grade_part(p, {"text": s})[0], "PASS", s)
        self.assertEqual(grade.grade_part(p, {"text": "Π(0,1,2)"})[0], "FAIL")
        self.assertEqual(grade.grade_part(p, {"text": "Σ(3,5,6,7)"})[0], "FAIL")      # wrong form
        self.assertEqual(grade.grade_part(p, {"text": "(x+y)(x+z)(y+z)"})[0], "FAIL")  # not maxterms

    def test_dontcares_and_literal_limits(self):
        p = part("expr", {"equiv": "yz + w'x'", "vars": ["w", "x", "y", "z"], "dontcare": [0, 2, 5]})
        self.assertEqual(grade.grade_part(p, {"text": "yz + w'z"})[0], "PASS")       # other Example 3.8 answer
        p = part("expr", {"equiv": "x", "vars": ["x", "y"], "literals_max": 1})
        self.assertEqual(grade.grade_part(p, {"text": "xy + xy'"})[0], "FAIL")
        self.assertEqual(grade.grade_part(p, {"text": "x"})[0], "PASS")

    def test_kmap_answer(self):
        chk = {"kmap": {"minterms": [0, 2, 3, 7], "dontcare": [], "minimal": True}}
        p = part("kmap", chk, {"vars": XYZ, "fill": "student"})
        good = {"vars": XYZ, "cells": {"0": "1", "2": "1", "3": "1", "7": "1"}, "groups": [[0, 2], [3, 7]],
                "expr": "x'z' + yz"}
        self.assertEqual(grade.grade_part(p, good)[0], "PASS")
        bad = dict(good, groups=[[0, 2], [2, 3], [3, 7]], expr="x'z' + x'y + yz")
        v, r = grade.grade_part(p, bad)
        self.assertEqual(v, "FAIL")
        self.assertTrue(any("redundant" in x or "minimum" in x for x in r))


class TestStructuredChecks(unittest.TestCase):
    def test_truthtable_rows(self):
        p = part("truthtable", {"rows": {"A": [0, 1, 0, 0, 1, 1, 0, 0]}}, {"inputs": XYZ, "outputs": ["A"]})
        good = {"inputs": XYZ, "outputs": ["A"], "rows": [[c] for c in "01001100"]}
        self.assertEqual(grade.grade_part(p, good)[0], "PASS")
        bad = {"inputs": XYZ, "outputs": ["A"], "rows": [[c] for c in "01001110"]}
        v, r = grade.grade_part(p, bad)
        self.assertEqual(v, "FAIL")
        self.assertIn("110", r[0])

    def test_timing_waves(self):
        p = part("timing", {"timing": {"signals": {"A": "1011"}}})
        self.assertEqual(grade.grade_part(p, {"signals": [{"name": "A", "wave": "101."}]})[0], "PASS")
        v, r = grade.grade_part(p, {"signals": [{"name": "a", "wave": "1001"}]})
        self.assertEqual(v, "FAIL")
        self.assertIn("slot(s) 3", r[0])
        self.assertEqual(grade.grade_part(p, {"signals": [{"name": "B", "wave": "1011"}]})[0], "FAIL")

    def _circuit_cases(self):
        spec = {"circuit": {"outputs": {"A": "(x+z)y'"}, "allowed": ["AND", "OR", "NOT"]}}
        p = part("circuit", spec, {"inputs": XYZ, "outputs": ["A"]})
        good = ba.expr_to_netlist("(x+z)y'", XYZ, "and-or-not", out="A")
        self.assertEqual(grade.grade_part(p, good)[0], "PASS")
        wrong = ba.expr_to_netlist("(x+z)y", XYZ, "and-or-not", out="A")
        self.assertEqual(grade.grade_part(p, wrong)[0], "FAIL")
        xor = ba.expr_to_netlist("(x ^ z)y' + xzy'", XYZ, "direct", out="A")
        v, r = grade.grade_part(p, xor)
        self.assertEqual(v, "FAIL")
        self.assertTrue(any("XOR" in x for x in r), r)
        floating = json.loads(json.dumps(good))
        floating["wires"] = floating["wires"][1:]
        self.assertEqual(grade.grade_part(p, floating)[0], "FAIL")
        # equiv check on a circuit answer
        p2 = part("circuit", {"equiv": "x'z + x'y", "vars": XYZ, "output": "F"}, {"inputs": XYZ, "outputs": ["F"]})
        self.assertEqual(grade.grade_part(p2, ba.expr_to_netlist("x'(y+z)", XYZ))[0], "PASS")
        self.assertEqual(grade.grade_part(p2, ba.expr_to_netlist("x'y", XYZ))[0], "FAIL")

    def test_circuit_with_circuits_module_if_present(self):
        self._circuit_cases()

    def test_circuit_fallback_without_circuits_module(self):
        orig = grade._lazy
        grade._lazy = lambda name: None if name in ("circuits", "seqlogic") else orig(name)
        try:
            self._circuit_cases()
            ha = {"kind": "circuit", "components": [{"id": "x", "type": "IN", "name": "x"},
                                                    {"id": "h", "type": "HA"}], "wires": []}
            p = part("circuit", {"circuit": {"outputs": {"S": "x"}}}, {"inputs": ["x"]})
            self.assertEqual(grade.grade_part(p, ha)[0], "MANUAL")
            p = part("statetable", {"statetable": {"rows": []}})
            self.assertEqual(grade.grade_part(p, {"rows": []})[0], "MANUAL")
        finally:
            grade._lazy = orig


class TestFilesAndSelfcheck(unittest.TestCase):
    def test_grade_file_generated_question(self):
        q = ns.generate("add4", 5)
        parts = {p["id"]: p["answer"] for p in q["parts"]}
        parts["2b"] = {"choice": "Yes" if parts["2b"]["choice"] == "No" else "No"}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ans.json")
            with open(path, "w") as f:
                json.dump({"id": q["id"], "parts": parts}, f)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = grade.main([path])
            out = buf.getvalue().splitlines()
        self.assertEqual(rc, 0)
        self.assertIn("1a: PASS", out)
        self.assertTrue(any(l.startswith("2b: FAIL") for l in out))
        summary = json.loads(out[-1])
        self.assertEqual(summary["fail"], 1)
        self.assertEqual(summary["pass"], len(q["parts"]) - 1)

    def test_bank_file_hash_reference(self):
        q = ba.generate("kmap3", 2)
        with tempfile.TemporaryDirectory() as d:
            bank = os.path.join(d, "kmaps.json")
            with open(bank, "w") as f:
                json.dump({"topic": "kmaps", "questions": [dict(q, id="kmaps-900")]}, f)
            found = grade.find_question(bank + "#kmaps-900")
            self.assertEqual(found["id"], "kmaps-900")
            nq, ng, fails = grade.selfcheck([d], 0, include_mocks=False)
            self.assertEqual(nq, 1)
            self.assertEqual(fails, [])

    def test_generated_model_answers_pass_their_checks(self):
        nq, ng, fails = grade.selfcheck([tempfile.gettempdir() + "/__no_such_dir__"], 6, include_mocks=False)
        self.assertGreater(ng, 100)
        self.assertEqual(fails, [])

    def test_find_gen_question(self):
        self.assertEqual(grade.find_question("gen:kmap4:7")["id"], "gen:kmap4:7")
        self.assertEqual(grade.find_question("gen:register:7")["id"], "gen:register:7")
        with self.assertRaises(ValueError):
            grade.find_question("gen:nosuchkind:1")


if __name__ == "__main__":
    unittest.main()
