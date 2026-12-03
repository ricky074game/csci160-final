# 03 - Binary codes: BCD, excess-3, Gray, ASCII, parity, registers (Mano 1.7-1.8, Quizzes 2 and 3)

> **Priority: high (weight 12).** Two quizzes live here:
> - **Quiz 2** Q1: the 8-bit register read as **two BCD digits** (10100001 → INVALID).
> - **Quiz 3** Q1-Q2: a 4-letter string (BITS / BYTE) in **8-bit ASCII with the parity bit as the MSB**, even and odd
>   parity; Q5: the **minimum number of bits** for a code of N items (4 seasons, 12 months).
>
> Old finals add **excess-3** (what decimal number does 01000101 represent in excess-3?) and code converters
> (BCD ↔ excess-3, file 08). This topic went well on the quizzes (BYTE parity and ⌈log₂ 12⌉ = 4 were right);
> keep it fast and accurate.

**Learning goals.**
1. Read/write decimal numbers in BCD; spot the six invalid codes 1010-1111; add BCD digits (+6 correction).
2. Read/write excess-3, and know 2421 / 8,4,−2,−1 / Gray code exist and what they are for.
3. Turn letters into 7-bit ASCII (decimal → binary, pad to 7 bits) and add an even or odd parity bit **as the MSB**.
4. Compute the minimum number of bits ⌈log₂ N⌉ for a code of N items.
5. Interpret one register's bits in different codes (Mano 1.8).

**Conventions (textbook + this lecturer):**

| Item | Rule |
|---|---|
| BCD | "Read the bits 4 at a time. The 4-bit chunks should equal a single decimal digit when read as an unsigned binary number." If a chunk is one of the **unused bit combos 1010 1011 1100 1101 1110 1111**, "you write **INVALID**" (9/15-17 notes p.9). |
| ASCII | 7 bits, b7 … b1, b7 the MSB (Mano p.24). The quiz gives the decimal codes (B=66 …). "Use the division method to convert the values. If your result has fewer than 7 bits, add zeros to the front so there are 7 bits in total" (quiz-3 notes p.4). |
| Parity bit | An extra bit "to make the total number of 1's either even or odd" (Mano p.26). On the quiz it is the **MSB (leftmost bit)** of the 8-bit code. Even parity → total number of 1's (all 8 bits) is even. |
| Minimum bits | ⌈log₂ N⌉ (quiz-3 notes p.1: "TLDR ⌈log₂(N)⌉"). |

---

## 1. BCD, binary-coded decimal (Mano 1.7, Table 1.4)

### 1.1 Worked example first: the register as two BCD digits

| register | split | digits | answer |
|---|---|---|---|
| `10010000` (lecture) | 1001 \| 0000 | 9, 0 | **90** |
| `01110011` (lecture) | 0111 \| 0011 | 7, 3 | **73** |
| `00101000` (lecture) | 0010 \| 1000 | 2, 8 | **28** |
| `01000101` (lecture, Fall 2025 final) | 0100 \| 0101 | 4, 5 | **45** |
| `10000111` (old final) | 1000 \| 0111 | 8, 7 | **87** |
| `10100001` (**Quiz 2 v1**) | **1010** \| 0001 | 1010 is unused | **INVALID** |
| `11000011` (**Quiz 2 v2**) | **1100** \| 0011 | 1100 is unused | **INVALID** |
| `10011010` (lecture) | 1001 \| **1010** | | **INVALID** |
| `11110100` (lecture) | **1111** \| 0100 | | **INVALID** |

The lecturer's examples (9/15-17 notes p.9): 40 = 0100 0000, 66 = 0110 0110, 14 = 0001 0100, 90 = 1001 0000;
1111 0011 invalid, 1001 1110 invalid. Writing a number into a BCD register is the reverse: (79)₁₀ = **0111 1001**.

### 1.2 Mano's definitions (p.19-20)

