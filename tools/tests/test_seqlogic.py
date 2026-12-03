"""Tests for tools/seqlogic.py (Mano 5e Chapter 5) and the final s25 extra-credit state diagram.
Run from the repo root: python3 -m unittest discover -s tools/tests"""

import contextlib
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

import circuits  # noqa: E402
import seqlogic as S  # noqa: E402


def load(name):
    with open(os.path.join(ROOT, "figures", name + ".json"), encoding="utf-8") as f:
        return json.load(f)


TABLE_5_2 = [["00", "0", "00", "0"], ["00", "1", "01", "0"], ["01", "0", "00", "1"], ["01", "1", "11", "0"],
             ["10", "0", "00", "1"], ["10", "1", "10", "0"], ["11", "0", "00", "1"], ["11", "1", "10", "0"]]


class TestFinalS25ExtraCredit(unittest.TestCase):
    def setUp(self):
        self.d = load("fsm_s25")

    def test_final_s25_extra_credit_fsm_input_010110111011110_from_00(self):
        r = S.run(self.d, "010110111011110", "00")
        self.assertEqual(r["outputs"], "001001000100001")
        self.assertEqual(r["states"], ["00", "00", "01", "00", "01", "11", "00", "01", "11", "10", "00", "01", "11",
                                       "10", "10", "00"])
        self.assertEqual([(s["state"], s["input"], s["next"], s["output"]) for s in r["steps"][:6]],
                         [("00", "0", "00", "0"), ("00", "1", "01", "0"), ("01", "0", "00", "1"),
                          ("00", "1", "01", "0"), ("01", "1", "11", "0"), ("11", "0", "00", "1")])
        meta = self.d["meta"]["answer"]
        self.assertEqual(meta["outputs"], r["outputs"])
        self.assertEqual(meta["states"], r["states"])

    def test_fsm_s25_is_mano_fig5_16_table_5_2(self):
        self.assertEqual(S.diagram_to_table(self.d)["rows"], TABLE_5_2)

    def test_mano_table_5_2_from_fig5_15_input_equations(self):
        a = S.analyze({"inputs": ["x"], "flipflops": ["A:D=Ax+Bx", "B:D=A'x"], "outputs": {"y": "(A+B)x'"}})
        self.assertEqual(a["table_rows"], TABLE_5_2)
        self.assertEqual(S.diagram_to_table(a["diagram"])["rows"], TABLE_5_2)

    def test_fsm_matches_flipflop_circuit_simulation(self):
        r = circuits.simulate_sequence(load("fig5_15_seq"), {"x": "010110111011110"}, clock="clk")
        self.assertEqual(r["outputs"]["y"], S.run(self.d, "010110111011110", "00")["outputs"])


