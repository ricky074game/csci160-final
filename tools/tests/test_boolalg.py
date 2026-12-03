"""boolalg.py against Mano & Ciletti 5e Chapters 2-3 examples and the CSCI 160 quizzes.
Run from the repo root: python3 -m unittest discover -s tools/tests"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import boolalg as ba  # noqa: E402

XYZ = ["x", "y", "z"]
WXYZ = ["w", "x", "y", "z"]
ABCD = ["A", "B", "C", "D"]


def same(e1, e2, vs):
    return ba.equivalent(e1, e2, vs)[0]


class TestParser(unittest.TestCase):
    def test_notations_agree(self):
        base = ba.minterms("x'z + x'y", XYZ)
        for s in ["x′z + x′y", "~x z + !x y", "¬x·z | ¬x*y", "x'&z + x'&y", "F = x'z+x'y", "F(x,y,z) = x'(z + y)",
                  "x̄z + x̄y"]:
            self.assertEqual(ba.minterms(s, XYZ), base, s)

    def test_juxtaposition_splits_letters_and_keeps_digits(self):
        self.assertEqual(ba.variables("xyz"), ["x", "y", "z"])
        self.assertEqual(ba.variables("A0A1' + D3"), ["A0", "A1", "D3"])

    def test_precedence_not_and_xor_or(self):
        # x + yz  = x + (yz); x ⊕ yz = x ⊕ (yz); xy ⊕ z + w = (xy ⊕ z) + w
        self.assertTrue(same("x + yz", "x + (y z)", XYZ))
        self.assertTrue(same("x ^ yz", "x ⊕ (yz)", XYZ))
        self.assertTrue(same("xy^z + w", "((xy)⊕z) + w", ["w", "x", "y", "z"]))
        self.assertEqual(ba.minterms("x ⊙ y", ["x", "y"]), [0, 3])

    def test_group_complement_and_double_prime(self):
        self.assertTrue(same("(x+y)'", "x'y'", ["x", "y"]))
        self.assertTrue(same("x''", "x", ["x"]))

    def test_errors_are_clear(self):
        for bad, frag in [("x + ", "missing operand"), ("(x+y", "missing ')'"), ("xy)", "unmatched ')'"),
                          ("x $ y", "unexpected character"), ("x + 12", "not a constant"), ("()", "empty")]:
            with self.assertRaises(ba.BoolSyntaxError) as cm:
                ba.parse(bad)
            self.assertIn(frag, str(cm.exception))
            self.assertIn("^", str(cm.exception))

    def test_pretty_round_trip(self):
        for s in ["(z(x+y)')^x", "x(y+z)'", "(x^y)z", "(x+y)(x'+z)", "x ⊙ (y ⊕ z)", "x'y' + 1·z"]:
            out = ba.to_str(ba.parse(s), uni=True)
            self.assertTrue(same(out, s, ba.variables(s)), out)
        self.assertEqual(ba.to_str("(z(x+y)')^x", uni=True), "(z(x + y)′) ⊕ x")


class TestCanonical(unittest.TestCase):
    def test_table_2_3_minterm_maxterm_names(self):
        self.assertEqual(ba.minterm_str(1, XYZ), "x'y'z")
        self.assertEqual(ba.minterm_str(6, XYZ), "xyz'")
        self.assertEqual(ba.maxterm_str(1, XYZ), "(x + y + z')")
        self.assertEqual(ba.maxterm_str(6, XYZ), "(x' + y' + z)")

    def test_example_2_4_A_plus_BprimeC(self):
        self.assertEqual(ba.minterms("A + B'C", ["A", "B", "C"]), [1, 4, 5, 6, 7])

    def test_example_2_5_xy_plus_xprime_z(self):
        self.assertEqual(ba.maxterms("xy + x'z", XYZ), [0, 2, 4, 5])
        self.assertTrue(same(ba.canonical_pos([0, 2, 4, 5], XYZ), "(x + z)(x' + y)", XYZ))

    def test_quiz5_full_adder_C_and_S(self):
        c = ba.canonical("xy + xz + yz", XYZ)
        self.assertEqual(c["minterms"], [3, 5, 6, 7])
        self.assertEqual(c["maxterms"], [0, 1, 2, 4])
        self.assertEqual(c["pi"], "Π(0, 1, 2, 4)")
        self.assertEqual(c["pos"], "(x + y + z)(x + y + z')(x + y' + z)(x' + y + z)")
        s = ba.canonical("x ^ y ^ z", XYZ)
        self.assertEqual(s["sigma"], "Σ(1, 2, 4, 7)")
        self.assertEqual(s["pi"], "Π(0, 3, 5, 6)")
        self.assertEqual(s["sop"], "x'y'z + x'yz' + xy'z' + xyz")

    def test_function_specs(self):
        f = ba.parse_function("F(A,B,C) = ΠM(1,3,4,5)")
        self.assertEqual((f["vars"], f["minterms"]), (["A", "B", "C"], [0, 2, 6, 7]))
        f = ba.parse_function("Σm(1,3,7,11,15) + d(0,2,5)")
        self.assertEqual((f["vars"], f["dontcare"]), (WXYZ, [0, 2, 5]))
        self.assertEqual(ba.parse_function("prod(0,4)", XYZ)["minterms"], [1, 2, 3, 5, 6, 7])
        self.assertEqual(ba.parse_function("sum(1,2,3)", XYZ)["minterms"], [1, 2, 3])


class TestComplementDual(unittest.TestCase):
    def test_example_2_2_complements(self):
        c1 = ba.complement("x'yz' + x'y'z")
        self.assertEqual(ba.to_str(c1), "(x + y' + z)(x + y + z')")
        c2 = ba.complement("x(y'z' + yz)")
        self.assertEqual(ba.to_str(c2), "x' + (y + z)(y' + z')")

    def test_complement_is_function_complement(self):
        for e in ["(z(x+y)')^x", "x ⊙ y + z", "xy + x'z + yz", "x ^ y ^ z"]:
            vs = ba.variables(e)
            self.assertEqual(ba.minterms(ba.complement(e), vs), ba.maxterms(e, vs))

    def test_dual_section_2_3(self):
        self.assertEqual(ba.to_str(ba.dual("x + x'y")), "x(x' + y)")
        self.assertEqual(ba.to_str(ba.dual("x + 0")), "x·1")


class TestMinimization(unittest.TestCase):
    def check(self, spec, vs, want_all, dc=()):
        r = ba.minimize(spec, vs, dc)
        got = sorted(r["all"])
        self.assertEqual(len(got), len(want_all), got)
        for w in want_all:
            self.assertTrue(any(same(w, g, vs) and ba.count_literals(g) == ba.count_literals(w) for g in got), (w, got))

    def test_example_3_1(self):
        self.check("Σ(2,3,4,5)", XYZ, ["x'y + xy'"])

    def test_example_3_2(self):
        self.check("Σ(3,4,6,7)", XYZ, ["yz + xz'"])

    def test_example_3_3(self):
        self.check("Σ(0,2,4,5,6)", XYZ, ["z' + xy'"])

    def test_example_3_4(self):
        r = ba.minimize("A'C + A'B + AB'C + BC", ["A", "B", "C"])
        self.assertEqual(r["minterms"], [1, 2, 3, 5, 7])
        self.assertEqual(r["expr"], "C + A'B")

    def test_example_3_5(self):
        self.check("Σ(0,1,2,4,5,6,8,9,12,13,14)", WXYZ, ["y' + w'z' + xz'"])
        self.assertEqual(ba.minimize("Σ(0,1,2,4,5,6,8,9,12,13,14)", WXYZ)["expr"], "y' + w'z' + xz'")

    def test_example_3_6(self):
        self.check("A'B'C' + B'CD' + A'BCD' + AB'C'", ABCD, ["B'D' + B'C' + A'CD'"])

    def test_fig_3_11_four_minimal_solutions(self):
        self.check("Σ(0,2,3,5,7,8,9,10,11,13,15)", ABCD,
                   ["BD + B'D' + CD + AD", "BD + B'D' + CD + AB'", "BD + B'D' + B'C + AD", "BD + B'D' + B'C + AB'"])
        r = ba.minimize("Σ(0,2,3,5,7,8,9,10,11,13,15)", ABCD)
        ess = sorted(ba.cube_term(c, ABCD) for c in r["essential"])
        self.assertEqual(ess, ["B'D'", "BD"])

    def test_example_3_7_sop_and_pos(self):
        self.check("Σ(0,1,2,5,8,9,10)", ABCD, ["B'D' + B'C' + A'C'D"])
        r = ba.minimize("Σ(0,1,2,5,8,9,10)", ABCD, form="pos")
        self.assertEqual(len(r["all"]), 1)
        self.assertTrue(same(r["expr"], "(A' + B')(C' + D')(B' + D)", ABCD))
        self.assertEqual(r["literals"], 6)

    def test_example_3_8_dont_cares(self):
        self.check("Σ(1,3,7,11,15)", WXYZ, ["yz + w'x'", "yz + w'z"], dc=[0, 2, 5])
        r = ba.minimize("Σ(1,3,7,11,15)", WXYZ, [0, 2, 5], form="pos")
        self.assertEqual(r["expr"], "z(w' + y)")

    def test_example_3_9_nand(self):
        self.check("Σ(1,2,3,4,5,7)", XYZ, ["xy' + x'y + z"])

    def test_quiz6_q2(self):
        self.assertEqual(ba.minimize("Σ(1,2,3)", XYZ)["all"], ["x'z + x'y"])
        self.assertEqual(ba.minimize("Σ(0,2,3,7)", XYZ)["all"], ["x'z' + yz"])

    def test_constant_functions(self):
        self.assertEqual(ba.minimize("Σ(0,1,2,3)", ["x", "y"])["expr"], "1")
        self.assertEqual(ba.minimize("Σ()", ["x", "y"])["expr"], "0")


class TestKmap(unittest.TestCase):
    def test_fig_3_3_and_3_8_layout(self):
        self.assertEqual([ba.kmap_minterm(0, c, 3) for c in range(4)], [0, 1, 3, 2])
        self.assertEqual([ba.kmap_minterm(1, c, 3) for c in range(4)], [4, 5, 7, 6])
        self.assertEqual([ba.kmap_minterm(r, 0, 4) for r in range(4)], [0, 4, 12, 8])
        self.assertEqual(ba.kmap_minterm(2, 3, 4), 14)
        self.assertEqual(ba.kmap_minterm(3, 1, 4), 9)
        self.assertEqual(ba.kmap_cell(13, 4), (2, 1))
        self.assertEqual([ba.kmap_minterm(r, c, 2) for r in range(2) for c in range(2)], [0, 1, 2, 3])

    def test_group_validation(self):
        corners = ba.group_info([0, 2, 8, 10], ABCD)
        self.assertTrue(corners["valid"])
        self.assertEqual(corners["term"], "B'D'")
        self.assertFalse(ba.group_info([0, 1, 2], ABCD)["valid"])          # 3 cells
        self.assertFalse(ba.group_info([0, 5], ABCD)["valid"])             # diagonal
        self.assertFalse(ba.group_info([0, 1, 4, 6], ABCD)["valid"])       # not a rectangle
        self.assertEqual(ba.group_info([4, 6], XYZ)["term"], "xz'")         # wraparound
        self.assertEqual(ba.group_info([3, 7, 11, 15], ABCD)["term"], "CD")
        self.assertEqual(ba.group_info(list(range(16)), ABCD)["term"], "1")

    def test_prime_and_zero_cells(self):
        g = ba.group_info([5, 7], ABCD, ones=[5, 7, 13, 15])
        self.assertFalse(g["prime"])
        g = ba.group_info([5, 7, 13, 15], ABCD, ones=[5, 7, 13])
        self.assertFalse(g["valid"])
        self.assertIn("m15", g["problems"][0])
        g = ba.group_info([5, 7, 13, 15], ABCD, ones=[5, 7, 13], dc=[15])
        self.assertTrue(g["valid"] and g["prime"])

    def test_check_kmap_cover(self):
        ones = [1, 2, 3]
        self.assertEqual(ba.check_kmap({"groups": [[1, 3], [2, 3]], "expr": "x'z + x'y"}, ones, [], XYZ), [])
        probs = ba.check_kmap({"groups": [[1, 3], [2]]}, ones, [], XYZ)
        self.assertTrue(any("not a prime implicant" in p for p in probs))
        probs = ba.check_kmap({"groups": [[1, 3]]}, ones, [], XYZ)
        self.assertTrue(any("not covered" in p and "m2" in p for p in probs))
        probs = ba.check_kmap({"groups": [[1, 3], [2, 3], [3, 7]]}, ones, [], XYZ)
        self.assertTrue(any("0-cell" in p for p in probs))
        probs = ba.check_kmap({"groups": [[1, 3], [2, 3]], "cells": {"1": "1", "2": "1"}}, ones, [], XYZ)
        self.assertTrue(any("m3" in p for p in probs))

    def test_check_kmap_pos_target_zeros(self):
        ones = [0, 1, 2, 5, 8, 9, 10]
        groups = [[3, 7, 11, 15], [4, 6, 12, 14], [12, 13, 14, 15]]
        self.assertEqual(ba.check_kmap({"groups": groups, "expr": "(A'+B')(C'+D')(B'+D)"}, ones, [], ABCD,
                                       target="zeros"), [])

    def test_quiz6_q1_read_groups(self):
        r = ba.read_groups([[0, 2, 8, 10], [2, 6, 10, 14]], ABCD)
        self.assertEqual(r["expr"], "B'D' + CD'")
        r = ba.read_groups([[0, 2, 8, 10], [1, 3]], ABCD)
        self.assertEqual([g["term"] for g in r["groups"]], ["B'D'", "A'B'D"])

    def test_kmap_figure_and_text(self):
        fig = ba.kmap_figure(WXYZ, [0, 2], [5], [[0, 2]])
        self.assertEqual(fig["kind"], "kmap")
        self.assertEqual(fig["cells"], {"0": "1", "2": "1", "5": "X"})
        txt = ba.kmap_text(WXYZ, [0, 2], [5], [[0, 2]])
        self.assertIn("m12", txt)
        self.assertIn("group a: m[0, 2] -> w'x'z'", txt)


class TestNetlists(unittest.TestCase):
    def sim_ok(self, nl, spec, vs):
        tt = ba.simulate(nl, vs)
        want = ba.parse_function(spec, vs)["minterms"]
        return [r[0] for r in tt["rows"]] == ["1" if m in want else "0" for m in range(1 << len(vs))]

    def types(self, nl):
        return [c["type"] for c in nl["components"] if c["type"] not in ("IN", "OUT")]

    def test_quiz5_q1_direct(self):
        nl = ba.expr_to_netlist("(z(x+y)')^x", XYZ)
        self.assertEqual(self.types(nl), ["OR", "NOT", "AND", "XOR"])
        self.assertTrue(self.sim_ok(nl, "(z(x+y)')^x", XYZ))

    def test_quiz4_q5_and_or_not(self):
        nl = ba.expr_to_netlist("(x+z)y'", XYZ, "and-or-not", out="A")
        self.assertTrue(set(self.types(nl)) <= {"AND", "OR", "NOT"})
        self.assertTrue(self.sim_ok(nl, "Σ(1,4,5)", XYZ))
        nl = ba.expr_to_netlist("x ^ y ^ z", XYZ, "and-or-not")
        self.assertTrue(set(self.types(nl)) <= {"AND", "OR", "NOT"})
        self.assertTrue(self.sim_ok(nl, "Σ(1,2,4,7)", XYZ))

    def test_example_3_9_nand_only(self):
        nl = ba.expr_to_netlist("Σ(1,2,3,4,5,7)", XYZ, "nand")
        self.assertEqual(set(self.types(nl)), {"NAND"})
        self.assertTrue(self.sim_ok(nl, "Σ(1,2,3,4,5,7)", XYZ))

    def test_nor_only_and_two_level(self):
        for spec, vs in [("Σ(0,1,2,5,8,9,10)", ABCD), ("Σ(1,2,3,4,5,7)", XYZ), ("x", ["x", "y"]), ("xy", ["x", "y"])]:
            for style, allowed in (("nor", {"NOR"}), ("nand", {"NAND"}), ("sop", {"AND", "OR", "NOT"}),
                                   ("pos", {"AND", "OR", "NOT"})):
                nl = ba.expr_to_netlist(spec, vs, style)
                self.assertTrue(set(self.types(nl)) <= allowed, (spec, style))
                self.assertTrue(self.sim_ok(nl, spec, vs), (spec, style))

    def test_max_inputs(self):
        for style in ("direct", "nand", "nor"):
            nl = ba.expr_to_netlist("abcde + a'b'", list("abcde"), style, max_inputs=2)
            self.assertTrue(all(c.get("n", 2) <= 2 for c in nl["components"]), style)
            self.assertTrue(self.sim_ok(nl, "abcde + a'b'", list("abcde")), style)

    def test_multi_output_full_adder(self):
        nl = ba.exprs_to_netlist({"S": "x^y^z", "C": "xy + xz + yz"}, XYZ)
        tt = ba.simulate(nl, XYZ)
        self.assertEqual(tt["outputs"], ["S", "C"])
        self.assertEqual([r[0] for r in tt["rows"]], list("01101001"))
        self.assertEqual([r[1] for r in tt["rows"]], list("00010111"))


class TestTiming(unittest.TestCase):
    def test_quiz3_q6_x_or_not_y(self):
        t = ba.timing({"A": "x + y'"}, ["x", "y"])
        self.assertEqual(t["waves"], {"x": "0011", "y": "0101", "A": "1011"})
        self.assertEqual(t["figure"]["labels"], ["00", "01", "10", "11"])

    def test_lecturer_notes_M_and_N(self):
        t = ba.timing({"M": "a + b", "N": "a ⊙ b"}, ["a", "b"])
        self.assertEqual(t["waves"]["M"], "0111")
        self.assertEqual(t["waves"]["N"], "1001")

    def test_three_inputs_eight_slots(self):
        t = ba.timing({"F": "(x+z)y'"}, XYZ)
        self.assertEqual(t["waves"]["z"], "01010101")
        self.assertEqual(t["waves"]["F"], "01001100")


class TestGenerators(unittest.TestCase):
    def test_every_kind_builds_schema_and_is_deterministic(self):
        for kind in ba.GEN_KINDS:
            for seed in range(1, 8):
                q = ba.generate(kind, seed)
                self.assertEqual(q["id"], f"gen:{kind}:{seed}")
                for p in q["parts"]:
                    for key in ("id", "prompt", "answer_kind", "config", "answer"):
                        self.assertIn(key, p)
                self.assertEqual(ba.generate(kind, seed), q)
                self.assertTrue(ba.solve(q["id"]).startswith(q["id"]))


if __name__ == "__main__":
    unittest.main()