- "A binary code that distinguishes among 10 elements must contain at least four bits, but 6 out of the 16 possible
  combinations remain unassigned." The straight binary assignment of Table 1.4 is **BCD**.
- "A number with k decimal digits will require 4k bits in BCD." 396 = 0011 1001 0110.
- "The binary combinations **1010 through 1111 are not used and have no meaning in BCD**."
- (185)₁₀ = (0001 1000 0101)_BCD = (10111001)₂: BCD needs more bits than binary. "BCD numbers are decimal numbers and
  not binary numbers, although they use bits in their representation." Decimal 10 in BCD is 0001 0000 (8 bits),
  but in binary 1010.

```figure
{"kind":"table","header":["Decimal","BCD (8421)","2421","Excess-3","8,4,−2,−1","Gray (Table 1.6)"],"rows":[["0","0000","0000","0011","0000","0000"],["1","0001","0001","0100","0111","0001"],["2","0010","0010","0101","0110","0011"],["3","0011","0011","0110","0101","0010"],["4","0100","0100","0111","0100","0110"],["5","0101","1011","1000","1011","0111"],["6","0110","1100","1001","1010","0101"],["7","0111","1101","1010","1001","0100"],["8","1000","1110","1011","1000","1100"],["9","1001","1111","1100","1111","1101"]],"caption":"Mano Table 1.5 (four decimal codes) with the first ten Gray codes of Table 1.6. BCD unused: 1010-1111. Excess-3 unused: 0000, 0001, 0010, 1101, 1110, 1111."}
```

### 1.3 BCD addition (Mano p.20-21)

Add the two BCD digits as binary. If the binary sum is **≥ 1010** (or there is a carry out), **add 0110** to get the
correct digit and a decimal carry.

```
   4  0100        4  0100          8   1000
 + 5 +0101      + 8 +1000        + 9  +1001
   9  1001       12  1100         17 1 0001
                    +0110             +0110
                   1 0010  (=12)      1 0111  (=17)
```

Multi-digit (p.21): 184 + 576: 0100+0110 = 1010 → +0110 → 0000 carry 1; 1000+0111+1 = 1 0000 → +0110 → 0110 carry 1;
0001+0101+1 = 0111 → **0111 0110 0000 = 760**.

---

## 2. Other decimal codes (Mano p.22-23)

- **Weighted codes** (BCD = 8421, 2421): the digit is the sum of the weights of the 1 bits. 2421 code 1101 =
  2 + 4 + 1 = 7. Decimal 4 in 2421 can be 0100 or 1010.
- **Excess-3**: "an unweighted code in which each coded combination is obtained from the corresponding binary value
  **plus 3**." It is **self-complementing** (the 9's complement = flip all the bits): 395 = 0110 1100 1000 in excess-3,
  and its 9's complement 604 = 1001 0011 0111.
- **8, 4, −2, −1**: negative weights: 0110 = 4 − 2 = 2.

### 2.1 Worked example first: old final, "8-bit register 01000101, what decimal number in excess-3?"

Split into digits and **subtract 3 from each**: 0100 = 4 → 4 − 3 = **1**; 0101 = 5 → 5 − 3 = **2**. Answer **12**.
(In BCD the same register is 45.)

Variant: `10000111` → 1000 = 8 → 5; 0111 = 7 → 4 → **54** (BCD 87). `11000011` → 1100 = 12 → 9; 0011 = 3 → 0 → **90**.
`10100001` → 0001 = 1 < 3 → **INVALID** in excess-3 (0000, 0001, 0010 are not used).

Writing excess-3: digit + 3 in 4 bits. 59 → 5+3 = 1000, 9+3 = 1100 → **1000 1100**.

---

## 3. Gray code (Mano p.23-24, Table 1.6)

"Only one bit in the code group changes in going from one number to the next." 7 → 8 is 0100 → 1100 (one bit) instead
of 0111 → 1000 (four bits); a slow bit can make binary momentarily read 1001. Used for shaft encoders / analog data.

