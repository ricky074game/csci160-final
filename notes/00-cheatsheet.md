# 00 - CSCI 16000 final cheat sheet (read the morning of Dec 15)

> **Final exam: Tue Dec 15 2026, 11:30 AM - 1:30 PM** (2 hours). Hunter College, Computer Architecture 1, Melissa Lynch.
> Textbook: Mano & Ciletti, *Digital Design* 5th ed., Ch 1-4 (+ a little of Ch 5).
> **About 80% of the final comes from Quizzes 1-8** (number systems, signed numbers, codes, gates/truth tables/timing,
> canonical forms, K-maps, adders); the rest is old-final stretch material (MUX, decoders, delay, adder-subtractor,
> latches/flip-flops). **Your five weak spots, worst first:** Σ/Π (section 6), timing diagrams (section 5),
> 2's-complement encoding (section 2), ascending order with 0/1 (section 5), K-map groups as one term (section 7).

## 1. Conversions and complements (notes 01)

| Task | Method |
|---|---|
| binary → decimal | add the place values with a 1: 128 64 32 16 8 4 2 1 (fractions ½ ¼ ⅛ …) |
| decimal → binary | divide by 2; **first remainder = LSB**; stop when the quotient is 0; read **bottom-up**; pad with 0's in front |
| fraction → binary | multiply by 2, take the integer parts **top-down** (0.6875 → .1011) |
| binary ↔ octal / hex | groups of 3 / 4 bits **from the binary point outward** (11010110 = D6₁₆ = 326₈ = 214) |
| 1's complement | flip every bit; (2ⁿ − 1) − N |
| 2's complement | 1's complement + 1; or keep the low 0's and the first 1, flip the rest; 2ⁿ − N |
| unsigned M − N | M + (2's comp of N): end carry → discard it, result positive; no end carry → −(2's comp of the sum) |

Powers of 2: 2⁰…2¹² = 1 2 4 8 16 32 64 128 256 **512** 1024 2048 4096; 2¹⁶ = 65,536. Quiz 1: 00110011 → 1's
**11001100**, 2's **11001101**.

## 2. Signed numbers (notes 02)

| pattern (4 bits) | unsigned | signed-magnitude | signed-1's | signed-2's |
|---|---|---|---|---|
| 0110 | 6 | +6 | +6 | +6 |
| 1101 | 13 | −5 | −2 | −3 |
| 1010 | 10 | −2 | −5 | −6 |
| 1000 | 8 | −0 | −7 | −8 |
| 1111 | 15 | −7 | −0 | −1 |

- MSB = sign. Positive numbers are the same in all three. Negative: s-m = −(low bits); 1's = −(flip all);
  **2's = −(flip all + 1)** = −2ⁿ⁻¹ + (low bits).
- **Encode −N in 2's complement: N in binary → pad to n bits → flip → +1 → check by decoding.**
  −5 = **1011** (not 1101 = s-m). −7 = **1001**. −62 = 00111110 → **11000010**. −58 → 11000110. −68 → 10111100.
- Quiz 2 register 10100001: BCD INVALID, unsigned 161, 2's −95, s-m −33 (1's −94).
  11000011: INVALID, 195, −61, −67. Answers in base 10 with the sign.

