# 01 - Number systems, base conversion, complements (Mano 1.1-1.5, Quiz 1)

> **Priority: high, and it feeds everything else.** Quiz 1 was pure number systems: the 1's and the 2's complement of
> `00110011`, the value of 2⁹, reading `1101` (signed-1's-complement) and `1010` (signed-2's-complement) as signed
> decimals, and, for extra credit, counting 0-15 in 4-bit binary. About 80% of the final comes from the quizzes, and
> every later quiz still needs this: the Quiz 2 register, the Quiz 3 ASCII codes (decimal → 7-bit binary by division),
> and the Quiz 4 2's-complement sums. Signed numbers get their own file (`02-signed-arithmetic.md`). This file covers
> place values, conversion between bases, octal/hex, and the 1's/2's (and 9's/10's) complements.

**Learning goals.** After this file you can:
1. Convert any binary/octal/hex number to decimal with place values (integer and fraction parts).
2. Convert decimal to binary with the **division method** (integers) and the **multiplication method** (fractions), and to octal/hex.
3. Convert binary ↔ octal ↔ hex by grouping 3 or 4 bits.
4. Form the 1's and 2's complement of an n-bit pattern (and the 9's/10's complement of a decimal number), and
   subtract unsigned numbers with complements (Mano Examples 1.5-1.8).
5. Count 0-15 in 4-bit binary without thinking.

**Conventions (textbook + this lecturer):**

| Item | Rule |
|---|---|
| Base subscript | `(1011)₂ = (11)₁₀`. The lecturer always writes the base on both sides (lectures 1-3 p.2-4). |
| Place values | Write the bits over blanks labelled 2⁷ … 2⁰ and the decimal weights 128 64 32 16 8 4 2 1 under them, then **add the place values where there is a 1** (lectures 1-3 p.3-4; 9/15-17 notes p.2, p.10). |
| Division method | One line per step: `42/2 = 21  R 0`. **The first remainder is the LSB** (2⁰). **Stop when the whole-number part is 0.** Read the remainders **bottom-up** (lectures 1-3 p.8-9; Mano Example 1.1). |
| Bit width | Pad with **0's in front** to the register width (8 bits for a register, 7 bits for ASCII). Padding wrong = wrong answer (see traps). |
| 1's complement | "To get 1's comp you only need to flip the bits" (lectures 1-3 p.11). Mano: (2ⁿ − 1) − N. |
| 2's complement | "2's complement = 1's complement + 1" (lectures 1-3 p.10). Mano: 2ⁿ − N (and 0 for N = 0). |
| MSB / LSB | MSB = leftmost bit (biggest weight), LSB = rightmost (2⁰). |

---

## 1. Place values: any base → decimal (Mano 1.2, p.3-5)

### 1.1 Worked example first (lectures 1-3 p.2-4)

`(1011)₂`: write each bit over its place value and add the place values that hold a 1.

```figure
{"kind":"register","registers":[{"label":"(1011)₂","bits":"1011"}],"show_index":true,"caption":"bit 3 = 2³ = 8, bit 2 = 2² = 4, bit 1 = 2¹ = 2, bit 0 = 2⁰ = 1: 8 + 2 + 1 = 11"}
```

| bit | 1 | 0 | 1 | 1 |
|---|---|---|---|---|
| place | 2³ | 2² | 2¹ | 2⁰ |
| weight | 8 | 4 | 2 | 1 |

(1011)₂ = 8 + 2 + 1 = **(11)₁₀**. The lecturer's other examples: `01111 → 15`, `10001 → 17`, `10101 → 21`,
`(1111)₂ = 15` "but (1111)₁₀ is one thousand one hundred and eleven: the same string of digits can have different
numerical values depending on which base is being used."

### 1.2 The rule (Mano p.4)

A number with integer digits a₄a₃a₂a₁a₀ and fraction digits a₋₁a₋₂… in base r is

  a₄·r⁴ + a₃·r³ + a₂·r² + a₁·r¹ + a₀·r⁰ + a₋₁·r⁻¹ + a₋₂·r⁻² + …

The digits run from 0 to r − 1 (base 2: 0, 1; base 8: 0-7; base 16: 0-9, A=10, B=11, C=12, D=13, E=14, F=15).

Worked examples (all verified with Python):

| number | expansion | decimal |
|---|---|---|
| (11010.11)₂ (Mano p.4) | 16 + 8 + 2 + 0.5 + 0.25 | **26.75** |
| (10100001)₂ (Quiz 2 register) | 128 + 32 + 1 | **161** |
| (101101.101)₂ | 32 + 8 + 4 + 1 + 0.5 + 0.125 | **45.625** |
| (347)₈ | 3·64 + 4·8 + 7 | **231** |
| (2C6)₁₆ | 2·256 + 12·16 + 6 | **710** |
| (B3)₁₆ | 11·16 + 3 | **179** |