| decimal | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gray | 0000 | 0001 | 0011 | 0010 | 0110 | 0111 | 0101 | 0100 | 1100 | 1101 | 1111 | 1110 | 1010 | 1011 | 1001 | 1000 |

Shortcut (not in Mano's text, checks out on the table): Gray bit i = binary bit i ⊕ binary bit i+1 (the MSB stays).
1011 (11) → 1, 1⊕0=1, 0⊕1=1, 1⊕1=0 → **1110**. The 2-bit Gray order **00 01 11 10** is exactly the K-map axis order (file 06).

---

## 4. ASCII and parity (Mano p.24-27; Quiz 3 Q1-Q2)

### 4.1 Worked example first: Quiz 3 version 1, the string **BITS**, B=66, I=73, T=84, S=83

**Step 1: decimal → 7-bit binary (division method, pad to 7 bits).**

| letter | division (remainders, LSB first) | 7-bit code | number of 1's |
|---|---|---|---|
| B = 66 | 66→33 R0, 16 R1, 8 R0, 4 R0, 2 R0, 1 R0, 0 R1 | 1000010 | 2 (even) |
| I = 73 | 73→36 R1, 18 R0, 9 R0, 4 R1, 2 R0, 1 R0, 0 R1 | 1001001 | 3 (odd) |
| T = 84 | 84→42 R0, 21 R0, 10 R1, 5 R0, 2 R1, 1 R0, 0 R1 | 1010100 | 3 (odd) |
| S = 83 | 83→41 R1, 20 R1, 10 R0, 5 R0, 2 R1, 1 R0, 0 R1 | 1010011 | 4 (even) |

**Step 2: the parity bit goes in front (MSB).**
- **Even parity**: the 8-bit code must have an even number of 1's. 7-bit count even → parity bit **0**; odd → **1**.
- **Odd parity**: the 8-bit code must have an odd number of 1's. Count even → **1**; odd → **0**.
- Odd-parity code = even-parity code with the MSB flipped.

```figure
{"kind":"register","registers":[{"label":"B even","bits":"01000010"},{"label":"I even","bits":"11001001"},{"label":"T even","bits":"11010100"},{"label":"S even","bits":"01010011"},{"label":"B odd","bits":"11000010"},{"label":"I odd","bits":"01001001"},{"label":"T odd","bits":"01010100"},{"label":"S odd","bits":"11010011"}],"show_index":true,"caption":"Quiz 3 (BITS): bit 7 (leftmost box) is the parity bit, bits 6-0 are the ASCII code"}
```

| | B | I | T | S |
|---|---|---|---|---|
| **even** | `01000010` | `11001001` | `11010100` | `01010011` |
| **odd** | `11000010` | `01001001` | `01010100` | `11010011` |

### 4.2 Variant: Quiz 3 version 2, **BYTE** (B=66, Y=89, T=84, E=69)

Y = 89 = 1011001 (four 1's), E = 69 = 1000101 (three 1's).

| | B | Y | T | E |
|---|---|---|---|---|
| **even** | `01000010` | `01011001` | `11010100` | `11000101` |
| **odd** | `11000010` | `11011001` | `01010100` | `01000101` |

### 4.3 The lecturer's example and more variants

Lecture (quiz-3 notes p.4): **XOR**, X=88=1011000 (3 ones), O=79=1001111 (5), R=82=1010010 (3). All odd, so
even parity puts a 1 in front: `11011000 11001111 11010010`; odd parity puts a 0: `01011000 01001111 01010010`.
Mano p.26: A = 1000001 → even `01000001`, odd `11000001`; T = 1010100 → even `11010100`, odd `01010100`.

More drills (verified): **GATE** (G=71=1000111, A=65, T=84, E=69): even `01000111 01000001 11010100 11000101`,
odd `11000111 11000001 01010100 01000101`. **CODE** (C=67=1000011, O=79, D=68=1000100, E=69): even
`11000011 11001111 01000100 11000101`, odd `01000011 01001111 11000100 01000101`.

### 4.4 ASCII facts (Mano Table 1.7)

7 bits, 128 characters: 94 printable (26 uppercase, 26 lowercase, 10 numerals, 32 special) + 34 control characters
(NUL, BS, CR, LF, ESC, DEL …). "ASCII is a seven-bit code, but most computers manipulate an eight-bit quantity as a single
unit called a byte"; the extra bit can be a parity bit. Patterns: uppercase = 100xxxx (65-90), lowercase = 110xxxx
(97-122; lowercase = uppercase + 32), digits = 011xxxx (48-57: digit d is 48 + d).

| char | dec | hex | 7-bit | char | dec | hex | 7-bit |
|---|---|---|---|---|---|---|---|
| A | 65 | 41 | 1000001 | a | 97 | 61 | 1100001 |
| B | 66 | 42 | 1000010 | b | 98 | 62 | 1100010 |
| C | 67 | 43 | 1000011 | c | 99 | 63 | 1100011 |
| D | 68 | 44 | 1000100 | d | 100 | 64 | 1100100 |
| E | 69 | 45 | 1000101 | e | 101 | 65 | 1100101 |
| F | 70 | 46 | 1000110 | f | 102 | 66 | 1100110 |
| G | 71 | 47 | 1000111 | g | 103 | 67 | 1100111 |
| H | 72 | 48 | 1001000 | h | 104 | 68 | 1101000 |
| I | 73 | 49 | 1001001 | i | 105 | 69 | 1101001 |
| J | 74 | 4A | 1001010 | j | 106 | 6A | 1101010 |
| K | 75 | 4B | 1001011 | k | 107 | 6B | 1101011 |
| L | 76 | 4C | 1001100 | l | 108 | 6C | 1101100 |
| M | 77 | 4D | 1001101 | m | 109 | 6D | 1101101 |
| N | 78 | 4E | 1001110 | n | 110 | 6E | 1101110 |
| O | 79 | 4F | 1001111 | o | 111 | 6F | 1101111 |
| P | 80 | 50 | 1010000 | p | 112 | 70 | 1110000 |
| Q | 81 | 51 | 1010001 | q | 113 | 71 | 1110001 |
| R | 82 | 52 | 1010010 | r | 114 | 72 | 1110010 |
| S | 83 | 53 | 1010011 | s | 115 | 73 | 1110011 |
| T | 84 | 54 | 1010100 | t | 116 | 74 | 1110100 |
| U | 85 | 55 | 1010101 | u | 117 | 75 | 1110101 |
| V | 86 | 56 | 1010110 | v | 118 | 76 | 1110110 |
| W | 87 | 57 | 1010111 | w | 119 | 77 | 1110111 |
| X | 88 | 58 | 1011000 | x | 120 | 78 | 1111000 |
| Y | 89 | 59 | 1011001 | y | 121 | 79 | 1111001 |
| Z | 90 | 5A | 1011010 | z | 122 | 7A | 1111010 |

Digits: 0 = 48 = 30₁₆ = 0110000 … 9 = 57 = 39₁₆ = 0111001. Space = 32 = 0100000.

**Parity and error detection (Mano p.26-27):** the receiver counts the 1's; a wrong parity means an error (it detects
one, or any odd number of, flipped bits). The receiver answers NAK (even parity: 10010101) or ACK (00000110).

