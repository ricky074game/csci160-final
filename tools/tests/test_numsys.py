"""numsys.py against Mano & Ciletti 5e Chapter 1 examples and the CSCI 160 quizzes.
Run from the repo root: python3 -m unittest discover -s tools/tests"""

import os
import sys
import unittest
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numsys as ns  # noqa: E402


class TestBaseConversion(unittest.TestCase):
    def test_example_1_1_decimal_41_to_binary(self):
        r = ns.convert("41", 10, 2)
        self.assertEqual(r["answer"], "101001")
        self.assertIn("41 / 2 = 20  remainder 1", r["text"])

    def test_example_1_2_decimal_153_to_octal(self):
        self.assertEqual(ns.convert("153", 10, 8)["answer"], "231")

    def test_example_1_3_fraction_0_6875_to_binary(self):
        r = ns.convert("0.6875", 10, 2)
        self.assertEqual(r["answer"], "0.1011")
        self.assertTrue(r["exact"])

    def test_example_1_4_fraction_0_513_to_octal_truncated(self):
        r = ns.convert("0.513", 10, 8, max_frac=6)
        self.assertEqual(r["answer"], "0.406517…")
        self.assertFalse(r["exact"])

    def test_example_1_4_combined(self):
        self.assertEqual(ns.convert("41.6875", 10, 2)["answer"], "101001.1011")
        self.assertEqual(ns.convert("153.513", 10, 8, max_frac=6)["answer"], "231.406517…")

    def test_section_1_2_to_decimal(self):
        self.assertEqual(ns.convert("4021.2", 5, 10)["answer"], "511.4")
        self.assertEqual(ns.convert("127.4", 8, 10)["answer"], "87.5")
        self.assertEqual(ns.convert("B65F", 16, 10)["answer"], "46687")
        self.assertEqual(ns.convert("110101", 2, 10)["answer"], "53")

    def test_section_1_4_grouping(self):
        b = "10110001101011.111100000110"
        self.assertEqual(ns.convert(b, 2, 8)["answer"], "26153.7406")
        self.assertEqual(ns.convert("10110001101011.11110010", 2, 16)["answer"], "2C6B.F2")
        self.assertEqual(ns.convert("673.124", 8, 2)["answer"], "110111011.0010101")
        self.assertEqual(ns.convert("306.D", 16, 2)["answer"], "1100000110.1101")

    def test_hex_to_octal_via_binary_and_round_trip(self):
        self.assertEqual(ns.convert("FFF", 16, 8)["answer"], "7777")
        for v in ("156.25", "0.75", "1000", "3.375"):
            for b in (2, 3, 5, 7, 8, 12, 16):
                s = ns.convert(v, 10, b, max_frac=20)
                if s["exact"]:
                    self.assertEqual(ns.parse_number(s["answer"], b), Fraction(v))

    def test_quiz1_style_156_25(self):
        self.assertEqual(ns.convert("156.25", 10, 2)["answer"], "10011100.01")

    def test_parse_number_wrappers(self):
        self.assertEqual(ns.parse_number("(1011)₂", 2), 11)
        self.assertEqual(ns.parse_number("-1A.8", 16), Fraction(-53, 2))
        with self.assertRaises(ValueError):
            ns.parse_number("129", 2)


class TestComplements(unittest.TestCase):
    def test_section_1_5_nines_complement(self):
        self.assertEqual(ns.complement("546700", 10, "9s")["answer"], "453299")
        self.assertEqual(ns.complement("012398", 10, "r-1")["answer"], "987601")

    def test_section_1_5_ones_complement(self):
        self.assertEqual(ns.complement("1011000", 2, "1s")["answer"], "0100111")
        self.assertEqual(ns.complement("0101101", 2, "1s")["answer"], "1010010")

    def test_section_1_5_radix_complement(self):
        self.assertEqual(ns.complement("2389", 10, "10s")["answer"], "7611")
        self.assertEqual(ns.complement("101100", 2, "2s")["answer"], "010100")
        self.assertEqual(ns.complement("012398", 10, "r")["answer"], "987602")
        self.assertEqual(ns.complement("246700", 10, "r")["answer"], "753300")
        self.assertEqual(ns.complement("1101100", 2, "r")["answer"], "0010100")
        self.assertEqual(ns.complement("0110111", 2, "r")["answer"], "1001001")

    def test_radix_complement_of_zero_is_zero(self):
        self.assertEqual(ns.complement("0000", 2, "r")["answer"], "0000")

    def test_radix_point_restored(self):
        self.assertEqual(ns.complement("101.1", 2, "r")["answer"], "010.1")

    def test_hex_and_octal(self):
        self.assertEqual(ns.complement("3A7", 16, "r-1")["answer"], "C58")
        self.assertEqual(ns.complement("3A7", 16, "r")["answer"], "C59")
        self.assertEqual(ns.complement("0750", 8, "r")["answer"], "7030")