### 1.3 Powers of two (Mano Table 1.1; Quiz 1 Q3 "What is 2⁹?")

The lecturer: "Quiz 1: powers of 2 up to 2¹⁰" (lectures 1-3 p.7, next to Mano Table 1.1). Build them by doubling: 2⁵ + 2⁵ = 2⁶ (32 + 32 = 64), 2⁶ + 2⁶ = 2⁷.

| n | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2ⁿ | 1 | 2 | 4 | 8 | 16 | 32 | 64 | 128 | 256 | **512** | 1024 (1K) | 2048 | 4096 (4K) | 65,536 |

2¹⁰ = K (kilo), 2²⁰ = M (mega), 2³⁰ = G (giga) (Mano p.5).

**Quiz 1 Q3:** 2⁹ = **512**. Variant: 2¹² = **4096**.

### Check yourself
1. (110110)₂ = ? 2. (7F)₁₆ = ? 3. What is 2¹¹?

<details><summary>Answer</summary>

1. 32 + 16 + 4 + 2 = **54**. 2. 7·16 + 15 = **127**. 3. **2048**.
</details>

---

## 2. Decimal → binary (Mano 1.3, Examples 1.1-1.4)

### 2.1 Worked example first: the division method (lectures 1-3 p.8-9, "Section 1.3 ex 1.1")

Convert (42)₁₀ to binary. Divide by 2, write the remainder, keep dividing the quotient, **stop when the whole-number
part is 0**. The **first remainder is the LSB**.

| step | quotient | remainder | place |
|---|---|---|---|
| 42 / 2 | 21 | 0 | 2⁰ (LSB) |
| 21 / 2 | 10 | 1 | 2¹ |
| 10 / 2 | 5 | 0 | 2² |
| 5 / 2 | 2 | 1 | 2³ |
| 2 / 2 | 1 | 0 | 2⁴ |
| 1 / 2 | **0** ← stop | 1 | 2⁵ (MSB) |

Read the remainders **from the bottom up**: (42)₁₀ = **(101010)₂**. Check: 32 + 8 + 2 = 42.

The lecture's second example: 31 → remainders 1,1,1,1,1 → **(11111)₂**. Mano Example 1.1: 41 → **(101001)₂**.

**Variant (lecture 9/15-17, Quiz 2 "question type 2"):** (200)₁₀:
200/2 = 100 R0, 100/2 = 50 R0, 50/2 = 25 R0, 25/2 = 12 R1, 12/2 = 6 R0, 6/2 = 3 R0, 3/2 = 1 R1, 1/2 = 0 R1
→ bottom-up **11001000** (128 + 64 + 8 = 200). It already has 8 bits, so it fills an 8-bit register exactly.

**Shortcut the lecturer also allows ("mathematical reasoning"):** subtract the biggest power of 2 that fits.
68 = 64 + 4 = 2⁶ + 2² = (1000100)₂ (her note writes 2⁴ for the 4, a slip); pad to 8 bits → `01000100` (9/15-17 notes p.15).

### 2.2 Fractions: multiply by 2 and collect the integer parts (Mano Example 1.3)

(0.6875)₁₀: 0.6875·2 = **1**.375 · 0.375·2 = **0**.75 · 0.75·2 = **1**.5 · 0.5·2 = **1**.0 → stop (fraction 0).
Read **top-down**: (0.6875)₁₀ = **(0.1011)₂**. Together with Example 1.1: (41.6875)₁₀ = (101001.1011)₂.

Variant: (156.25)₁₀ → 156 = **10011100** (division), 0.25 → 0.5 → **0**, 1.0 → **1** → **(10011100.01)₂**.
(0.1)₁₀ never terminates: 0.0001100110011… (stop at the precision the question asks for).

### 2.3 Other bases: divide by r (Mano Example 1.2)

(153)₁₀ to octal: 153/8 = 19 R1, 19/8 = 2 R3, 2/8 = 0 R2 → **(231)₈**.
(214)₁₀ to hex: 214/16 = 13 R6, 13/16 = 0 R13 = D → **(D6)₁₆**.

### Check yourself
1. (37)₁₀ → binary. 2. (99)₁₀ → binary, 8-bit register. 3. (0.375)₁₀ → binary.

<details><summary>Answer</summary>