class TestFlipFlops(unittest.TestCase):
    def test_mano_table_5_1_characteristic_tables(self):
        self.assertEqual(S.characteristic_table("JK")["rows"],
                         [["0", "0", "Q(t)", "No change"], ["0", "1", "0", "Reset"], ["1", "0", "1", "Set"],
                          ["1", "1", "Q'(t)", "Complement"]])
        self.assertEqual(S.characteristic_table("T")["equation"], "Q(t+1) = T ⊕ Q = TQ' + T'Q")
        self.assertEqual(S.characteristic_table("D")["equation"], "Q(t+1) = D")
        self.assertEqual(S.characteristic_table("JK")["equation"], "Q(t+1) = JQ' + K'Q")

    def test_characteristic_equations_brute_force(self):
        for ff in ("D", "JK", "T"):
            full = S.characteristic_table(ff, full=True)
            ins = full["header"][:-1]
            ast = circuits.parse_expr(S.CHAR_EXPR[ff])
            for row in full["rows"]:
                env = {v: int(b) for v, b in zip(ins, row[:-1])}
                self.assertEqual(int(row[-1]), circuits.eval_expr(ast, env), (ff, row))

    def test_mano_table_5_12_excitation_tables_consistent(self):
        self.assertEqual(S.excitation_table("JK")["rows"], [["0", "0", "0", "X"], ["0", "1", "1", "X"],
                                                           ["1", "0", "X", "1"], ["1", "1", "X", "0"]])
        self.assertEqual(S.excitation_table("T")["rows"], [["0", "0", "0"], ["0", "1", "1"], ["1", "0", "1"],
                                                          ["1", "1", "0"]])
        for ff in ("JK", "T", "D", "SR"):
            t = S.excitation_table(ff)
            names = t["header"][2:]
            for row in t["rows"]:
                q, nq = int(row[0]), int(row[1])
                choices = [(0, 1) if v == "X" else (int(v),) for v in row[2:]]
                for vals in itertools.product(*choices):
                    self.assertEqual(S.next_state(ff, q, **dict(zip(names, vals))), nq, (ff, row, vals))

    def test_mano_fig5_3_and_5_4_latches(self):
        q = 0
        seq = []
        for s, r in ((1, 0), (0, 0), (0, 1), (0, 0)):
            q, qn = S.sr_latch(s, r, q)
            seq.append((q, qn))
        self.assertEqual(seq, [(1, 0), (1, 0), (0, 1), (0, 1)])
        self.assertEqual(S.sr_latch(1, 1, 1), (0, 0))                    # forbidden: both outputs 0
        self.assertEqual(S.sr_latch(0, 0, 0, "nand"), (1, 1))            # NAND forbidden: both outputs 1
        self.assertEqual(S.sr_latch(0, 1, 0, "nand"), (1, 0))            # S' = 0 sets
        self.assertEqual([S.d_latch(0, 1, 0), S.d_latch(1, 1, 0), S.d_latch(1, 0, 1)], [0, 1, 0])

    def test_final_s25_part5_q4_flip_flops_for_26_letters(self):
        self.assertEqual(S.ff_count(26), 5)
        self.assertEqual(S.ff_count(4), 2)        # quiz 3: four seasons
        self.assertEqual(S.ff_count(12), 4)       # quiz 3 v2: twelve months
        self.assertEqual(S.ff_count(32), 5)
        self.assertEqual(S.ff_count(33), 6)

    def test_facts_cover_final_s25_part5(self):
        for k in ("combinational_vs_sequential", "latch_vs_flipflop", "clock_edges", "three_state"):
            self.assertIn(k, S.FACTS)
        self.assertIn("0 -> 1", S.FACTS["clock_edges"])


class TestAnalysisMano55(unittest.TestCase):
    def test_mano_table_5_4_jk_flip_flops(self):
        a = S.analyze({"inputs": ["x"], "flipflops": [{"name": "A", "type": "JK", "J": "B", "K": "Bx'"},
                                                      {"name": "B", "type": "JK", "J": "x'", "K": "A'x + Ax'"}]})
        self.assertEqual([r[2] for r in a["table_rows"]], ["01", "00", "11", "10", "11", "10", "00", "11"])
        self.assertEqual([" ".join(r["ff_inputs"][c] for c in ("JA", "KA", "JB", "KB")) for r in a["rows"]],
                         ["0 0 1 0", "0 0 0 1", "1 1 1 0", "1 0 0 1", "0 0 1 1", "0 0 0 0", "1 1 1 1", "1 0 0 0"])
        # state equation A(t+1) = A'B + AB' + Ax (Mano p.213); ours may pick the tied cover with Bx
        ms = circuits.minterms_of(a["state_equations"]["A"].split("=")[-1], ["A", "B", "x"])
        self.assertEqual(ms, circuits.minterms_of("A'B + AB' + Ax", ["A", "B", "x"]))

    def test_mano_table_5_5_t_flip_flops_binary_counter(self):
        a = S.analyze({"flipflops": ["A:T=Bx", "B:T=x"], "outputs": {"y": "AB"}})
        self.assertEqual(a["inputs"], ["x"])
        self.assertEqual(a["table_rows"], [["00", "0", "00", "0"], ["00", "1", "01", "0"], ["01", "0", "01", "0"],
                                           ["01", "1", "10", "0"], ["10", "0", "10", "0"], ["10", "1", "11", "0"],
                                           ["11", "0", "11", "1"], ["11", "1", "00", "1"]])

    def test_mano_fig5_17_d_flipflop_two_inputs_multibit_labels(self):
        a = S.analyze({"inputs": ["x", "y"], "flipflops": ["A:D=A^x^y"]})
        self.assertEqual([r[2] for r in a["table_rows"]], list("01101001"))
        d = {"states": [{"id": "0"}, {"id": "1"}],
             "transitions": [{"from": "0", "to": "0", "label": "00, 11"}, {"from": "0", "to": "1", "label": "01, 10"},
                             {"from": "1", "to": "1", "label": "00, 11"}, {"from": "1", "to": "0", "label": "01, 10"}]}
        r = S.run(d, "01 10 11 01", "0")
        self.assertEqual(r["states"], ["0", "1", "0", "0", "1"])

    def test_moore_states_with_outputs_fig5_20b(self):
        d = {"states": [{"id": "00/0"}, {"id": "01/0"}, {"id": "10/0"}, {"id": "11/1"}],
             "transitions": [{"from": "00", "to": "00", "label": "0"}, {"from": "00", "to": "01", "label": "1"},
                             {"from": "01", "to": "01", "label": "0"}, {"from": "01", "to": "10", "label": "1"},
                             {"from": "10", "to": "10", "label": "0"}, {"from": "10", "to": "11", "label": "1"},
                             {"from": "11", "to": "11", "label": "0"}, {"from": "11", "to": "00", "label": "1"}]}
        r = S.run(d, "11110", "00")
        self.assertEqual(r["states"], ["00", "01", "10", "11", "00", "00"])
        self.assertEqual(r["outputs"], "00010")
        self.assertEqual(S.diagram_to_table(d)["model"], "moore")