class TestSubtractionWithComplements(unittest.TestCase):
    def test_example_1_5(self):
        r = ns.subtract_with_complement("72532", "3250", 10, "r")
        self.assertEqual(r["answer"], "69282")
        self.assertEqual(r["end_carry"], 1)
        self.assertIn("96750", r["text"])

    def test_example_1_6(self):
        r = ns.subtract_with_complement("3250", "72532", 10, "r")
        self.assertEqual(r["answer"], "-69282")
        self.assertIn("30718", r["text"])

    def test_example_1_7(self):
        self.assertEqual(ns.subtract_with_complement("1010100", "1000011", 2, "r")["answer"], "0010001")
        self.assertEqual(ns.subtract_with_complement("1000011", "1010100", 2, "r")["answer"], "-0010001")

    def test_example_1_8_ones_complement_end_around_carry(self):
        r = ns.subtract_with_complement("1010100", "1000011", 2, "r-1")
        self.assertEqual(r["answer"], "0010001")
        self.assertIn("End-around carry", r["text"])
        self.assertEqual(ns.subtract_with_complement("1000011", "1010100", 2, "1s")["answer"], "-0010001")


class TestSignedNumbers(unittest.TestCase):
    def test_section_1_6_minus_9_three_ways(self):
        self.assertEqual(ns.encode_signed(-9, 8, "sm")["bits"], "10001001")
        self.assertEqual(ns.encode_signed(-9, 8, "1s")["bits"], "11110110")
        self.assertEqual(ns.encode_signed(-9, 8, "2s")["bits"], "11110111")
        self.assertEqual(ns.encode_signed(9, 8, "2s")["bits"], "00001001")

    def test_table_1_3_all_four_bit_signed_numbers(self):
        for v in range(-8, 8):
            b = ns.encode_signed(v, 4, "2s")["bits"]
            self.assertEqual(ns.value_of(b, "2s"), v)
        for v in range(-7, 8):
            self.assertEqual(ns.value_of(ns.encode_signed(v, 4, "1s")["bits"], "1s"), v)
            self.assertEqual(ns.value_of(ns.encode_signed(v, 4, "sm")["bits"], "sm"), v)
        self.assertEqual(ns.encode_signed(-8, 4, "2s")["bits"], "1000")
        self.assertEqual(ns.encode_signed(-5, 4, "1s")["bits"], "1010")
        self.assertEqual(ns.encode_signed(-5, 4, "sm")["bits"], "1101")
        with self.assertRaises(ValueError):
            ns.encode_signed(-8, 4, "sm")

    def test_section_1_6_11001_example(self):
        it = ns.interpret("11001")
        self.assertEqual(it["unsigned"]["value"], 25)
        self.assertEqual(it["signed-magnitude"]["value"], -9)

    def test_section_1_6_addition_examples(self):
        for a, b, want in ((6, 13, "00010011"), (-6, 13, "00000111"), (6, -13, "11111001"), (-6, -13, "11101101")):
            r = ns.add(a, b, 8, signed=True)
            self.assertEqual(r["sum"], want)
            self.assertFalse(r["overflow"])

    def test_section_1_6_subtraction_minus6_minus_minus13(self):
        r = ns.add(-6, -13, 8, signed=True, subtract=True)
        self.assertEqual(r["sum"], "00000111")
        self.assertEqual(r["carry_out"], 1)
        self.assertFalse(r["overflow"])

    def test_section_4_5_overflow_p143(self):
        r = ns.add(70, 80, 8, signed=True)
        self.assertEqual(r["sum"], "10010110")
        self.assertEqual((r["carry_into_msb"], r["carry_out"]), (1, 0))
        self.assertTrue(r["overflow"])
        r = ns.add(-70, -80, 8, signed=True)
        self.assertEqual(r["sum"], "01101010")
        self.assertEqual((r["carry_into_msb"], r["carry_out"]), (0, 1))
        self.assertTrue(r["overflow"])

    def test_ranges_section_1_8_and_p143(self):
        self.assertEqual(ns.signed_range(8, "2s"), (-128, 127))
        self.assertEqual(ns.signed_range(16, "unsigned"), (0, 65535))
        self.assertEqual(ns.signed_range(8, "sm"), (-127, 127))


