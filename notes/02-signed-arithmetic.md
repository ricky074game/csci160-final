# 02 - Signed numbers, 2's-complement arithmetic, overflow, register ranges (Mano 1.6, 4.5; Quizzes 1, 2, 3, 4)

> **Priority: very high (weight 16, the biggest quiz topic).** It appears on four quizzes:
> - **Quiz 1** Q4-Q5: a 4-bit pattern as signed-1's / signed-2's → signed decimal.
> - **Quiz 2**: one 8-bit register (`10100001` / `11000011`) read as BCD, unsigned, signed-2's-complement and
>   signed-magnitude; then **fill an 8-bit register with −(62)₁₀ (or −58) in 2's complement**.
> - **Quiz 3** Q3-Q4: the range of an unsigned 64-/32-bit register and of a signed 32-/64-bit register.
> - **Quiz 4** Q1-Q4: four 4-bit additions, each with "Overflow? Yes/No".
>
> Old finals repeat the register question with signed-1's-complement added (01000101, 10000111).
> **Known weak spot:** *encoding* a negative number. On Quiz 4, −5 was written 1101 and −7 1111 (those are
> signed-magnitude, not 2's complement), and on Quiz 2, 62 was padded wrong (00011110). Decoding patterns is solid.
> Section 3 has extra drills for encoding.

**Learning goals.**
1. Read any n-bit pattern as unsigned, signed-magnitude, signed-1's-complement and signed-2's-complement.
2. Encode a negative decimal into an n-bit register in each of the three signed representations.
3. State the ranges of n-bit unsigned and signed registers (and the lecturer's accepted form).
4. Add (and subtract) n-bit signed-2's-complement numbers, discard the end carry, and decide overflow both ways:
   carry into vs out of the sign bit, and "same-sign operands, different-sign result".
5. Tell **signed overflow** from an **unsigned carry out** and know which one the question wants.

**Conventions (textbook + this lecturer):**

| Item | Rule |
|---|---|
| Names | Mano 1.6: **signed-magnitude**, **signed-1's-complement**, **signed-2's-complement**. Write the representation's name when you answer. |
| Sign bit | The **MSB is always the sign bit** in all three signed representations: 0 = +, 1 = −. The lecturer labels the MSB box "+/−" and the other boxes 2⁶ … 2⁰ (9/15-17 notes p.3, p.11-12). |
| Answers | "**Write your answer in base 10. Include sign where applicable**": +115, −12, −116 (9/15-17 notes p.2, p.8). |
| Positive numbers | Identical in all three signed representations (Mano Table 1.3). "When the sign bit is 0 … we do not need to take the complement" (9/15-17 notes p.11). |
| Negative 2's-complement value | "Take the complement of the whole register" (flip all bits, add 1), read the magnitude, put a − in front (9/15-17 notes p.5, p.11). |
| Negative signed-magnitude value | "We don't use complements … The MSB is still the sign bit … the remaining bits are used to determine the magnitude" (9/15-17 notes p.12). |
| Encoding −N | Convert N to binary, **pad to the register width with 0's**, then take the 2's complement (9/15-17 notes p.15, "2B"). |
| Ranges | Unsigned 0 to 2ⁿ − 1. Signed: the lecturer's notes write −(2ⁿ⁻¹ − 1) to +(2ⁿ⁻¹ − 1) and the quiz accepted it; Mano's **signed-2's-complement** range is **−2ⁿ⁻¹ to 2ⁿ⁻¹ − 1**. See section 4. |

---

## 1. The three signed representations (Mano 1.6, p.14-16)

**Worked example first (Mano p.15): +9 and −9 in eight bits.** +9 = `00001001` in every representation. −9 has three forms:

| representation | how −9 is formed from +9 = 00001001 | −9 |
|---|---|---|
| signed-magnitude | change only the sign bit | `10001001` |
| signed-1's-complement | complement **all** bits (sign included) | `11110110` |
| signed-2's-complement | 2's complement of +9 (sign included) | `11110111` |

Mano: "the signed-magnitude system negates a number by changing its sign; the signed-complement system negates a number
by taking its complement." All negative numbers start with 1. Signed-2's-complement has **one zero** (0000); the other
two have +0 and −0. With 4 bits: signed-magnitude and 1's complement hold −7 … +7; **2's complement holds −8 … +7**.

```figure
{"kind":"table","header":["Decimal","Signed-2's complement","Signed-1's complement","Signed magnitude"],"rows":[["+7","0111","0111","0111"],["+6","0110","0110","0110"],["+5","0101","0101","0101"],["+4","0100","0100","0100"],["+3","0011","0011","0011"],["+2","0010","0010","0010"],["+1","0001","0001","0001"],["+0","0000","0000","0000"],["−0","—","1111","1000"],["−1","1111","1110","1001"],["−2","1110","1101","1010"],["−3","1101","1100","1011"],["−4","1100","1011","1100"],["−5","1011","1010","1101"],["−6","1010","1001","1110"],["−7","1001","1000","1111"],["−8","1000","—","—"]],"caption":"Mano Table 1.3, Signed Binary Numbers (the lecturer highlighted it in lectures 1-3 p.13). Look at −5: 1011 / 1010 / 1101."}
```

The same bits mean different values: `11001` = 25 unsigned but −9 signed-magnitude (Mano p.14). "The user determines
whether the number is signed or unsigned."

---

## 2. Reading a register (Quiz 2 "question type one")

### 2.1 Worked example first: Quiz 2 version 1, register `10100001`

```figure
{"kind":"register","registers":[{"label":"register","bits":"10100001"}],"show_index":true,"caption":"Quiz 2 (version 1): the state of an 8-bit register is 10100001"}
```

1. **Two decimal digits in BCD?** Split into nibbles `1010 | 0001`. 1010 is one of the six unused BCD codes
   (1010-1111) → **INVALID**. (Full method in file 03.)
2. **Unsigned binary number?** Use all 8 bits as place values: 128 + 32 + 1 = **161**.
3. **Signed-2's-complement?** MSB = 1 → negative. Take the 2's complement of the whole register:
   `10100001` → flip `01011110` → +1 → `01011111` = 64 + 16 + 8 + 4 + 2 + 1 = 95 → **−95**.
4. **Signed-magnitude?** MSB = 1 → negative; magnitude = the other 7 bits `0100001` = 32 + 1 = 33 → **−33**.

(Bonus, old finals ask it too) **signed-1's-complement:** flip → `01011110` = 94 → **−94**.

### 2.2 Variant: Quiz 2 version 2, register `11000011`

| interpretation | work | answer |
|---|---|---|
| BCD | `1100 | 0011`: 1100 unused | **INVALID** |
| unsigned | 128 + 64 + 2 + 1 | **195** |
| signed-2's-complement | flip `00111100`, +1 = `00111101` = 61 | **−61** |
| signed-magnitude | `1000011` = 67 | **−67** |
| signed-1's-complement | flip `00111100` = 60 | **−60** |

### 2.3 The lecturer's examples (9/15-17 notes; all verified)

| register | BCD | unsigned | signed-2's | signed-magnitude | signed-1's |
|---|---|---|---|---|---|
| `01110011` | 73 | 115 | **+115** | +115 | +115 |
| `10010000` | 90 | 144 | **−112** (flip 01101111 +1 = 01110000 = 112) | −16 | −111 |
| `11110100` | INVALID (1111) | 244 | **−12** (flip 00001011 +1 = 00001100) | **−116** (64+32+16+4) | −11 |
| `00010001` | 11 | 17 | +17 | +17 | +17 |
| `10000001` | 81 | 129 | −127 | **−1** | −126 |

Old finals (Fall 2025, `01000101`; another version `10000111`):

| register | BCD | excess-3 | signed-magnitude | signed-1's | signed-2's |
|---|---|---|---|---|---|
| `01000101` | **45** | **12** (0100→1, 0101→2) | **+69** | **+69** | **+69** |
| `10000111` | **87** | **54** (1000→5, 0111→4) | **−7** | **−120** (flip 01111000) | **−121** (01111000 + 1 = 01111001) |

### 2.4 The procedure, as a checklist

1. **Unsigned**: add the place values 128 64 32 16 8 4 2 1 where there is a 1.
2. Look at the **MSB**. If it is 0, the signed value is just +(unsigned value) in all three signed representations.
3. MSB = 1:
   - **signed-magnitude**: −(value of the low 7 bits).
   - **signed-1's-complement**: flip all 8 bits, value of that, put −.
   - **signed-2's-complement**: flip all 8 bits, add 1, value of that, put −. (Shortcut: the value is
     −128 + (value of the low 7 bits). `10100001`: −128 + 33 = −95. Same answer, good for checking.)

---

## 3. Filling a register (Quiz 2 "question type two"): encoding

### 3.1 Worked example first: −(62)₁₀ in an 8-bit signed-2's-complement register (Quiz 2 v1 Q5)

1. 62 to binary (division): 62/2=31 R0, 31/2=15 R1, 15/2=7 R1, 7/2=3 R1, 3/2=1 R1, 1/2=0 R1 → `111110`.
2. **Pad to 8 bits** with 0's in front: `00111110` (+62). Count: 8 bits, value 32+16+8+4+2 = 62. ✔
3. 2's complement: flip → `11000001`, +1 → **`11000010`**.

```figure
{"kind":"register","registers":[{"label":"+62","bits":"00111110"},{"label":"−62 (2's comp)","bits":"11000010"}],"show_index":true,"caption":"Quiz 2 Q5: −(62)₁₀ in signed-2's-complement = 11000010. Check: −128 + 66 = −62."}
```

**Check by decoding back:** MSB 1, −128 + (1000010 = 66) = −62. ✔ (Always do this check: it catches padding slips.
The Quiz 2 slip `11100010` decodes to −30.)

### 3.2 Variants (verified)

| value | +N padded | flip | 2's complement (answer) | check |
|---|---|---|---|---|
| −(58)₁₀ (Quiz 2 v2) | 00111010 | 11000101 | **11000110** | −128 + 70 = −58 |
| −(68)₁₀ (lecture "2B") | 01000100 | 10111011 | **10111100** | −128 + 60 = −68 |
| −(37)₁₀ | 00100101 | 11011010 | **11011011** | −128 + 91 = −37 |
| −(100)₁₀ | 01100100 | 10011011 | **10011100** | −128 + 28 = −100 |
| −(1)₁₀ | 00000001 | 11111110 | **11111111** | −128 + 127 = −1 |
| −(128)₁₀ | (does not fit as +128) | | **10000000** | the most negative 8-bit value |

The lecture's other two "type two" questions: unsigned (200)₁₀ → **11001000**; two BCD digits (79)₁₀ → **0111 1001**.

### 3.3 Drill: the same negative number in all three representations (this is the weak spot)

| value | signed-magnitude | signed-1's-complement | signed-2's-complement |
|---|---|---|---|
| −5 (4 bits) | 1101 | 1010 | **1011** |
| −7 (4 bits) | 1111 | 1000 | **1001** |
| −2 (4 bits) | 1010 | 1101 | **1110** |
| −9 (8 bits) | 10001001 | 11110110 | **11110111** |
| −62 (8 bits) | 10111110 | 11000001 | **11000010** |

Rule of thumb: **only signed-magnitude keeps the magnitude bits visible.** In 2's complement −5 does *not* contain
`101`: it is `1011`. If your "−5" ends in `101`, you wrote signed-magnitude.

The lecturer's signed-1's-complement recipe (lectures 1-3 p.15, "write −1 to −7, all numbers 4 bits"):
(1) get the positive representation with 4 bits, (2) take its 1's complement: that is the negative number,
(3) taking the 1's complement again goes back to the positive. Example: +3 = 0011 → −3 = **1100**.

---

## 4. Register ranges (Quiz 3 Q3-Q4)

### 4.1 Worked example first (Quiz 3, both versions)

- "Range of **unsigned** values in a **64-bit** register": **0 to 2⁶⁴ − 1**.
- "Range of **signed** values in a **32-bit** register": the lecturer's notes and key: **−(2³¹ − 1) to +(2³¹ − 1)**;
  Mano's signed-2's-complement range: **−2³¹ to 2³¹ − 1**.
- Version 2: unsigned 32-bit **0 to 2³² − 1**; signed 64-bit **−(2⁶³ − 1) to +(2⁶³ − 1)** (accepted on the quiz),
  2's complement **−2⁶³ to 2⁶³ − 1**.

### 4.2 Rules and table

The lecturer (quiz-3 notes p.2): "Given an n-bit register, what range of unsigned values can be represented?
**ANS: 0 to 2ⁿ − 1**." "… what range of signed values? **ANS: −(2ⁿ⁻¹ − 1) to +(2ⁿ⁻¹ − 1)**." In the 9/15-17 notes
(p.3): "Largest signed value using 8 bits: ±(1111111)₂ = ±127 = (+/−)2⁷ − 1; largest unsigned value using 8 bits:
2⁸ − 1 = 255."

That symmetric range is exact for **signed-magnitude** and **signed-1's-complement** (they waste a pattern on −0).
**Signed-2's-complement** has one more negative number: Mano p.143, "the range of numbers that each [eight-bit]
register can accommodate is from binary +127 to binary −128."

| n | unsigned | signed-2's-complement (Mano) | signed-magnitude / 1's (= lecturer's form) |
|---|---|---|---|
| 4 | 0 to 15 | −8 to +7 | −7 to +7 |
| 8 | 0 to 255 | −128 to +127 | −127 to +127 |
| 16 | 0 to 65,535 | −32,768 to +32,767 | −32,767 to +32,767 |
| 32 | 0 to 2³² − 1 = 4,294,967,295 | −2³¹ to 2³¹ − 1 = −2,147,483,648 to 2,147,483,647 | −(2³¹ − 1) to +(2³¹ − 1) |
| 64 | 0 to 2⁶⁴ − 1 | −2⁶³ to 2⁶³ − 1 | −(2⁶³ − 1) to +(2⁶³ − 1) |

**What to write on the final:** answer in powers of 2 (that is the form the key uses). For "signed", the safest
answer names the representation: "signed-2's-complement: −2ⁿ⁻¹ to 2ⁿ⁻¹ − 1 (signed-magnitude/1's: −(2ⁿ⁻¹ − 1) to
+(2ⁿ⁻¹ − 1))". The lecturer accepted ±(2ⁿ⁻¹ − 1) on Quiz 3; Mano's 2's-complement range is the precise one.

---

## 5. Adding in signed-2's-complement and detecting overflow (Mano 1.6 p.16-18, 4.5 p.143; Quiz 4)

### 5.1 The rules (Mano)

- "The addition of two signed binary numbers with negative numbers represented in signed-2's-complement form is
  obtained from the addition of the two numbers, **including their sign bits**. A **carry out of the sign-bit position
  is discarded**." Negative results come out automatically in 2's-complement form.
- **Subtraction:** "Take the 2's complement of the subtrahend (including the sign bit) and add it to the minuend
  (including the sign bit). A carry out of the sign-bit position is discarded."
- **Overflow** (p.143): unsigned numbers → overflow = the **end carry out of the MSB**. Signed numbers → the end carry
  does **not** indicate overflow. "An overflow cannot occur after an addition if one number is positive and the other
  is negative." It can occur only if both have the **same sign**; then the result shows the **wrong sign**.
  "An overflow condition can be detected by observing the **carry into the sign bit position and the carry out of the
  sign bit position. If these two carries are not equal, an overflow has occurred**" (V = C₄ ⊕ C₃ for 4 bits, Fig 4.13).

Two equivalent signed tests; use both as a check:
1. carry into the sign bit ≠ carry out of the sign bit → overflow;
2. operands have the same sign and the result has the other sign → overflow.

### 5.2 Worked examples: Quiz 4 Q1-Q4 (4-bit registers; answers as binary; graded key)

The quiz says "For **signed** numbers, use signed-2's-complement." Q1-Q2 have explicit signs → signed. Q3-Q4 have no
signs → **unsigned** (10 does not even fit in a 4-bit signed register, whose maximum is +7). The graded answers
confirm this reading.

**Q1. (+7) + (−2)**: +7 = 0111; −2: +2 = 0010 → flip 1101 → +1 → **1110**.

```
carries   1100      (carry INTO each column; into bit 3 = 1, out of bit 3 = 1)
          0111   (+7)
        + 1110   (−2)
        ------
        1 0101   → discard the end carry → 0101 = +5
```
Answer **0101**, overflow **No** (carries into and out of the sign bit are equal; mixed signs can never overflow).

**Q2. (−5) + (−7)**: −5 = **1011**, −7 = **1001** (not 1101/1111: those are signed-magnitude).

```
carries   0110      (carry into bit 3 = 0, carry out of bit 3 = 1)
          1011   (−5)
        + 1001   (−7)
        ------
        1 0100   → 0100 = +4 (two negatives gave a positive)
```
Answer **0100**, overflow **Yes** (carry in 0 ≠ carry out 1; −12 is below −8).

**Q3. 10 + 10** (unsigned): 1010 + 1010 = **1 0100** → register keeps **0100**, overflow **Yes** (end carry; 20 > 15).

**Q4. 5 + 7** (unsigned): 0101 + 0111 = **0 1100** → **1100**, overflow **No** (no end carry; 12 ≤ 15).
(If the same bits were read as signed, 0101 + 0111 = 1100 = −4 would be a signed overflow. The quiz key graded
Q4 as unsigned: "No". If a question is ambiguous, write one line saying which reading you used.)

### 5.3 Variants (all verified)

| problem (4 bits) | operands | sum (register) | carry into / out of sign | overflow? |
|---|---|---|---|---|
| (+6) + (−3) | 0110 + 1101 | 1 0011 → **0011** (+3) | 1 / 1 | **No** |
| (−4) + (−6) | 1100 + 1010 | 1 0110 → **0110** | 0 / 1 | **Yes** (−10 < −8) |
| (+5) + (+3) | 0101 + 0011 | 0 1000 → **1000** | 1 / 0 | **Yes** (+8 > +7) |
| (−3) + (−2) | 1101 + 1110 | 1 1011 → **1011** (−5) | 1 / 1 | **No** |
| (−8) + (−1) | 1000 + 1111 | 1 0111 → **0111** | 0 / 1 | **Yes** |
| (+2) + (−5) | 0010 + 1011 | 0 1101 → **1101** (−3) | 0 / 0 | **No** |
| unsigned 9 + 8 | 1001 + 1000 | 1 0001 → **0001** | end carry 1 | **Yes** |
| unsigned 6 + 9 | 0110 + 1001 | 0 1111 → **1111** | end carry 0 | **No** |
| unsigned 11 + 6 | 1011 + 0110 | 1 0001 → **0001** | end carry 1 | **Yes** |

8-bit (Mano p.17 and p.143): +6 + 13 = 00010011 (+19); −6 + 13: 11111010 + 00001101 = 1 00000111 → +7;
+6 + (−13) = 11111001 (−7); −6 + (−13) = 11101101 (−19). **+70 + +80** = 01000110 + 01010000 = 10010110: carries
into/out of the sign bit 1/0 → **overflow** (150 > 127). **−70 + −80** = 10111010 + 10110000 = 1 01101010: carries
0/1 → **overflow**.

### 5.4 Subtraction (Mano p.17-18)

(−6) − (−13) = +7 in 8 bits: 11111010 − 11110011 → add the 2's complement of the subtrahend:
11111010 + 00001101 = 1 00000111 → discard the carry → **00000111** (+7).
4-bit: 3 − 5 = 0011 + 1011 = **1110** (−2); 6 − 2 = 0110 + 1110 = 1 0100 → **0100** (+4).

### 5.5 Sign extension (Mano p.17)

To widen a number "add another 0 to a positive number or another 1 to a negative number in the most significant
position": −3 = 1101 (4 bits) = 11111101 (8 bits). A positive number gets leading 0's.

### Check yourself
1. 8-bit register `11111111`: unsigned, signed-2's, signed-magnitude, signed-1's?
2. Fill an 8-bit signed-2's-complement register with −(75)₁₀.
3. 4-bit signed: (+4) + (+5) = ? Overflow? And (−7) + (+7)?
4. Range of a signed 16-bit register in signed-2's-complement?
5. Why can (+7) + (−8) never overflow?

<details><summary>Answer</summary>

1. 255; −1; −127; −0 (= 0).
2. 75 = 01001011 → flip 10110100 → +1 = **10110101** (check: −128 + 53 = −75).
3. 0100 + 0101 = **1001**, carries into/out of the sign 1/0 → **overflow Yes** (+9 > +7).
   1001 + 0111 = 1 0000 → **0000**, carries 1/1 → **No**.
4. **−32,768 to +32,767** (−2¹⁵ to 2¹⁵ − 1). Lecturer's form: −(2¹⁵ − 1) to +(2¹⁵ − 1).
5. Different signs: the result's magnitude is never bigger than the larger operand (Mano p.143).
</details>

---

## 6. Exam traps

1. **Encoding −N as signed-magnitude by accident.** −5 in 2's complement is 1011, not 1101. Flip **and add 1**.
2. **Padding before complementing.** Pad +N to the full width **first**, then complement. 62 → `00111110` (8 bits)
   → `11000010`. Complementing `111110` and then padding with 0's gives a positive number: wrong.
3. **Decode your encoding back** (−128 + low 7 bits) to catch slips.
4. **Overflow ≠ carry.** In signed addition the end carry is just discarded; (+7) + (−2) produces an end carry and no
   overflow. In unsigned addition the end carry *is* the overflow.
5. **Mixed signs never overflow.** Same signs + result with the other sign = overflow.
6. **Range asymmetry.** 2's complement: −2ⁿ⁻¹ … 2ⁿ⁻¹ − 1 (one more negative). −8 fits in 4 bits, +8 does not.
   The 2's complement of 1000 (4 bits) is 1000 again.
7. **Answer format.** The register questions want base-10 values with a sign (+115, −12). The Quiz 4 sums want the
   **4-bit binary** result in the box and Yes/No in the other box.
8. **Which representation?** "Signed binary number" in Mano usually means 2's complement, but the quizzes always name
   it. Read the word: magnitude vs 1's vs 2's.
9. **BCD part of the register question:** a nibble 1010-1111 → write INVALID (file 03).

## 7. What the exam asks (quick reference)

| Likely question | Section | Full answer |
|---|---|---|
| "The state of an 8-bit register is … What is its content if it represents …" | 2 | BCD (or INVALID), unsigned, signed-2's, signed-magnitude (signed-1's on old finals), base 10 with sign |
| "Fill in the register … −(62)₁₀" | 3 | division → pad → flip → +1, 8 boxes |
| "What range of unsigned/signed values … n-bit register?" | 4 | 0 to 2ⁿ − 1; −2ⁿ⁻¹ to 2ⁿ⁻¹ − 1 (2's comp) / ±(2ⁿ⁻¹ − 1) |
| "(+7) + (−2) = ? Overflow? Yes/No" (4-bit) | 5 | operands in 2's comp, carries shown, 4-bit result, Yes/No with the reason |
| adder-subtractor M/A/B values (old finals) | 5 + file 08 | sum bits, C, V = C₄ ⊕ C₃ |