---

## 5. Minimum number of bits (Mano p.18; Quiz 3 Q5)

Mano: "An n-bit binary code is a group of n bits that assumes up to 2ⁿ distinct combinations." "A set of four elements
can be coded with two bits … A set of eight elements requires a three-bit code and a set of 16 elements requires a
four-bit code." Lecturer: "With m bits we get 2ᵐ distinct bit combinations … we use log₂(N). In the case that N is
not a power of 2, we'll want to get the ceiling of the result (round up to the next integer)." So **bits = ⌈log₂ N⌉**:
the smallest m with 2ᵐ ≥ N.

| set | N | answer | why |
|---|---|---|---|
| **four seasons** (Quiz 3 v1) | 4 | **2** | 2² = 4 |
| **twelve months** (Quiz 3 v2) | 12 | **4** | 2³ = 8 < 12 ≤ 16 = 2⁴ |
| decimal digits | 10 | 4 | 8 < 10 ≤ 16 (that is why BCD has 6 unused codes) |
| days of the week | 7 | 3 | 7 ≤ 8 |
| letters of the alphabet (old final: "how many flip-flops?") | 26 | **5** | 16 < 26 ≤ 32 |
| playing cards | 52 | 6 | 32 < 52 ≤ 64 |
| 64 items / 65 items | 64 / 65 | 6 / 7 | exactly 2⁶ fits in 6; one more needs 7 |