class TestQuiz2Register(unittest.TestCase):
    def test_quiz2_10100001(self):
        r = ns.register_report("10100001")
        self.assertFalse(r["BCD"]["valid"])
        self.assertIn("1010 is not a BCD digit", r["BCD"]["answer"])
        self.assertEqual(r["unsigned"]["value"], 161)
        self.assertEqual(r["signed-2's-complement"]["value"], -95)
        self.assertEqual(r["signed-magnitude"]["value"], -33)
        self.assertEqual(r["signed-1's-complement"]["value"], -94)

    def test_quiz2_v2_11000011(self):
        r = ns.register_report("11000011")
        self.assertFalse(r["BCD"]["valid"])
        self.assertEqual(r["unsigned"]["value"], 195)
        self.assertEqual(r["signed-2's-complement"]["value"], -61)
        self.assertEqual(r["signed-magnitude"]["value"], -67)

    def test_quiz2_q5_fill_minus_62_and_minus_58(self):
        self.assertEqual(ns.encode_signed(-62, 8, "2s")["bits"], "11000010")
        self.assertEqual(ns.encode_signed(-58, 8, "2s")["bits"], "11000110")

    def test_final_f25_01000101(self):
        r = ns.register_report("01000101")
        self.assertEqual(r["BCD"]["answer"], "45")
        self.assertEqual(r["excess-3"]["answer"], "12")
        self.assertEqual(r["signed-magnitude"]["value"], 69)
        self.assertEqual(r["signed-2's-complement"]["value"], 69)

    def test_final_old_10000111(self):
        r = ns.register_report("10000111")
        self.assertEqual(r["BCD"]["answer"], "87")
        self.assertEqual(r["excess-3"]["answer"], "54")
        self.assertEqual(r["signed-magnitude"]["value"], -7)
        self.assertEqual(r["signed-1's-complement"]["value"], -120)
        self.assertEqual(r["signed-2's-complement"]["value"], -121)

    def test_section_1_8_register_1100001111001001(self):
        b = "1100001111001001"
        self.assertEqual(int(b, 2), 50121)
        self.assertEqual(ns.code_decode(b, "excess3")["answer"], "9096")
        self.assertIsNone(ns.code_decode(b, "bcd")["answer"])
        self.assertEqual(ns.ascii_decode(b[:8])["char"], "C")
        self.assertEqual(ns.ascii_decode(b[8:])["char"], "I")
        self.assertEqual(ns.ascii_decode(b[:8])["parity"], "even")
        self.assertEqual(ns.ascii_decode(b[8:])["parity"], "even")


class TestQuiz3(unittest.TestCase):
    def test_quiz3_bits_even_and_odd_parity(self):
        codes = [66, 73, 84, 83]
        self.assertEqual(ns.ascii_parity("BITS", "even", codes)["answer"],
                         ["01000010", "11001001", "11010100", "01010011"])
        self.assertEqual(ns.ascii_parity("BITS", "odd", codes)["answer"],
                         ["11000010", "01001001", "01010100", "11010011"])

    def test_quiz3_v2_byte(self):
        self.assertEqual(ns.ascii_parity("BYTE", "even")["answer"], ["01000010", "01011001", "11010100", "11000101"])

    def test_page_26_A_and_T(self):
        self.assertEqual(ns.ascii_parity("AT", "even")["answer"], ["01000001", "11010100"])
        self.assertEqual(ns.ascii_parity("AT", "odd")["answer"], ["11000001", "01010100"])

    def test_lecturer_notes_XOR_example(self):
        self.assertEqual(ns.ascii_parity("XOR", "even")["answer"], ["11011000", "11001111", "11010010"])
        self.assertEqual(ns.ascii_parity("XOR", "odd")["answer"], ["01011000", "01001111", "01010010"])

    def test_quiz3_ranges(self):
        self.assertEqual(ns.signed_range(64, "unsigned"), (0, 18446744073709551615))
        self.assertEqual(ns.signed_range(32, "2s"), (-2147483648, 2147483647))
        self.assertEqual(ns.signed_range(32, "unsigned"), (0, 4294967295))
        self.assertEqual(ns.signed_range(64, "2s"), (-9223372036854775808, 9223372036854775807))
        t = ns.range_text(32, True)
        self.assertIn("−2,147,483,648 to +2,147,483,647", t["text"])
        self.assertIn("−2,147,483,647", t["text"])          # lecturer's form mentioned

    def test_quiz3_minbits(self):
        self.assertEqual(ns.min_bits(4)["answer"], 2)
        self.assertEqual(ns.min_bits(12)["answer"], 4)
        self.assertEqual(ns.min_bits(10)["answer"], 4)
        self.assertEqual(ns.min_bits(26)["answer"], 5)
        self.assertEqual(ns.min_bits(8)["answer"], 3)
        self.assertEqual(ns.min_bits(9)["answer"], 4)