class TestChecksAndGenerators(unittest.TestCase):
    def test_check_statetable(self):
        spec = {"statetable": {"rows": TABLE_5_2, "key_cols": 2}}
        self.assertEqual(S.check_statetable({"rows": list(reversed(TABLE_5_2))}, spec), [])
        bad = [list(r) for r in TABLE_5_2]
        bad[3][2] = "10"
        probs = S.check_statetable({"rows": bad[:-1]}, spec)
        self.assertIn("row 01 1: expected 11 0, got 10 0", probs)
        self.assertIn("missing row for 11 1", probs)
        ex = S.excitation_table("JK")
        self.assertEqual(S.check_statetable({"rows": [["0", "0", "0", "x"], ["0", "1", "1", "X"], ["1", "0", "X", "1"],
                                                      ["1", "1", "x", "0"]]}, {"rows": ex["rows"], "key_cols": 2}), [])

    def test_check_statediagram(self):
        d = load("fsm_s25")
        self.assertEqual(S.check_statediagram(d, {"statediagram": d}), [])
        wrong = json.loads(json.dumps(d))
        wrong["transitions"][3]["to"] = "10"
        wrong["transitions"] = wrong["transitions"][:-1]
        probs = S.check_statediagram(wrong, d)
        self.assertIn("from 01 on input 1 the next state should be 11, not 10", probs)
        self.assertTrue(any("state 10 has no arc for input 0" in p for p in probs))

    def test_generators(self):
        for kind in S.GEN_KINDS:
            for seed in range(1, 15):
                q = S.generate(kind, seed)
                self.assertEqual(q["id"], "gen:%s:%d" % (kind, seed))
                self.assertEqual(q["topic"], "sequential")
                for p in q["parts"]:
                    ch = p.get("check", {})
                    if "statetable" in ch:
                        self.assertEqual(S.check_statetable(p["answer"], ch["statetable"]), [])
                    if "statediagram" in ch:
                        self.assertEqual(S.check_statediagram(p["answer"], ch["statediagram"]), [])
                self.assertEqual(S.generate(kind, seed), q)
                self.assertIsInstance(S.solve(q["id"]), str)
        q = S.generate("fsm", 3)
        inp = q["prompt"].split("sequence of ")[1].split(" ")[0]
        self.assertEqual(S.run(q["figures"][0], inp, "00")["outputs"], q["parts"][1]["answer"]["text"])
        self.assertNotIn("analyze", S.GEN_KINDS)          # circuits.py owns the "analyze" kind

    def test_cli_smoke(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(S.main(["run", os.path.join(ROOT, "figures", "fsm_s25.json"), "--input",
                                     "010110111011110", "--start", "00"]), 0)
            self.assertEqual(S.main(["char", "JK"]), 0)
            self.assertEqual(S.main(["analyze", "--ff", "A:T=Bx", "--ff", "B:T=x", "--out", "y=AB"]), 0)
            self.assertEqual(S.main(["ffcount", "26"]), 0)
        out = buf.getvalue()
        self.assertIn("Output sequence: 001001000100001", out)
        self.assertIn("Q(t+1) = JQ' + K'Q", out)
        self.assertIn("26 states need 5 flip-flops", out)


if __name__ == "__main__":
    unittest.main()