---

## 6. Registers: same bits, different meanings (Mano 1.8, p.27)

A **binary cell** stores one bit; a **register** is a group of n cells, so it has 2ⁿ possible states. "The content of
a register is a function of the interpretation given to the information stored in it." Mano's 16-bit example
`1100001111001001`:
- as a binary integer: **50,121**;
- as two 8-bit ASCII characters with even parity in the leftmost bit: **C** (11000011) and **I** (11001001);
- as four excess-3 digits (1100 0011 1100 1001): **9096**;
- in BCD: **meaningless** (1100 is not a BCD digit).

That is exactly the shape of the Quiz 2 question (file 02).

### Check yourself
1. What is `0101 1001` in BCD? In excess-3? 2. Write "HI" in 8-bit ASCII, odd parity in the MSB (H = 72, I = 73).
3. Minimum bits to code 100 student IDs? 4. Is `0011 1101` valid BCD? 5. BCD addition 7 + 6?

<details><summary>Answer</summary>

1. BCD 59; excess-3 0101 = 5 → 2, 1001 = 9 → 6 → **26**.
2. H = 1001000 (two 1's) → odd parity bit 1 → **11001000**; I = 1001001 (three 1's) → **01001001**.
3. 2⁶ = 64 < 100 ≤ 128 → **7**.
4. No: 1101 is unused → **INVALID**.
5. 0111 + 0110 = 1101 (≥ 1010) → + 0110 = 1 0011 → carry 1, digit 3 → **0001 0011 = 13**.
</details>

---

## 7. Exam traps

1. **Parity bit position.** On the quiz it is the **MSB (leftmost)**. Do not append it at the right end.
2. **Count the 1's of the 7-bit code, then decide.** Even parity: the final 8 bits have an even count. B (two 1's) gets 0
   for even parity, not 1.
3. **7 bits before the parity bit.** If the division gives 6 bits (e.g. 32 = 100000), pad: 0100000.
4. **BCD invalid digits 1010-1111.** Check *each* nibble; one bad nibble makes the answer INVALID. Do not convert
   the whole byte to a number (that is the "unsigned" part of the question).
5. **Excess-3 subtracts 3 per digit**, not from the whole number; 0000-0010 and 1101-1111 are invalid in excess-3.
6. **⌈log₂ N⌉ rounds up.** 12 months is 4 bits, not 3 (3 bits only give 8 combinations).
7. **BCD ≠ binary.** 12 in BCD is 0001 0010, in binary 1100.
8. **Gray code order is 00 01 11 10**, not 00 01 10 11.

## 8. What the exam asks (quick reference)

| Likely question | Section | Full answer |
|---|---|---|
| register as two BCD digits | 1.1 | two digits, or INVALID if a nibble ≥ 1010 |
| register in excess-3 (old final) | 2.1 | each nibble − 3 |
| string in 8-bit ASCII, parity in the MSB, even / odd | 4 | 4 boxes × 8 bits for each parity |
| minimum bits for N items | 5 | ⌈log₂ N⌉ with the powers of 2 that bracket N |
| BCD addition / code converter | 1.3, file 08 | +0110 rule / truth table + K-maps |