1. 37/2=18 R1, 18/2=9 R0, 9/2=4 R1, 4/2=2 R0, 2/2=1 R0, 1/2=0 R1 → **100101**.
2. 99 = 1100011 → padded **01100011**. 3. 0.75 → 0, 1.5 → 1, 1.0 → 1 → **0.011**.
</details>

---

## 3. Octal and hexadecimal (Mano 1.4, Table 1.2)

Because 2³ = 8 and 2⁴ = 16, **one octal digit = 3 bits** and **one hex digit = 4 bits**. Group **from the binary
point outward** (to the left for the integer, to the right for the fraction), padding the end groups with 0's.

Mano p.8-9: (10 110 001 101 011 . 111 100 000 110)₂ = **(26153.7406)₈**; (10 1100 0110 1011 . 1111 0010)₂ = **(2C6B.F2)₁₆**.
Backwards: (673.124)₈ = 110 111 011 . 001 010 100; (306.D)₁₆ = 0011 0000 0110 . 1101.

Worked example: (11010110)₂ → hex: 1101 | 0110 = **D6**; → octal: 11 | 010 | 110 = **326**; decimal 214.

```figure
{"kind":"table","header":["Decimal","Binary","Octal","Hex"],"rows":[["0","0000","00","0"],["1","0001","01","1"],["2","0010","02","2"],["3","0011","03","3"],["4","0100","04","4"],["5","0101","05","5"],["6","0110","06","6"],["7","0111","07","7"],["8","1000","10","8"],["9","1001","11","9"],["10","1010","12","A"],["11","1011","13","B"],["12","1100","14","C"],["13","1101","15","D"],["14","1110","16","E"],["15","1111","17","F"]],"caption":"Mano Table 1.2. The Binary column is also the Quiz 1 extra credit: 0-15 as 4-bit unsigned numbers, in order."}
```

**Quiz 1 extra credit ("write 0 to 15 in order as unsigned 4-bit numbers"):** the Binary column above. The lecturer:
"Practice counting from 0-15 in binary!" (lectures 1-3 p.5) Pattern: the last bit alternates 0101…, the next one 0011…, then
00001111…, then 0000000011111111. Write every number with **all 4 bits** (`0001`, not `1`).

---

## 4. Complements (Mano 1.5)

### 4.1 Worked example first: Quiz 1 Q1-Q2

**Q1. One's complement of (00110011)₂:** flip every bit → **11001100**.
**Q2. Two's complement of (00110011)₂:** 1's complement + 1:

```
  11001100   (1's complement)
+        1
  --------
  11001101   (2's complement)
```

**Variant:** 01011000 → 1's **10100111** → 2's **10101000**.
Shortcut (Mano p.11): keep all the least-significant 0's **and the first 1**, flip everything to the left of it.
01011000: keep `1000`, flip `0101` → `1010` → **10101000**. Same answer.

The lecturer's practice set (lectures 1-3 p.12): `101010` → 1's `010101`, 2's `010110`; `110011` → 1's `001100`, 2's `001101`.

### 4.2 Definitions (Mano p.10-11)

- **Diminished radix complement, (r − 1)'s complement** of an n-digit N: **(rⁿ − 1) − N**. Binary: the **1's
  complement** = subtract each bit from 1 = flip the bits. Decimal: the **9's complement** = subtract each digit from 9.
  "The 9's complement of 546700 is 999999 − 546700 = 453299."
- **Radix complement, r's complement**: **rⁿ − N** for N ≠ 0, and 0 for N = 0. It equals the (r − 1)'s complement + 1.
  "The 10's complement of 2389 is 7610 + 1 = 7611." "The 2's complement of 101100 is 010011 + 1 = 010100."
- The complement of the complement gives back the original number.
- The lecturer's summary (lectures 1-3 p.10-11): "Radix complement = diminished radix complement + 1",
  "2's complement = 1's complement + 1", "To get 1's comp you only need to flip the bits: 1010 → 0101 … 0101 + 1 = 0110
  → 2's complement of 1010."

| N (8 bits) | 1's complement | 2's complement |
|---|---|---|
| 00110011 | 11001100 | 11001101 |
| 01011000 | 10100111 | 10101000 |
| 11101000 | 00010111 | 00011000 |
| 10000000 | 01111111 | **10000000** (itself!) |
| 00000000 | 11111111 | 00000000 (end carry dropped) |

### 4.3 Subtraction of unsigned numbers with complements (Mano p.12-14)

To compute **M − N** (both n digits): add M to the **r's complement of N**.
- If M ≥ N there is an **end carry**: discard it, the rest is M − N.
- If M < N there is **no end carry**: the result is the r's complement of (N − M); take its r's complement and put a
  minus sign in front.

**Mano Example 1.7** (X = 1010100, Y = 1000011):

