"""Tests for tools/circuits.py: textbook figures (Mano 5e), old-final answers, every component type, checks.
Run from the repo root: python3 -m unittest discover -s tools/tests"""

import contextlib
import glob
import io
import itertools
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

import circuits as C  # noqa: E402


def fig(name):
    return C.load_figure(name)


def column(nl, out, inputs=None):
    tt = C.truth_table(nl, inputs)
    k = tt["outputs"].index(out)
    return [r[k] for r in tt["rows"]]


def func_column(fn, n):
    return [str(int(fn(*bits))) for bits in itertools.product((0, 1), repeat=n)]


class TestPropagationDelayP416(unittest.TestCase):
    """Mano Fig P4.16 (first stage of the 74283 parallel adder)."""

    def test_final_s26_q1_p4_16_all_gates_5ns_is_15(self):
        r = C.propagation_delay(fig("p4_16"), 5)
        self.assertEqual(r["total"], 15)

    def test_final_s25_part3_q1_p4_16_xor20_not5_others10_is_40(self):
        r = C.propagation_delay(fig("p4_16"), {"XOR": 20, "NOT": 5, "default": 10})
        self.assertEqual(r["total"], 40)
        self.assertEqual(r["critical_output"], "S0")
        self.assertEqual([C.compile_netlist(fig("p4_16")).comps[c]["type"] for c in r["path"]],
                         ["IN", "NAND", "AND", "XOR", "OUT"])
        self.assertEqual(r["outputs"]["C1"]["time"], 30)

    def test_p4_16_bubble_counted_as_inverter_alternative(self):
        self.assertEqual(C.propagation_delay(fig("p4_16"), {"default": 5, "bubble": 5})["total"], 20)
        self.assertEqual(C.propagation_delay(fig("p4_16"), {"XOR": 20, "NOT": 5, "default": 10, "bubble": 5})["total"], 45)

    def test_mano_p4_16_is_a_full_adder_brute_force(self):
        nl = fig("p4_16")
        for b, a, c in itertools.product((0, 1), repeat=3):
            out = C.evaluate(nl, {"A0": a, "B0": b, "C0": c})
            self.assertEqual(int(out["S0"]), (a + b + c) % 2)
            self.assertEqual(int(out["C1"]), (a + b + c) // 2)

    def test_p4_16_figure_meta_records_the_answers(self):
        ans = fig("p4_16")["meta"]["answer"]
        self.assertEqual(ans["delay_all_gates_5ns"], 15)
        self.assertEqual(ans["delay_xor20_not5_other10"], 40)

    def test_mano_problem_4_14_lookahead_adder_30ns(self):
        nl = fig("fig4_12_lookahead")
        self.assertEqual(C.propagation_delay(nl, {"XOR": 10, "default": 5})["total"], 30)
        for a, b, c0 in itertools.product(range(16), range(16), (0, 1)):
            vals = {"C0": c0}
            vals.update({"A%d" % i: (a >> i) & 1 for i in range(4)})
            vals.update({"B%d" % i: (b >> i) & 1 for i in range(4)})
            out = C.evaluate(nl, vals)
            s = sum(int(out["S%d" % i]) << i for i in range(4)) + (int(out["C4"]) << 4)
            self.assertEqual(s, a + b + c0)

    def test_per_component_delay_override(self):
        nl = C.build_from_expr("(x + y)'z")
        for c in nl["components"]:
            if c["type"] == "OR":
                c["delay"] = 50
        self.assertEqual(C.propagation_delay(nl, 10)["total"], 70)   # OR 50 + NOT 10 + AND 10


class TestAnalysisFig42(unittest.TestCase):
    """Mano Fig 4.2 (Section 4.3) = final s25 Part I Q1."""

    def setUp(self):
        self.a = C.analyze(fig("fig4_2"))

    def test_final_s25_part1_fig4_2_F2(self):
        self.assertEqual(self.a["outputs"]["F2"]["sop"], "AB + AC + BC")
        self.assertEqual(self.a["outputs"]["F2"]["minterms"], [3, 5, 6, 7])

    def test_final_s25_part1_fig4_2_F1(self):
        f1 = self.a["outputs"]["F1"]
        self.assertEqual(f1["minterms"], [1, 2, 4, 7])
        self.assertEqual(f1["canonical"], "A'B'C + A'BC' + AB'C' + ABC")
        self.assertEqual(f1["symbolic"], "T3 + T2")
        self.assertEqual(f1["expanded"], "(AB + AC + BC)'(A + B + C) + ABC")

    def test_fig4_2_intermediate_signals_like_the_book(self):
        sig = {s["name"]: s["symbolic"] for s in self.a["signals"]}
        self.assertEqual(sig["T1"], "A + B + C")
        self.assertEqual(sig["T2"], "ABC")
        self.assertEqual(sig["T3"], "F2'T1")
        text = "\n".join(self.a["steps"])
        self.assertIn("F1 = T3 + T2 = F2'T1 + ABC = (AB + AC + BC)'(A + B + C) + ABC", text)

    def test_mano_table_4_1_truth_table_of_fig4_2(self):
        tt = C.truth_table(fig("fig4_2"))
        self.assertEqual(tt["inputs"], ["A", "B", "C"])
        self.assertEqual([r[0] for r in tt["rows"]], list("01101001"))   # F1
        self.assertEqual([r[1] for r in tt["rows"]], list("00010111"))   # F2

    def test_p4_16_analysis_names_and_functions(self):
        a = C.analyze(fig("p4_16"))
        self.assertEqual(a["outputs"]["S0"]["minterms"], [1, 2, 4, 7])
        self.assertEqual(a["outputs"]["C1"]["sop"], "B0A0 + B0C0 + A0C0")


class TestAdders(unittest.TestCase):
    def test_mano_problem_4_13_answers_in_the_back_of_the_book(self):
        # Answers to Selected Problems, p.523-524: (Sum, C, V)
        cases = [(0, "0111", "0110", "1101", 0, 1), (0, "1000", "1001", "0001", 1, 1), (1, "1100", "1000", "0100", 1, 0),
                 (1, "0101", "1010", "1011", 0, 1), (1, "0000", "0001", "1111", 0, 0)]
        for m, a, b, s, c, v in cases:
            r = C.addsub_eval(a, b, m)
            self.assertEqual((r["S"], r["C"], r["V"]), (s, c, v), (m, a, b))

    def test_final_s25_part3_q3_adder_subtractor_fig4_13(self):
        self.assertEqual(self._sc(0, "0111", "0110"), ("1101", 0, 1))    # 7 + 6 = 13: overflow
        self.assertEqual(self._sc(0, "0010", "0001"), ("0011", 0, 0))    # 2 + 1 = 3
        self.assertEqual(self._sc(1, "1000", "0101"), ("0011", 1, 1))    # -8 - 5 = -13: overflow

    def test_final_s26_q5_adder_subtractor(self):
        self.assertEqual(self._sc(1, "0000", "0001"), ("1111", 0, 0))    # 0 - 1 = -1
        self.assertEqual(self._sc(0, "0010", "0001"), ("0011", 0, 0))

    def test_fig4_13_figure_meta_answers(self):
        meta = fig("fig4_13_addsub")["meta"]["answer"]
        for case in meta["final-s25 Part III Q3"] + meta["final-s26 Q5"]:
            self.assertEqual(self._sc(case["M"], case["A"], case["B"]), (case["S"], case["C"], case["V"]))

    def _sc(self, m, a, b):
        r = C.addsub_eval(a, b, m)
        return r["S"], r["C"], r["V"]

    def test_adder_subtractor_brute_force(self):
        nl = C.adder_subtractor(4)
        for a, b, m in itertools.product(range(16), range(16), (0, 1)):
            vals = {"M": m}
            vals.update({"A%d" % i: (a >> i) & 1 for i in range(4)})
            vals.update({"B%d" % i: (b >> i) & 1 for i in range(4)})
            out = C.evaluate(nl, vals)
            s = sum(int(out["S%d" % i]) << i for i in range(4))
            bb = b if m == 0 else (~b & 15)
            total = a + bb + m
            self.assertEqual(s, total & 15)
            self.assertEqual(int(out["C"]), total >> 4)
            sa, sb = a - 16 * (a >> 3), b - 16 * (b >> 3)
            true = sa + sb if m == 0 else sa - sb
            self.assertEqual(int(out["V"]), int(not -8 <= true <= 7), (a, b, m))

    def test_final_f25_part3_q1_four_bit_adder_1101_plus_1011(self):
        r = C.adder4_eval("1101", "1011")
        self.assertEqual(r["result"], "11000")
        self.assertEqual(r["A"], {"A0": "1", "A1": "0", "A2": "1", "A3": "1"})
        self.assertEqual(r["B"], {"B0": "1", "B1": "1", "B2": "0", "B3": "1"})
        self.assertEqual(r["C"], {"C0": "0", "C1": "1", "C2": "1", "C3": "1", "C4": "1"})
        self.assertEqual(r["S"], {"S0": "0", "S1": "0", "S2": "0", "S3": "1"})
        self.assertEqual(fig("fig4_9_adder4")["meta"]["answer"]["final-f25 Part III Q1"]["C"], r["C"])

    def test_mano_fig4_9_ripple_adder_brute_force(self):
        nl = fig("fig4_9_adder4")
        for a, b, c0 in itertools.product(range(16), range(16), (0, 1)):
            vals = {"C0": c0}
            vals.update({"A%d" % i: (a >> i) & 1 for i in range(4)})
            vals.update({"B%d" % i: (b >> i) & 1 for i in range(4)})
            out = C.evaluate(nl, vals)
            self.assertEqual(sum(int(out["S%d" % i]) << i for i in range(4)) + (int(out["C4"]) << 4), a + b + c0)

    def test_quiz7_half_adder_mano_fig4_5_both_forms(self):
        for nl in (fig("half_adder"), fig("half_adder_sop"), C.half_adder("sop"), C.half_adder("xor")):
            tt = C.truth_table(nl)
            k = tt["outputs"]
            self.assertEqual([r[k.index("C")] for r in tt["rows"]], list("0001"))
            self.assertEqual([r[k.index("S")] for r in tt["rows"]], list("0110"))
        self.assertEqual(C.check(fig("half_adder_sop"), {"outputs": {"S": "x^y", "C": "xy"},
                                                         "allowed": ["AND", "OR", "NOT"]}), [])

    def test_quiz7_full_adder_mano_fig4_7_fig4_8(self):
        for name in ("full_adder", "full_adder_from_ha", "full_adder_ha_blocks", "full_adder_two_mux",
                     "fig4_21_decoder_fa"):
            nl = fig(name)
            self.assertEqual(column(nl, "S", ["x", "y", "z"]), list("01101001"), name)
            self.assertEqual(column(nl, "C", ["x", "y", "z"]), list("00010111"), name)

    def test_final_s25_f25_part1_incrementer_three_half_adders(self):
        nl = fig("incrementer3")
        self.assertEqual(C.check(nl, {"only": ["HA"], "require": {"HA": 3}}), [])
        for a in range(8):
            out = C.evaluate(nl, {"A%d" % i: (a >> i) & 1 for i in range(3)})
            self.assertEqual(sum(int(out["S%d" % i]) << i for i in range(3)) + (int(out["C3"]) << 3), a + 1)

    def test_final_s25_f25_part1_decrementer_half_adders_and_gates(self):
        nl = fig("decrementer3")
        for a in range(8):
            out = C.evaluate(nl, {"A%d" % i: (a >> i) & 1 for i in range(3)})
            self.assertEqual(sum(int(out["D%d" % i]) << i for i in range(3)), (a - 1) % 8)
            self.assertEqual(int(out["B3"]), int(a == 0))
        self.assertEqual(C.decrementer(4) and C.check(C.decrementer(4), {"require": {"HA": 4}}), [])


class TestMuxDecoderEncoder(unittest.TestCase):
    def _verify(self, nl, ms, vars_):
        col = column(nl, "F", list(vars_))
        self.assertEqual(col, [str(int(i in ms)) for i in range(2 ** len(vars_))])

    def test_mano_fig4_27_mux(self):
        r = C.mux_implementation([1, 2, 6, 7], ["x", "y", "z"], 4)
        self.assertEqual(r["data"], ["z", "z'", "0", "1"])
        self._verify(r["netlist"], [1, 2, 6, 7], "xyz")

    def test_mano_fig4_28_and_final_s25_extra_credit_q1_mux8(self):
        ms = [1, 3, 4, 11, 12, 13, 14, 15]
        r = C.mux_implementation(ms, list("ABCD"), 8)
        self.assertEqual(r["data"], ["D", "D", "D'", "0", "0", "D", "1", "1"])
        self._verify(r["netlist"], ms, "ABCD")
        self._verify(fig("fig4_28_mux"), ms, "ABCD")

    def test_final_f25_part4_q1_mux4_sum_1_3_4(self):
        r = C.mux_implementation([1, 3, 4], list("ABC"), 4)
        self.assertEqual(r["data"], ["C", "C", "C'", "0"])
        self._verify(r["netlist"], [1, 3, 4], "ABC")

    def test_final_f25_part4_q2_mux8(self):
        ms = [1, 3, 4, 12, 13, 14, 15]
        r = C.mux_implementation(ms, list("ABCD"), 8)
        self.assertEqual(r["data"], ["D", "D", "D'", "0", "0", "0", "1", "1"])
        self._verify(r["netlist"], ms, "ABCD")

    def test_final_s25_part4_q2_mux4_and_external_gates(self):
        ms = [1, 3, 4, 12, 13, 14, 15]
        r = C.mux_implementation(ms, list("ABCD"), 4)
        self.assertEqual(r["data"], ["D", "C'D'", "0", "1"])
        self._verify(r["netlist"], ms, "ABCD")
        self._verify(fig("mux_s25_mux4_gates"), ms, "ABCD")

    def test_final_p2_mux_questions_sigma_and_pi(self):
        self.assertEqual(C.parse_function("F1(A,B,C) = Π(1,3,4,5)", 3)[0], [0, 2, 6, 7])
        for ms, vs, size, data in [([0, 1, 2, 4], "ABC", 4, ["1", "C'", "C'", "0"]),
                                   ([0, 2, 6, 7], "ABC", 4, ["C'", "C'", "0", "1"]),
                                   ([0, 2, 4, 11, 13, 15], "ABCD", 8, ["D'", "D'", "D'", "0", "0", "D", "D", "D"])]:
            r = C.mux_implementation(ms, list(vs), size)
            self.assertEqual(r["data"], data)
            self._verify(r["netlist"], ms, vs)

    def test_final_s26_q3_majority_4_inputs(self):
        m = C.majority(4)
        self.assertEqual(m["minterms"], [7, 11, 13, 14, 15])
        self.assertEqual(m["mux"]["data"], ["0", "0", "0", "D", "0", "D", "D", "1"])
        self._verify(m["mux"]["netlist"], m["minterms"], "ABCD")
        self.assertEqual(C.majority(3)["sop"], "AB + AC + BC")     # Mano P4.6(a)

    def test_final_s25_part4_q3_decoder_and_or_gates(self):
        r = C.decoder_implementation({"F1": "x'yz' + xz", "F2": "xy'z' + x'y", "F3": "x'y'z' + xy"}, list("xyz"))
        self.assertEqual(r["minterms"], {"F1": [2, 5, 7], "F2": [2, 3, 4], "F3": [0, 6, 7]})
        for name, ms in r["minterms"].items():
            self.assertEqual(column(r["netlist"], name, list("xyz")), [str(int(i in ms)) for i in range(8)])
        self.assertEqual(C.check(r["netlist"], {"outputs": {"F1": "x'yz' + xz", "F2": "xy'z' + x'y",
                                                            "F3": "x'y'z' + xy"}, "require": {"DEC": 1},
                                                "allowed": ["DEC", "OR"]}), [])

    def test_mano_table_4_8_priority_encoder(self):
        r = C.priority_encoder("high-index")
        v = r["vars"]
        self.assertEqual(r["sop"]["V"], "D0 + D1 + D2 + D3")
        self.assertEqual(C.minterms_of(r["sop"]["x"], v), C.minterms_of("D2 + D3", v))
        self.assertEqual(C.minterms_of(r["sop"]["y"], v), C.minterms_of("D3 + D1D2'", v))
        self.assertEqual(r["table"], [["0", "0", "0", "0", "X", "X", "0"], ["1", "0", "0", "0", "0", "0", "1"],
                                      ["X", "1", "0", "0", "0", "1", "1"], ["X", "X", "1", "0", "1", "0", "1"],
                                      ["X", "X", "X", "1", "1", "1", "1"]])

    def test_final_s25_part3_q2_priority_encoder_d0_highest(self):
        r = C.priority_encoder("low-index")
        v = r["vars"]
        self.assertEqual(r["sop"]["x"], "D0'D1'")
        self.assertEqual(C.minterms_of(r["sop"]["y"], v)[1:], C.minterms_of("D0'D1 + D0'D2'", v)[1:])
        nl = r["netlist"]
        for i in range(1, 16):
            d = [(i >> (3 - k)) & 1 for k in range(4)]
            code = d.index(1)
            out = C.evaluate(nl, {"D%d" % k: d[k] for k in range(4)})
            self.assertEqual((int(out["x"]), int(out["y"]), int(out["V"])), (code >> 1, code & 1, 1))

    def test_final_s26_q4_excess3_to_bcd(self):
        r = C.code_converter("excess3-bcd")
        self.assertEqual(r["dontcare"], [0, 1, 2, 13, 14, 15])
        for d in range(10):
            vals = dict(zip("wxyz", format(d + 3, "04b")))
            out = C.evaluate(r["netlist"], vals)
            self.assertEqual("".join(out[o] for o in "ABCD"), format(d, "04b"))
        self.assertEqual(r["sop"]["D"], "z'")

    def test_mano_section_4_4_bcd_to_excess3_p131(self):
        r = C.code_converter("bcd-excess3")
        self.assertEqual(r["sop"], {"w": "A + BC + BD", "x": "B'C + B'D + BC'D'", "y": "C'D' + CD", "z": "D'"})

    def test_final_f25_part1_q3_bcd_to_seven_segment_blank_invalid(self):
        r = C.seven_segment()
        for seg, expr in r["sop"].items():
            ms = C.minterms_of(expr, ["A", "B", "C", "D"])
            want = [d for d in range(10) if seg in C.SEVEN_SEG[d]]
            self.assertEqual(ms, want, seg)            # codes 10..15 give 0 (blank)
        self.assertEqual(r["table"][8][1], "1111111")
        self.assertEqual(r["table"][12][1], "0000000")

    def test_final_s25_part6_three_state_muxes_fig4_30(self):
        nl = fig("fig4_30a_mux2_tristate")
        for a, b, s in itertools.product((0, 1), repeat=3):
            self.assertEqual(C.evaluate(nl, {"A": a, "B": b, "S": s})["Y"], str(b if s else a))
        nl = fig("fig4_30b_mux4_tristate")
        tt = C.truth_table(nl)
        self.assertEqual(tt["conflicts"], [])
        for i0, i1, i2, i3, s1, s0 in itertools.product((0, 1), repeat=6):
            out = C.evaluate(nl, {"I0": i0, "I1": i1, "I2": i2, "I3": i3, "S1": s1, "S0": s0, "E": 1})
            self.assertEqual(out["Y"], str([i0, i1, i2, i3][2 * s1 + s0]))
        self.assertEqual(C.evaluate(nl, {"I0": 1, "I1": 1, "I2": 1, "I3": 1, "S1": 0, "S0": 0, "E": 0})["Y"], "Z")

    def test_comparator2(self):
        r = C.comparator2()
        for a, b in itertools.product(range(4), range(4)):
            out = C.evaluate(r["netlist"], {"A1": a >> 1, "A0": a & 1, "B1": b >> 1, "B0": b & 1})
            self.assertEqual((out["G"], out["E"], out["L"]), (str(int(a > b)), str(int(a == b)), str(int(a < b))))


class TestComponents(unittest.TestCase):
    """Every component type in the ARCHITECTURE table."""

    def one(self, type_, params, ins, outs):
        nb = C.NB()
        cid = nb.add(type_, id="u", **params)
        for p in ins:
            nb.inp(p)
            nb.wire(p, "u." + p)
        for p in outs:
            nb.out(p, "u." + p)
        return nb.netlist(layout=False)

    def test_n_input_gates(self):
        fns = {"AND": lambda v: all(v), "OR": lambda v: any(v), "NAND": lambda v: not all(v),
               "NOR": lambda v: not any(v), "XOR": lambda v: sum(v) % 2, "XNOR": lambda v: 1 - sum(v) % 2}
        for t, fn in fns.items():
            for n in (2, 3, 4, 8):
                nb = C.NB()
                names = ["v%d" % i for i in range(n)]
                for v in names:
                    nb.inp(v)
                nb.out("F", nb.gate(t, names))
                nl = nb.netlist(layout=False)
                self.assertEqual(column(nl, "F"), func_column(lambda *b: fn(b), n), (t, n))

    def test_not_buf_const(self):
        nb = C.NB()
        nb.inp("a")
        nb.out("N", nb.gate("NOT", ["a"]))
        nb.out("B", nb.gate("BUF", ["a"]))
        nb.out("K", nb.const(1))
        tt = C.truth_table(nb.netlist(layout=False))
        self.assertEqual(tt["rows"], [["1", "0", "1"], ["0", "1", "1"]])

    def test_tri_and_bus_resolution(self):
        nl = self.one("TRI", {}, ["in", "en"], ["out"])
        self.assertEqual(column(nl, "out"), ["Z", "0", "Z", "1"])
        nl = self.one("TRI", {"active": "low"}, ["in", "en"], ["out"])
        self.assertEqual(column(nl, "out"), ["0", "Z", "1", "Z"])
        nb = C.NB()
        for v in ("a", "b", "e1", "e2"):
            nb.inp(v)
        o = nb.add("OUT", id="o", name="Y")
        for i, (src, en) in enumerate((("a", "e1"), ("b", "e2"))):
            t = nb.add("TRI", id="t%d" % i)
            nb.wire(src, t + ".in")
            nb.wire(en, t + ".en")
            nb.wire(t + ".out", "o.in")
        nl = nb.netlist(layout=False)
        self.assertEqual(C.validate(nl), [])
        tt = C.truth_table(nl)
        self.assertTrue(tt["conflicts"])                       # both enabled with a != b
        self.assertEqual(C.evaluate(nl, {"a": 1, "b": 0, "e1": 1, "e2": 0})["Y"], "1")
        self.assertEqual(C.evaluate(nl, {"a": 1, "b": 0, "e1": 1, "e2": 1})["Y"], "X")
        self.assertTrue(any("bus conflict" in p for p in C.check(nl, {"outputs": {"Y": "a"}, "vars": ["a", "b", "e1", "e2"]})))

    def test_ha_fa_add4(self):
        nl = self.one("HA", {}, ["a", "b"], ["s", "c"])
        self.assertEqual(column(nl, "s"), list("0110"))
        self.assertEqual(column(nl, "c"), list("0001"))
        nl = self.one("FA", {}, ["a", "b", "cin"], ["s", "cout"])
        self.assertEqual(column(nl, "s"), list("01101001"))
        self.assertEqual(column(nl, "cout"), list("00010111"))
        nl = self.one("ADD4", {}, ["a%d" % i for i in range(4)] + ["b%d" % i for i in range(4)] + ["cin"],
                      ["s%d" % i for i in range(4)] + ["cout"])
        for a, b, c in itertools.product(range(16), range(16), (0, 1)):
            vals = {"cin": c}
            vals.update({"a%d" % i: (a >> i) & 1 for i in range(4)})
            vals.update({"b%d" % i: (b >> i) & 1 for i in range(4)})
            out = C.evaluate(nl, vals)
            self.assertEqual(sum(int(out["s%d" % i]) << i for i in range(4)) + 16 * int(out["cout"]), a + b + c)

    def test_mux_2_4_8_s0_is_lsb_and_enable(self):
        for size in (2, 4, 8):
            k = size.bit_length() - 1
            ins = ["i%d" % i for i in range(size)] + ["s%d" % i for i in range(k)]
            nl = self.one("MUX", {"size": size}, ins, ["y"])
            for bits in itertools.product((0, 1), repeat=len(ins)):
                env = dict(zip(ins, bits))
                sel = sum(env["s%d" % i] << i for i in range(k))
                self.assertEqual(C.evaluate(nl, env)["y"], str(env["i%d" % sel]))
        nl = self.one("MUX", {"size": 2}, ["i0", "i1", "s0", "en"], ["y"])
        self.assertEqual(C.evaluate(nl, {"i0": 1, "i1": 1, "s0": 0, "en": 0})["y"], "0")
        self.assertEqual(C.evaluate(nl, {"i0": 1, "i1": 0, "s0": 0, "en": 1})["y"], "1")

    def test_decoder_enable_modes(self):
        for n in (2, 3):
            for mode in ("none", "high", "low"):
                ins = ["a%d" % i for i in range(n)] + (["en"] if mode != "none" else [])
                outs = ["d%d" % i for i in range(2 ** n)]
                nl = self.one("DEC", {"n": n, "enable": mode}, ins, outs)
                for bits in itertools.product((0, 1), repeat=len(ins)):
                    env = dict(zip(ins, bits))
                    on = mode == "none" or env["en"] == (1 if mode == "high" else 0)
                    idx = sum(env["a%d" % i] << i for i in range(n))
                    out = C.evaluate(nl, env)
                    self.assertEqual([out[o] for o in outs], [str(int(on and i == idx)) for i in range(2 ** n)])

    def test_encoder_4_both_priorities_and_8(self):
        ins = ["d0", "d1", "d2", "d3"]
        for prio, pick in (("high-index", max), ("low-index", min)):
            nl = self.one("ENC", {"n": 4, "priority": prio}, ins, ["x", "y", "v"])
            for bits in itertools.product((0, 1), repeat=4):
                out = C.evaluate(nl, dict(zip(ins, bits)))
                act = [i for i in range(4) if bits[i]]
                code = pick(act) if act else 0
                self.assertEqual((out["x"], out["y"], out["v"]), (str(code >> 1), str(code & 1), str(int(bool(act)))))
        ins8 = ["d%d" % i for i in range(8)]
        nl = self.one("ENC", {"n": 8}, ins8, ["x", "y", "z", "v"])
        out = C.evaluate(nl, dict(zip(ins8, [1, 0, 0, 0, 0, 1, 0, 0])))
        self.assertEqual((out["x"], out["y"], out["z"], out["v"]), ("1", "0", "1", "1"))

    def test_flip_flops_edges(self):
        for t, data, fn in (("DFF", ["d"], lambda q, d: d), ("TFF", ["t"], lambda q, t: q ^ t),
                            ("JKFF", ["j", "k"], lambda q, j, k: (j & (1 - q)) | ((1 - k) & q))):
            for edge in ("pos", "neg"):
                nb = C.NB()
                for p in data + ["clk"]:
                    nb.inp(p)
                nb.add(t, id="ff", edge=edge)
                for p in data + ["clk"]:
                    nb.wire(p, "ff." + p)
                nb.out("Q", "ff.q")
                nb.out("Qn", "ff.qn")
                nl = nb.netlist(layout=False)
                import random
                rng = random.Random(t + edge)
                waves = {p: "" for p in data}
                clk = ""
                q, expect = 0, []
                prev_clk = None
                prev_data = None
                for step in range(40):
                    c = "01"[step % 2]
                    vals = {p: rng.choice("01") for p in data}
                    if prev_clk is not None and ((edge == "pos" and prev_clk == "0" and c == "1") or
                                                 (edge == "neg" and prev_clk == "1" and c == "0")):
                        q = fn(q, *[int(prev_data[p]) for p in data])
                    expect.append(str(q))
                    for p in data:
                        waves[p] += vals[p]
                    clk += c
                    prev_clk, prev_data = c, vals
                waves["clk"] = clk
                r = C.simulate_sequence(nl, waves, clock="clk")
                self.assertEqual(r["outputs"]["Q"], "".join(expect), (t, edge))
                self.assertEqual(r["outputs"]["Qn"], "".join("1" if e == "0" else "0" for e in expect))

    def test_sr_latch_mano_fig5_3_nor_and_fig5_4_nand(self):
        nl = self.one("SRLATCH", {}, ["s", "r"], ["q", "qn"])
        r = C.simulate_sequence(nl, {"s": "10001", "r": "00101"})
        self.assertEqual(r["outputs"]["q"], "11000")      # set, hold, reset, hold, forbidden (Q = Q' = 0)
        self.assertEqual(r["outputs"]["qn"], "00110")
        nl = self.one("SRLATCH", {"style": "nand"}, ["s", "r"], ["q", "qn"])
        r = C.simulate_sequence(nl, {"s": "01110", "r": "11010"})
        self.assertEqual(r["outputs"]["q"], "11001")      # S'=0 sets; R'=0 resets; both 0 -> Q = Q' = 1
        self.assertEqual(r["outputs"]["qn"], "00111")

    def test_d_latch_level_sensitive(self):
        nl = self.one("DLATCH", {}, ["d", "en"], ["q", "qn"])
        r = C.simulate_sequence(nl, {"d": "101101", "en": "110011"})
        self.assertEqual(r["outputs"]["q"], "100001")

    def test_cross_coupled_nor_gates_latch(self):
        nb = C.NB()
        nb.inp("S")
        nb.inp("R")
        nb.add("NOR", id="g1", n=2)
        nb.add("NOR", id="g2", n=2)
        nb.wire("R", "g1.in0")
        nb.wire("g2.out", "g1.in1")
        nb.wire("S", "g2.in0")
        nb.wire("g1.out", "g2.in1")
        nb.out("Q", "g1")
        nl = nb.netlist(layout=False)
        self.assertTrue(any("combinational loop" in e for e in C.validate(nl)))
        r = C.simulate_sequence(nl, {"S": "1000", "R": "0010"})
        self.assertEqual(r["outputs"]["Q"], "1100")

    def test_fig5_15_d_flipflop_circuit_matches_final_s25_fsm(self):
        nl = fig("fig5_15_seq")
        x = "010110111011110"
        r = C.simulate_sequence(nl, {"x": x}, clock="clk")
        self.assertEqual(r["outputs"]["y"], "001001000100001")
        self.assertEqual("".join(s["state"]["A"] + s["state"]["B"] for s in r["slots"][:6]), "000001000111")


class TestValidationAndCheck(unittest.TestCase):
    def base(self):
        return {"components": [{"id": "x", "type": "IN", "name": "x"}, {"id": "y", "type": "IN", "name": "y"},
                               {"id": "g3", "type": "AND", "n": 2}, {"id": "F", "type": "OUT", "name": "F"}],
                "wires": [{"from": "x.out", "to": "g3.in0"}, {"from": "g3.out", "to": "F.in"}]}

    def test_floating_input_message(self):
        self.assertIn("the AND gate g3 has input in1 unconnected", C.validate(self.base()))

    def test_unknown_type_bad_pin_unconnected_output(self):
        nl = self.base()
        nl["components"].append({"id": "g9", "type": "NAN"})
        nl["wires"].append({"from": "y.out", "to": "g3.in5"})
        nl["components"].append({"id": "G", "type": "OUT", "name": "G"})
        errs = C.validate(nl)
        self.assertTrue(any("unknown type 'NAN'" in e for e in errs))
        self.assertTrue(any("has no pin 'in5'" in e for e in errs))
        self.assertIn("output G is not connected to anything", errs)

    def test_multiple_drivers_and_loop(self):
        nl = self.base()
        nl["wires"] += [{"from": "y.out", "to": "g3.in1"}, {"from": "y.out", "to": "F.in"}]
        self.assertTrue(any("driven by" in e for e in C.validate(nl)))
        loop = {"components": [{"id": "a", "type": "IN", "name": "a"}, {"id": "g1", "type": "AND"},
                               {"id": "g2", "type": "NOT"}, {"id": "F", "type": "OUT", "name": "F"}],
                "wires": [{"from": "a", "to": "g1.in0"}, {"from": "g2.out", "to": "g1.in1"},
                          {"from": "g1.out", "to": "g2.in"}, {"from": "g1", "to": "F"}]}
        self.assertTrue(any(e.startswith("combinational loop: g1 -> g2 -> g1") for e in C.validate(loop)))
        with self.assertRaises(C.CircuitError):
            C.truth_table(loop)

    def test_check_constraints_and_function(self):
        nl = C.build_from_expr("x ^ y")
        self.assertEqual(C.check(nl, {"circuit": {"outputs": {"F": "xy' + x'y"}}}), [])
        probs = C.check(nl, {"outputs": {"F": "xy' + x'y"}, "allowed": ["AND", "OR", "NOT"]})
        self.assertTrue(any("XOR gate" in p and "not allowed" in p for p in probs))
        probs = C.check(nl, {"outputs": {"F": "xy"}})
        self.assertTrue(probs[0].startswith("F is wrong for 3 input combinations"))
        probs = C.check(nl, {"outputs": {"G": "x"}, "vars": ["x", "y", "z"]})
        self.assertIn("the circuit has no input named z", probs)
        probs = C.check(C.build_from_expr("xyz + x'y'z'"), {"outputs": {"F": "xyz + x'y'z'"}, "max_gate_inputs": 2})
        self.assertTrue(any("at most 2 are allowed" in p for p in probs))
        probs = C.check(fig("full_adder_ha_blocks"), {"outputs": {"S": "x^y^z", "C": "xy+xz+yz"},
                                                      "require": {"HA": 3}})
        self.assertIn("the design needs exactly 3 half adders; it has 2", probs)
        probs = C.check(fig("full_adder_ha_blocks"), {"only": ["HA"]})
        self.assertTrue(any(p.startswith("only HA may be used") for p in probs))
        self.assertEqual(C.check(nl, {"outputs": {"F": {"minterms": [1, 2], "vars": ["x", "y"]}}}), [])
        self.assertEqual(C.check(nl, {"outputs": {"F": "Σ(1,2)"}, "vars": ["x", "y"]}), [])
        # don't-cares are ignored
        self.assertEqual(C.check(nl, {"outputs": {"F": {"minterms": [1], "dontcare": [2], "vars": ["x", "y"]}}}), [])

    def test_repeated_input_labels_share_a_signal(self):
        self.assertEqual(C.truth_table(fig("fig4_2"))["inputs"], ["A", "B", "C"])


class TestExpressionsAndBuild(unittest.TestCase):
    def test_notation(self):
        for text, ms in [("x'y + xy'", [1, 2]), ("x′y + xy′", [1, 2]), ("~x&y | x&!y", [1, 2]), ("x ⊕ y", [1, 2]),
                         ("x ^ y", [1, 2]), ("(x ⊙ y)'", [1, 2]), ("¬x·y + x*y'", [1, 2])]:
            self.assertEqual(C.minterms_of(text, ["x", "y"]), ms, text)
        self.assertEqual(C.minterms_of("A0B0 + C0'", ["A0", "B0", "C0"]), [0, 2, 4, 6, 7])
        self.assertEqual(C.minterms_of("F(x,y,z) = (x+z)y'", ["x", "y", "z"]), [1, 4, 5])   # Quiz 4 Q5

    def test_quiz5_build_circuit_z_xplusy_complement_xor_x(self):
        nl = C.build_from_expr("(z(x+y)')^x", ["x", "y", "z"])
        self.assertEqual(column(nl, "F"), func_column(lambda x, y, z: (z & (1 - (x | y))) ^ x, 3))

    def test_quiz3_q6_circuit_x_plus_y_complement(self):
        nl = fig("quiz3_circuit")
        tt = C.truth_table(nl)
        self.assertEqual(tt["inputs"], ["x", "y"])
        self.assertEqual("".join(r[0] for r in tt["rows"]), "1011")
        self.assertEqual(fig("quiz3_circuit")["meta"]["answer"]["timing"]["signals"][2]["wave"], "1011")

    def test_minimize(self):
        self.assertEqual(C.minimize(["x", "y", "z"], [1, 2, 3]), "x'y + x'z")    # Quiz 6: F = Σ(1,2,3)
        self.assertEqual(C.minimize(["x", "y", "z"], [0, 2, 3, 7]), "x'z' + yz")  # Quiz 6: G = Σ(0,2,3,7)
        self.assertEqual(C.minimize(["x", "y"], []), "0")
        self.assertEqual(C.minimize(["x", "y"], [0, 1, 2, 3]), "1")


class TestFiguresAndGenerators(unittest.TestCase):
    def test_every_circuit_figure_is_valid(self):
        files = glob.glob(os.path.join(ROOT, "figures", "*.json"))
        self.assertGreaterEqual(len(files), 10)
        for f in files:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertIn("meta", d, f)
            self.assertIn("source", d["meta"], f)
            self.assertIn("answer", d["meta"], f)
            if d["kind"] == "circuit":
                self.assertEqual(C.validate(d), [], f)
                for c in d["components"]:
                    self.assertIn("x", c, "%s: %s has no position" % (f, c["id"]))

    def test_generators_answers_pass_their_own_checks(self):
        for kind in C.GEN_KINDS:
            for seed in range(1, 13):
                q = C.generate(kind, seed)
                self.assertEqual(q["id"], "gen:%s:%d" % (kind, seed))
                self.assertTrue(q["parts"])
                for p in q["parts"]:
                    self.assertIn(p["answer_kind"], ("text", "expr", "number", "bits", "truthtable", "circuit"))
                    if p["answer_kind"] == "circuit":
                        self.assertEqual(C.check(p["answer"], p["check"]), [], (kind, seed))
                    if p["answer_kind"] == "truthtable":
                        for o, col in p["check"]["rows"].items():
                            k = p["answer"]["outputs"].index(o)
                            self.assertEqual([int(r[k]) for r in p["answer"]["rows"]], col)
                self.assertEqual(C.generate(kind, seed), q)     # deterministic
                self.assertIsInstance(C.solve(q["id"]), str)

    def test_generated_delay_and_analysis_answers_match_engines(self):
        for seed in range(1, 8):
            q = C.generate("delay", seed)
            self.assertEqual(q["parts"][0]["answer"]["text"], "%g" % C.propagation_delay(q["figures"][0], self._delays(q))["total"])
            q = C.generate("analyze", seed)
            nl = q["figures"][0]
            for p in q["parts"][:-1]:
                name = p["config"]["label"].split()[0]
                self.assertEqual(C.minterms_of(p["answer"]["text"], p["config"]["vars"]),
                                 [i for i, r in enumerate(C.truth_table(nl)["rows"])
                                  if r[C.truth_table(nl)["outputs"].index(name)] == "1"])

    def _delays(self, q):
        if "ALL gates" in q["prompt"]:
            return int(q["prompt"].split("have a ")[1].split(" ns")[0])
        xor = int(q["prompt"].split("delay of ")[1].split(" ns")[0])
        return {"XOR": xor, "NOT": 5, "default": 10}

    def test_cli_smoke(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(C.main(["delay", os.path.join(ROOT, "figures", "p4_16.json"), "--gate", "5"]), 0)
            self.assertEqual(C.main(["addsub", "--a", "0111", "--b", "0110", "--m", "0"]), 0)
            self.assertEqual(C.main(["mux", "Σ(1,3,4)", "--vars", "A,B,C", "--size", "4"]), 0)
            self.assertEqual(C.main(["analyze", os.path.join(ROOT, "figures", "fig4_2.json")]), 0)
            self.assertEqual(C.main(["gen", "list"]), 0)
        out = buf.getvalue()
        self.assertIn("Total propagation delay = longest path = 15 ns", out)
        self.assertIn("ANSWER: S3S2S1S0 = 1101  C = 0  V = 1", out)
        self.assertIn("AB = 10 -> I2 (minterms 4, 5): F = C'", out)


if __name__ == "__main__":
    unittest.main()