class TestQuiz4Addition(unittest.TestCase):
    def test_q1_plus7_plus_minus2(self):
        r = ns.add("+7", "-2", 4)
        self.assertEqual((r["sum"], r["overflow"], r["mode"]), ("0101", False, "signed"))

    def test_q2_minus5_plus_minus7(self):
        r = ns.add("(−5)", "(−7)", 4)
        self.assertEqual((r["sum"], r["overflow"], r["carry_out"]), ("0100", True, 1))

    def test_q3_10_plus_10_unsigned_overflow(self):
        r = ns.add("10", "10", 4)
        self.assertEqual((r["sum"], r["mode"], r["overflow"]), ("0100", "unsigned", True))
        self.assertTrue(r["overflow_signed"])        # also overflows when the patterns are read as signed

    def test_q4_5_plus_7_unsigned_no_overflow(self):
        r = ns.add("5", "7", 4)
        self.assertEqual((r["sum"], r["mode"], r["overflow"]), ("1100", "unsigned", False))
        self.assertTrue(r["overflow_signed"])         # documented: signed reading would overflow
        self.assertIn("signed-2's-complement reading", r["text"])

    def test_forced_signed_10_does_not_fit(self):
        with self.assertRaises(ValueError):
            ns.add("+10", "+1", 4)

    def test_bit_pattern_operands(self):
        r = ns.add("0111", "1110", 4)
        self.assertEqual(r["sum"], "0101")
        self.assertFalse(r["overflow"])


class TestCodes(unittest.TestCase):
    def test_bcd_185_and_396(self):
        self.assertEqual(ns.code_encode(185, "bcd")["answer"], "0001 1000 0101")
        self.assertEqual(ns.code_encode(396, "bcd")["answer"], "0011 1001 0110")
        self.assertEqual(ns.code_decode("000110000101", "bcd")["answer"], "185")

    def test_bcd_addition_page_20(self):
        self.assertEqual(ns.bcd_add(4, 5)["answer"], "1001")
        self.assertEqual(ns.bcd_add(4, 8)["answer"], "0001 0010")
        self.assertEqual(ns.bcd_add(8, 9)["answer"], "0001 0111")

    def test_bcd_addition_184_plus_576(self):
        r = ns.bcd_add(184, 576)
        self.assertEqual(r["answer"], "0111 0110 0000")
        self.assertEqual([c["binary"] for c in r["columns"]], ["0111", "10000", "1010"])

    def test_table_1_5_codes(self):
        self.assertEqual(ns.code_encode(395, "excess3")["answer"], "0110 1100 1000")
        # self-complementing: flipping the code of 395 gives the code of 604 (its 9's complement)
        flipped = ns.flip(ns.code_encode(395, "excess3")["bits"])
        self.assertEqual(ns.code_decode(flipped, "excess3")["answer"], "604")
        self.assertEqual(ns.code_decode("1101", "2421")["answer"], "7")
        self.assertEqual(ns.code_decode("0110", "84-2-1")["answer"], "2")
        self.assertIsNone(ns.code_decode("0101", "2421")["answer"])     # unused in Table 1.5

    def test_table_1_6_gray(self):
        table = ["0000", "0001", "0011", "0010", "0110", "0111", "0101", "0100",
                 "1100", "1101", "1111", "1110", "1010", "1011", "1001", "1000"]
        for v, g in enumerate(table):
            self.assertEqual(ns.binary_to_gray(format(v, "04b"))["answer"], g)
            self.assertEqual(ns.gray_to_binary(g)["answer"], format(v, "04b"))


class TestGenerators(unittest.TestCase):
    def test_every_kind_builds_schema(self):
        for kind in ns.GEN_KINDS:
            for seed in range(1, 8):
                q = ns.generate(kind, seed)
                self.assertEqual(q["id"], f"gen:{kind}:{seed}")
                self.assertTrue(q["parts"])
                for p in q["parts"]:
                    for key in ("id", "prompt", "answer_kind", "config", "answer"):
                        self.assertIn(key, p)
                self.assertEqual(ns.generate(kind, seed), q)       # deterministic
                self.assertIn(q["prompt"].splitlines()[0], ns.solve(q["id"]))


if __name__ == "__main__":
    unittest.main()