```
(a) X − Y:   1010100            (b) Y − X:   1000011
           + 0111101 (2's of Y)            + 0101100 (2's of X)
           ---------                       ---------
            10010001                         1101111   no end carry
  discard end carry → 0010001       answer = −(2's of 1101111) = −0010001
```

**Example 1.8** (same numbers with the 1's complement): with an end carry, add it back to the sum (**end-around carry**):
1010100 + 0111100 = 1 0010000 → 0010000 + 1 = **0010001**. Without an end carry: answer = −(1's complement of the sum).

**Decimal (Examples 1.5-1.6):** 72532 − 03250 = 72532 + 96750 = 1 69282 → **69282**; 03250 − 72532 = 03250 + 27468 = 30718,
no end carry → −(10's complement of 30718) = **−69282**. Pad the shorter number with leading 0's first.

### Check yourself
1. 1's and 2's complement of `11101000`? 2. 10's complement of 012398? 3. Use 2's complement to compute 1101 − 0110 (unsigned).

<details><summary>Answer</summary>

1. 1's `00010111`, 2's `00011000`.
2. 987602 (Mano p.11: subtract 8 from 10, the other digits from 9).
3. 1101 + 1010 = 1 0111 → discard the end carry → **0111** (13 − 6 = 7).
</details>

---

## 5. Quiz 1 Q4-Q5: a 4-bit signed pattern as a signed decimal (preview of file 02)

Both questions say "write it as a **signed-magnitude decimal number**". The lecturer means: give the value in base 10
**with its sign** (e.g. **−2**), not a bit pattern (lectures 1-3 p.15-16).

**Q4: `1101` is a signed-1's-complement number.** MSB = 1, so it is negative. Take the 1's complement (flip) to get
the magnitude: 1101 → 0010 = 2. Answer: **−2**.

**Q5: `1010` is a signed-2's-complement number.** MSB = 1 → negative. 2's complement: 1010 → 0101 + 1 = 0110 = 6.
Answer: **−6**.

**Variants (verified):**

| pattern | as signed-1's-complement | as signed-2's-complement | as signed-magnitude |
|---|---|---|---|
| 1101 | −2 | −3 | −5 |
| 1010 | −5 | −6 | −2 |
| 1001 | −6 | −7 | −1 |
| 1111 | −0 (= 0) | −1 | −7 |
| 1000 | −7 | **−8** | −0 (= 0) |
| 0110 | +6 | +6 | +6 |

The lecturer's set from lecture (lectures 1-3 p.16): `1111 → 0000 + 1 = 0001 → −1`, `1101 → 0010 + 1 = 0011 → −3`,
`0011 → +3`, `0111 → +7`, `1001 → 0110 + 1 = 0111 → −7` (all signed-2's-complement).

---

## 6. Exam traps

1. **Reading the remainders top-down.** The first remainder is the **LSB**; read bottom-up. 42 is 101010, not 010101.
2. **Stopping too early.** Keep dividing until the quotient is 0; the last division `1/2 = 0 R 1` gives the MSB.
3. **Dropping bits when padding.** 62 = 111110 (six bits) → 8 bits is **00111110** (two 0's in front). A real slip on
   Quiz 2: 111110 became 00011110 (= 30) and the whole answer was wrong. Count the bits after padding: there must be 8.
4. **Fraction digits are read top-down** (the opposite of the integer part).
5. **2's complement ≠ 1's complement.** Always add the 1 (or use the "keep up to the first 1" shortcut). The 2's
   complement of 10000000 is 10000000; of 00000000 is 00000000.
6. **Hex digits above 9 are letters** (A=10 … F=15). 1101 is D, not 13.
7. **Group bits from the binary point outward** when converting to octal/hex, not from the left end.
8. **"Signed-magnitude decimal number" asks for a decimal value with a sign** (−6), not for bits.
9. Writing the 0-15 list: **4 bits each, in increasing order**.

## 7. What the exam asks (quick reference)

| Likely question | Section | Full answer contains |
|---|---|---|
| 1's / 2's complement of an 8-bit pattern | 4.1 | the flipped pattern; flipped + 1 (all 8 bits) |
| 2ⁿ for n ≤ 12 | 1.3 | the number |
| convert decimal → binary (register) | 2.1 | division table, bottom-up result, padded to the width |
| binary/hex/octal → decimal | 1.2, 3 | place values added |
| n-bit signed pattern → decimal | 5 (and file 02) | sign from the MSB, complement for the magnitude, answer with sign |
| count 0-15 | 3 | 16 lines of 4 bits |
| subtract unsigned with complements | 4.3 | add the r's complement, end carry rule |