| n | unsigned | signed-2's-complement (Mano) | s-m / 1's (lecturer's ±(2ⁿ⁻¹ − 1), accepted) |
|---|---|---|---|
| 4 | 0 … 15 | −8 … +7 | −7 … +7 |
| 8 | 0 … 255 | −128 … +127 | −127 … +127 |
| 16 | 0 … 65,535 | −32,768 … +32,767 | −32,767 … +32,767 |
| 32 | 0 … 2³² − 1 = 4,294,967,295 | −2³¹ … 2³¹ − 1 = −2,147,483,648 … 2,147,483,647 | ±(2³¹ − 1) |
| 64 | 0 … 2⁶⁴ − 1 = 18,446,744,073,709,551,615 | −2⁶³ … 2⁶³ − 1 = −9,223,372,036,854,775,808 … 9,223,372,036,854,775,807 | ±(2⁶³ − 1) |

**Overflow:** signed (2's comp) → overflow iff **carry into the sign bit ≠ carry out** (V = Cₙ ⊕ Cₙ₋₁), i.e. two
same-sign operands give the other sign; mixed signs never overflow; the end carry is discarded. Unsigned → overflow
iff **end carry = 1**. Quiz 4: (+7)+(−2) = 0101 No; (−5)+(−7) = 0100 Yes; 10+10 = 0100 Yes; 5+7 = 1100 No.

## 3. Codes (notes 03)

| digit | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| BCD | 0000 | 0001 | 0010 | 0011 | 0100 | 0101 | 0110 | 0111 | 1000 | 1001 |
| excess-3 | 0011 | 0100 | 0101 | 0110 | 0111 | 1000 | 1001 | 1010 | 1011 | 1100 |

BCD: 1010-1111 unused → **INVALID**; BCD add: if sum > 1001 (or carry), add 0110. Excess-3 = digit + 3 (unused 0000,
0001, 0010, 1101, 1110, 1111); 01000101 = BCD 45, excess-3 12.

| n | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gray | 0000 | 0001 | 0011 | 0010 | 0110 | 0111 | 0101 | 0100 | 1100 | 1101 | 1111 | 1110 | 1010 | 1011 | 1001 | 1000 |

**ASCII** (7 bits): A-Z = 65-90 = 41₁₆-5A₁₆ (100xxxx); a-z = 97-122 = 61₁₆-7A₁₆ (110xxxx, = uppercase + 32);
'0'-'9' = 48-57 = 30₁₆-39₁₆ (011xxxx); space = 32 = 20₁₆.

| char dec hex: A 65 41 | B 66 42 | C 67 43 | D 68 44 | E 69 45 | F 70 46 | G 71 47 | H 72 48 | I 73 49 |
|---|---|---|---|---|---|---|---|---|
| J 74 4A | K 75 4B | L 76 4C | M 77 4D | N 78 4E | O 79 4F | P 80 50 | Q 81 51 | R 82 52 |
| S 83 53 | T 84 54 | U 85 55 | V 86 56 | W 87 57 | X 88 58 | Y 89 59 | Z 90 5A | |
| a 97 61 | b 98 62 | c 99 63 | d 100 64 | e 101 65 | f 102 66 | g 103 67 | h 104 68 | i 105 69 |
| j 106 6A | k 107 6B | l 108 6C | m 109 6D | n 110 6E | o 111 6F | p 112 70 | q 113 71 | r 114 72 |
| s 115 73 | t 116 74 | u 117 75 | v 118 76 | w 119 77 | x 120 78 | y 121 79 | z 122 7A | |
| 0 48 30 | 1 49 31 | 2 50 32 | 3 51 33 | 4 52 34 | 5 53 35 | 6 54 36 | 7 55 37 | 8 56 38, 9 57 39 |

**Parity (quiz format):** 7-bit code, parity bit in front (**MSB**). Even parity: total 1's even. Odd: total odd.
B = 1000010 → even **0**1000010, odd **1**1000010. I = 1001001 → even **1**1001001, odd **0**1001001.
BYTE even: 01000010 01011001 11010100 11000101. **Minimum bits = ⌈log₂ N⌉** (seasons 2, months 4, letters 5).

## 4. Boolean algebra (Mano Table 2.1, notes 04)

| | (a) | (b) dual |
|---|---|---|
| identity / complement | x + 0 = x; x + x′ = 1 | x·1 = x; x·x′ = 0 |
| idempotent / null | x + x = x; x + 1 = 1 | x·x = x; x·0 = 0 |
| involution | (x′)′ = x | |
| distributive | x(y + z) = xy + xz | x + yz = (x + y)(x + z) |
| **DeMorgan** | **(x + y)′ = x′y′** | **(xy)′ = x′ + y′** |
| absorption | x + xy = x | x(x + y) = x |
| also | x + x′y = x + y | x(x′ + y) = xy |
| **consensus** | **xy + x′z + yz = xy + x′z** | (x + y)(x′ + z)(y + z) = (x + y)(x′ + z) |

Precedence: parentheses, NOT, AND, OR. Complement of F: dual + complement each literal.

## 5. Gates, truth tables, timing (notes 04)

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"g1","type":"AND","n":2},{"id":"g2","type":"OR","n":2},{"id":"g3","type":"NOT"},{"id":"g4","type":"NAND","n":2},{"id":"g5","type":"NOR","n":2},{"id":"g6","type":"XOR","n":2},{"id":"g7","type":"XNOR","n":2},{"id":"o1","type":"OUT","name":"AND"},{"id":"o2","type":"OUT","name":"OR"},{"id":"o3","type":"OUT","name":"NOTx"},{"id":"o4","type":"OUT","name":"NAND"},{"id":"o5","type":"OUT","name":"NOR"},{"id":"o6","type":"OUT","name":"XOR"},{"id":"o7","type":"OUT","name":"XNOR"}],"wires":[{"from":"x.out","to":"g1.in0"},{"from":"y.out","to":"g1.in1"},{"from":"x.out","to":"g2.in0"},{"from":"y.out","to":"g2.in1"},{"from":"x.out","to":"g3.in"},{"from":"x.out","to":"g4.in0"},{"from":"y.out","to":"g4.in1"},{"from":"x.out","to":"g5.in0"},{"from":"y.out","to":"g5.in1"},{"from":"x.out","to":"g6.in0"},{"from":"y.out","to":"g6.in1"},{"from":"x.out","to":"g7.in0"},{"from":"y.out","to":"g7.in1"},{"from":"g1.out","to":"o1.in"},{"from":"g2.out","to":"o2.in"},{"from":"g3.out","to":"o3.in"},{"from":"g4.out","to":"o4.in"},{"from":"g5.out","to":"o5.in"},{"from":"g6.out","to":"o6.in"},{"from":"g7.out","to":"o7.in"}],"caption":"Gate symbols (Mano Fig 2.5)"}
```

| x y | AND | OR | NAND | NOR | XOR | XNOR |
|---|---|---|---|---|---|---|
| 0 0 | 0 | 0 | 1 | 1 | 0 | 1 |
| 0 1 | 0 | 1 | 1 | 0 | 1 | 0 |
| 1 0 | 0 | 1 | 1 | 0 | 1 | 0 |
| 1 1 | 1 | 1 | 0 | 0 | 0 | 1 |

- **Truth tables: ascending order 000, 001, … 111; values 0/1, never T/F.** First variable = MSB.
- **Timing diagram = drawn waveforms**: inputs in ascending order (x = 0011, y = 0101 or x = 00001111, y = 00110011,
  z = 01010101), compute the output slot by slot, draw it high/low.

```figure
{"kind":"timing","signals":[{"name":"x","wave":"0011"},{"name":"y","wave":"0101"},{"name":"A","wave":"1011"}],"labels":["t1","t2","t3","t4"],"caption":"Quiz 3: A = x + y′"}
```

Quiz 4: A = (x + z)y′ → column **01001100** = Σm(1, 4, 5) = xy′ + y′z. Quiz 5: (z(x + y)′) ⊕ x = x + y′z = Σm(1, 4, 5, 6, 7).

## 6. Canonical forms (notes 05) - the weakest topic

| | minterm mⱼ | maxterm Mⱼ |
|---|---|---|
| rows | **F = 1** | **F = 0** |
| form | AND: x′yz | OR: (x + y′ + z′) |
| prime the variables whose bit is | **0** | **1** |
| function | **F = Σm(1-rows)** | **F = ΠM(0-rows)** |

Check: a minterm is 1 at its own row, a maxterm is 0 at its own row. Σ list and Π list are complementary.
**Full adder: C = Σm(3, 5, 6, 7) = ΠM(0, 1, 2, 4); S = Σm(1, 2, 4, 7) = ΠM(0, 3, 5, 6).**
C = x′yz + xy′z + xyz′ + xyz = (x + y + z)(x + y + z′)(x + y′ + z)(x′ + y + z).
Convert: swap Σ ↔ Π and list the missing numbers. F′ = Σ(0-rows of F).

## 7. K-maps (notes 06)

3-variable: rows x, columns yz = **00 01 11 10** → cells 0 1 3 2 / 4 5 7 6.
4-variable: rows wx and columns yz, both **00 01 11 10** → 0 1 3 2 / 4 5 7 6 / 12 13 15 14 / 8 9 11 10.

```figure
{"kind":"kmap","vars":["w","x","y","z"],"cells":{},"show_minterm_numbers":true,"blank":true,"caption":"4-variable map layout (Mano Fig 3.8)"}
```

- Groups of 1, 2, 4, 8 (rectangles, wraparound, four corners); as large as possible, as few as possible; X's optional.
- **A group = ONE product term**: keep the variables that are constant in the group (1 → x, 0 → x′), drop the rest.
  2ᵏ cells in an n-variable map → n − k literals.
- POS: group the 0's → F′ in SOP → DeMorgan.
- Quiz 6: left map B′D′ + CD′; right map B′ + C′D′ + CD; Σ(1, 2, 3) = x′y + x′z; Σ(0, 2, 3, 7) = x′z′ + yz.

## 8. Adders (notes 07)

| | half adder (x, y) | full adder (x, y, z) |
|---|---|---|
| S | x ⊕ y = x′y + xy′ | x ⊕ y ⊕ z = Σm(1, 2, 4, 7) |
| C | xy | xy + xz + yz = xy + (x ⊕ y)z = Σm(3, 5, 6, 7) |

Full adder = 2 half adders + OR (C = c₁ + c₂). Ripple adder: index 0 = LSB, C₀ = input carry, Cᵢ₊₁ out of stage i.
1101 + 1011 = 1 1000 (C₀..C₄ = 0 1 1 1 1, S₀..S₃ = 0 0 0 1). Truth table with n inputs, m outputs: 2ⁿ rows, n + m columns.

## 9. Stretch formulas (notes 08, 09)

- **MUX recipe (n + 1 variables, 2ⁿ x 1 MUX):** first variables on the selects (MSB = S1/S2); for each select value
  look at the row pair (last variable z = 0, 1): 00 → 0, 11 → 1, 01 → z, 10 → z′. Π given → convert to Σ first.
  Σ(1, 3, 4) → C, C, C′, 0. Σ(1, 3, 4, 11, 12, 13, 14, 15) → D, D, D′, 0, 0, D, 1, 1. Full adder: C = 0, z, z, 1;
  S = z, z′, z′, z.
- **Decoder + OR:** decoder output j = minterm j; one OR gate per function on its Σ list.
- **Priority encoder (Mano, D3 highest):** x = D2 + D3, y = D3 + D1D2′, V = D0 + D1 + D2 + D3.
  (D0 highest: x = D0′D1′, y = D0′D1 + D0′D2′.)
- **Three-state buffer:** 0, 1, high impedance (enable off). 2x1 MUX = 2 buffers + inverter; 4x1 = 4 buffers + 2x4 decoder.
- **Propagation delay = longest input→output path.** P4.16 (XOR 20, NOT 5, others 10): **40 ns**; all gates 5 ns: **15 ns**.
- **Adder-subtractor (Fig 4.13):** M = 0 add, M = 1 subtract (B ⊕ M, C₀ = M); C = C₄; V = C₃ ⊕ C₄.
  M=0, 0111 + 0110 → S 1101, C 0, V 1. M=1, 1000 − 0101 → S 0011, C 1, V 1.
- **Incrementer:** 3 HAs with a constant 1 into the first. **Decrementer:** invert inputs, increment, invert outputs.
- **BCD → excess-3:** w = A + BC + BD, x = B′C + B′D + BC′D′, y = CD + C′D′, z = D′.
  **Excess-3 → BCD:** A = wx + wyz, B = x′y′ + x′z′ + xyz, C = y′z + yz′, D = z′.
- **Combinational** = outputs from present inputs only; **sequential** = inputs + stored state.
  **Latch** = level-sensitive; **flip-flop** = edge-triggered. Positive edge = 0 → 1, negative edge = 1 → 0.

```figure
{"kind":"timing","signals":[{"name":"Clock","wave":"0110","clock":true}],"labels":["0","↑ positive edge","1","↓ negative edge"],"caption":"One clock pulse with its edges"}
```

| D | Q(t+1) | | J K | Q(t+1) | | T | Q(t+1) |
|---|---|---|---|---|---|---|---|
| 0 | 0 | | 0 0 | Q (hold) | | 0 | Q |
| 1 | 1 | | 0 1 | 0 | | 1 | Q′ |
| | | | 1 0 | 1 | | | |
| | | | 1 1 | Q′ (toggle) | | | |

Q(t+1): D → **D**; JK → **JQ′ + K′Q**; T → **T ⊕ Q**. SR latch: 11 forbidden. Flip-flops for N states = ⌈log₂ N⌉
(26 letters → 5). Mealy arrows are **input/output**. Fig 5.16 with 010110111011110 from 00 → outputs **001001000100001**.
