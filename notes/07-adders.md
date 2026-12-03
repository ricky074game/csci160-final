# 07 - Combinational analysis/design, half adder, full adder, 4-bit ripple adder (Mano 4.1-4.5; Quiz 7, finals)

> **Priority: very high.** Quiz 7 was one question: **"Give the truth tables and circuit diagrams for a Half-Adder and
> a Full-Adder."** The Spring 2026 final repeats it word for word (Q2). Old finals also ask:
> - analyse a circuit into F1 and F2: Mano Fig 4.2, which turns out to be a full adder (Spring 2025 Part I);
> - "how many rows and columns in a truth table with 7 inputs and 5 outputs?" (Spring 2025);
> - a design from a verbal description: +1 for inputs 0-3, −3 for inputs 4-7 (Spring 2025 Part II Q3);
> - the 4-bit adder with every A, B, C and S labelled for 1101 + 1011 (Fall 2025 Part III).
>
> Incrementers/decrementers made of half adders and the adder-subtractor are in file 08.

**Learning goals.**
1. Follow Mano's analysis procedure (label gate outputs → expressions → truth table) and design procedure
   (spec → truth table → K-maps → circuit).
2. Reproduce the half-adder and full-adder truth tables, equations and **three** full-adder circuits (SOP, XOR form,
   two half adders + OR) from memory.
3. Trace a 4-bit ripple-carry adder: every Aᵢ, Bᵢ, Cᵢ, Sᵢ.
4. Explain carry propagation (and what carry lookahead does).

**Conventions (Mano 4.3-4.5):**

| Item | Rule |
|---|---|
| Half adder (Table 4.3) | inputs x, y; outputs **S** (sum) and **C** (carry). |
| Full adder (Table 4.4) | inputs x, y and **z** (the carry in); outputs S and C. In the 4-bit adder the names are Aᵢ, Bᵢ, Cᵢ → Sᵢ, Cᵢ₊₁. |
| Bit indices | A₀, B₀, S₀ are the **least significant** bits (rightmost). C₀ is the input carry, C₄ the output carry. |
| Truth tables | ascending order, 0/1 (file 04). |

---

## 1. Analysis and design procedures (Mano 4.3-4.4)

### 1.1 Worked example first: Spring 2025 Part I, "derive F1 and F2 in terms of the inputs" (Mano Fig 4.2, p.128)

Analysis procedure (p.127): **label every gate output** with a symbol, express each in terms of the inputs, substitute.

```figure
{"kind":"circuit","components":[{"id":"A","type":"IN","name":"A"},{"id":"B","type":"IN","name":"B"},{"id":"C","type":"IN","name":"C"},{"id":"ab","type":"AND","n":2},{"id":"ac","type":"AND","n":2},{"id":"bc","type":"AND","n":2},{"id":"f2","type":"OR","n":3},{"id":"t1","type":"OR","n":3},{"id":"t2","type":"AND","n":3},{"id":"nf2","type":"NOT"},{"id":"t3","type":"AND","n":2},{"id":"f1","type":"OR","n":2},{"id":"F1","type":"OUT","name":"F1"},{"id":"F2","type":"OUT","name":"F2"}],"wires":[{"from":"A.out","to":"ab.in0"},{"from":"B.out","to":"ab.in1"},{"from":"A.out","to":"ac.in0"},{"from":"C.out","to":"ac.in1"},{"from":"B.out","to":"bc.in0"},{"from":"C.out","to":"bc.in1"},{"from":"ab.out","to":"f2.in0"},{"from":"ac.out","to":"f2.in1"},{"from":"bc.out","to":"f2.in2"},{"from":"A.out","to":"t1.in0"},{"from":"B.out","to":"t1.in1"},{"from":"C.out","to":"t1.in2"},{"from":"A.out","to":"t2.in0"},{"from":"B.out","to":"t2.in1"},{"from":"C.out","to":"t2.in2"},{"from":"f2.out","to":"nf2.in"},{"from":"nf2.out","to":"t3.in0"},{"from":"t1.out","to":"t3.in1"},{"from":"t2.out","to":"f1.in0"},{"from":"t3.out","to":"f1.in1"},{"from":"f1.out","to":"F1.in"},{"from":"f2.out","to":"F2.in"}],"caption":"Mano Fig 4.2 (Spring 2025 Part I): F2 = AB + AC + BC; F1 = A ⊕ B ⊕ C"}
```

- F2 = **AB + AC + BC**
- T1 = A + B + C, T2 = ABC, T3 = F2′T1
- F1 = T2 + T3 = ABC + (AB + AC + BC)′(A + B + C)

Simplify (Mano p.128): (AB + AC + BC)′ = (A′ + B′)(A′ + C′)(B′ + C′) = A′B′ + A′C′ + B′C′, so
T3 = A′B′C + A′BC′ + AB′C′ and **F1 = A′B′C + A′BC′ + AB′C′ + ABC = A ⊕ B ⊕ C**.

| A B C | F2 | T1 | T2 | F2′ | T3 | F1 |
|---|---|---|---|---|---|---|
| 000 | 0 | 0 | 0 | 1 | 0 | 0 |
| 001 | 0 | 1 | 0 | 1 | 1 | 1 |
| 010 | 0 | 1 | 0 | 1 | 1 | 1 |
| 011 | 1 | 1 | 0 | 0 | 0 | 0 |
| 100 | 0 | 1 | 0 | 1 | 1 | 1 |
| 101 | 1 | 1 | 0 | 0 | 0 | 0 |
| 110 | 1 | 1 | 0 | 0 | 0 | 0 |
| 111 | 1 | 1 | 1 | 0 | 0 | 1 |

"F1 and F2 implement a **full adder**: F1 is the sum, F2 the carry" (p.129).

### 1.2 Truth table size (Spring 2025 Part I Q2)

n inputs → **2ⁿ rows**; columns = inputs + outputs. 7 inputs and 5 outputs → 2⁷ = **128 rows**, **12 columns**
(7 + 5). Variant: 4 inputs, 7 outputs (seven-segment) → 16 rows, 11 columns.

### 1.3 Design procedure (Mano p.129)

1. From the specification, determine the number of inputs and outputs and **name** them.
2. Derive the **truth table**.
3. Get the **simplified Boolean functions** (K-maps) for each output.
4. Draw the **logic diagram** and verify it.

**Worked example: Spring 2025 Part II Q3.** Inputs x, y, z (a 3-bit number), outputs A, B, C. Inputs 0-3 → output =
input + 1; inputs 4-7 → output = input − 3.

| x y z | value | output | A B C |
|---|---|---|---|
| 000 | 0 | 1 | 001 |
| 001 | 1 | 2 | 010 |
| 010 | 2 | 3 | 011 |
| 011 | 3 | 4 | 100 |
| 100 | 4 | 1 | 001 |
| 101 | 5 | 2 | 010 |
| 110 | 6 | 3 | 011 |
| 111 | 7 | 4 | 100 |

A = Σ(3, 7) = **yz**; B = Σ(1, 2, 5, 6) = **y′z + yz′** (= y ⊕ z); C = Σ(0, 2, 4, 6) = **z′**. (x does not matter:
both halves of the table are the same.)

```figure
{"kind":"kmap","vars":["x","y","z"],"cells":{"1":"1","2":"1","5":"1","6":"1"},"groups":[[1,5],[2,6]],"show_minterm_numbers":true,"caption":"Output B: B = y′z + yz′"}
```

```figure
{"kind":"circuit","components":[{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"ny","type":"NOT"},{"id":"nz","type":"NOT"},{"id":"ga","type":"AND","n":2},{"id":"g1","type":"AND","n":2},{"id":"g2","type":"AND","n":2},{"id":"gb","type":"OR","n":2},{"id":"A","type":"OUT","name":"A"},{"id":"B","type":"OUT","name":"B"},{"id":"C","type":"OUT","name":"C"}],"wires":[{"from":"y.out","to":"ny.in"},{"from":"z.out","to":"nz.in"},{"from":"y.out","to":"ga.in0"},{"from":"z.out","to":"ga.in1"},{"from":"ny.out","to":"g1.in0"},{"from":"z.out","to":"g1.in1"},{"from":"y.out","to":"g2.in0"},{"from":"nz.out","to":"g2.in1"},{"from":"g1.out","to":"gb.in0"},{"from":"g2.out","to":"gb.in1"},{"from":"ga.out","to":"A.in"},{"from":"gb.out","to":"B.in"},{"from":"nz.out","to":"C.in"}],"caption":"Spring 2025 Part II Q3: A = yz; B = y′z + yz′; C = z′ (input x is not needed)"}
```

Mano's own design example is the BCD-to-excess-3 converter (4.4, Fig 4.4, p.133); see file 08.

---

## 2. Half adder (Mano 4.5, Table 4.3, Fig 4.5, p.134)

### 2.1 Worked example first: Quiz 7, the half adder

Adds two bits x + y. Output S = sum bit, C = carry.

```figure
{"kind":"truthtable","inputs":["x","y"],"outputs":["C","S"],"rows":[["0","0","0","0"],["0","1","0","1"],["1","0","0","1"],["1","1","1","0"]],"caption":"Half adder (Mano Table 4.3): S = x′y + xy′; C = xy"}
```

**S = x′y + xy′ = x ⊕ y**, **C = xy**.

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"g1","type":"XOR","n":2},{"id":"g2","type":"AND","n":2},{"id":"S","type":"OUT","name":"S"},{"id":"C","type":"OUT","name":"C"}],"wires":[{"from":"x.out","to":"g1.in0"},{"from":"y.out","to":"g1.in1"},{"from":"x.out","to":"g2.in0"},{"from":"y.out","to":"g2.in1"},{"from":"g1.out","to":"S.in"},{"from":"g2.out","to":"C.in"}],"caption":"Half adder (Mano Fig 4.5 b): S = x ⊕ y; C = xy"}
```

Mano Fig 4.5 (a) also shows the SOP version: two ANDs (x′y, xy′) into an OR for S. Either is a correct answer.

---

## 3. Full adder (Mano Table 4.4, Figs 4.6-4.8, p.135-137)

### 3.1 Worked example first: Quiz 7, the full adder

Adds three bits x + y + z (z = carry from the previous position). The two outputs together are the binary count of
1's among the inputs.

```figure
{"kind":"truthtable","inputs":["x","y","z"],"outputs":["C","S"],"rows":[["0","0","0","0","0"],["0","0","1","0","1"],["0","1","0","0","1"],["0","1","1","1","0"],["1","0","0","0","1"],["1","0","1","1","0"],["1","1","0","1","0"],["1","1","1","1","1"]],"caption":"Full adder (Mano Table 4.4): C = xy + xz + yz; S = x ⊕ y ⊕ z"}
```

S = Σm(1, 2, 4, 7) = x′y′z + x′yz′ + xy′z′ + xyz = **x ⊕ y ⊕ z** (no K-map simplification: checkerboard).
C = Σm(3, 5, 6, 7) = **xy + xz + yz** (three pairs on the K-map, file 06 section 2.1).
Also C = xy + (x ⊕ y)z (Mano p.137).

**Circuit 1 (Mano Fig 4.7, sum of products):**

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"nx","type":"NOT"},{"id":"ny","type":"NOT"},{"id":"nz","type":"NOT"},{"id":"a1","type":"AND","n":3},{"id":"a2","type":"AND","n":3},{"id":"a3","type":"AND","n":3},{"id":"a4","type":"AND","n":3},{"id":"os","type":"OR","n":4},{"id":"b1","type":"AND","n":2},{"id":"b2","type":"AND","n":2},{"id":"b3","type":"AND","n":2},{"id":"oc","type":"OR","n":3},{"id":"S","type":"OUT","name":"S"},{"id":"C","type":"OUT","name":"C"}],"wires":[{"from":"x.out","to":"nx.in"},{"from":"y.out","to":"ny.in"},{"from":"z.out","to":"nz.in"},{"from":"nx.out","to":"a1.in0"},{"from":"ny.out","to":"a1.in1"},{"from":"z.out","to":"a1.in2"},{"from":"nx.out","to":"a2.in0"},{"from":"y.out","to":"a2.in1"},{"from":"nz.out","to":"a2.in2"},{"from":"x.out","to":"a3.in0"},{"from":"ny.out","to":"a3.in1"},{"from":"nz.out","to":"a3.in2"},{"from":"x.out","to":"a4.in0"},{"from":"y.out","to":"a4.in1"},{"from":"z.out","to":"a4.in2"},{"from":"a1.out","to":"os.in0"},{"from":"a2.out","to":"os.in1"},{"from":"a3.out","to":"os.in2"},{"from":"a4.out","to":"os.in3"},{"from":"x.out","to":"b1.in0"},{"from":"y.out","to":"b1.in1"},{"from":"x.out","to":"b2.in0"},{"from":"z.out","to":"b2.in1"},{"from":"y.out","to":"b3.in0"},{"from":"z.out","to":"b3.in1"},{"from":"b1.out","to":"oc.in0"},{"from":"b2.out","to":"oc.in1"},{"from":"b3.out","to":"oc.in2"},{"from":"os.out","to":"S.in"},{"from":"oc.out","to":"C.in"}],"caption":"Full adder, sum of products (Mano Fig 4.7): S = x′y′z + x′yz′ + xy′z′ + xyz; C = xy + xz + yz"}
```

**Circuit 2 (Mano Fig 4.8): two half adders and an OR gate.** HA1 adds x + y; HA2 adds its sum to z; the carries are
OR-ed: S = (x ⊕ y) ⊕ z, C = xy + (x ⊕ y)z.

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"x1","type":"XOR","n":2},{"id":"a1","type":"AND","n":2},{"id":"x2","type":"XOR","n":2},{"id":"a2","type":"AND","n":2},{"id":"o1","type":"OR","n":2},{"id":"S","type":"OUT","name":"S"},{"id":"C","type":"OUT","name":"C"}],"wires":[{"from":"x.out","to":"x1.in0"},{"from":"y.out","to":"x1.in1"},{"from":"x.out","to":"a1.in0"},{"from":"y.out","to":"a1.in1"},{"from":"x1.out","to":"x2.in0"},{"from":"z.out","to":"x2.in1"},{"from":"x1.out","to":"a2.in0"},{"from":"z.out","to":"a2.in1"},{"from":"a1.out","to":"o1.in0"},{"from":"a2.out","to":"o1.in1"},{"from":"x2.out","to":"S.in"},{"from":"o1.out","to":"C.in"}],"caption":"Full adder from two half adders + OR (Mano Fig 4.8): S = x ⊕ y ⊕ z; C = xy + (x ⊕ y)z"}
```

The same thing drawn with half-adder blocks:

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"h1","type":"HA"},{"id":"h2","type":"HA"},{"id":"o1","type":"OR","n":2},{"id":"S","type":"OUT","name":"S"},{"id":"C","type":"OUT","name":"C"}],"wires":[{"from":"x.out","to":"h1.a"},{"from":"y.out","to":"h1.b"},{"from":"h1.s","to":"h2.a"},{"from":"z.out","to":"h2.b"},{"from":"h1.c","to":"o1.in0"},{"from":"h2.c","to":"o1.in1"},{"from":"h2.s","to":"S.in"},{"from":"o1.out","to":"C.in"}],"caption":"Full adder = HA + HA + OR: S = x ⊕ y ⊕ z; C = xy + xz + yz"}
```

### Check yourself
1. Full adder inputs x = 1, y = 0, z = 1. S? C? 2. Why is the full adder's S not simplified by the K-map?
3. Write C = xy + xz + yz as a product of maxterms.

<details><summary>Answer</summary>

1. 1 + 0 + 1 = 2 = 10₂ → **C = 1, S = 0**.
2. No two 1's of S are adjacent (m1, m2, m4, m7 form a checkerboard), so every minterm stays.
3. C = ΠM(0, 1, 2, 4) = (x + y + z)(x + y + z′)(x + y′ + z)(x′ + y + z) (file 05).
</details>

---

## 4. The 4-bit ripple-carry adder (Mano 4.5, Fig 4.9, p.137-138)

Four full adders in a chain: FAᵢ adds Aᵢ + Bᵢ + Cᵢ, gives Sᵢ and Cᵢ₊₁, and Cᵢ₊₁ goes into the next stage.
C₀ is the input carry (0 for plain addition), C₄ is the output carry.

```figure
{"kind":"circuit","components":[{"id":"A3","type":"IN","name":"A3"},{"id":"A2","type":"IN","name":"A2"},{"id":"A1","type":"IN","name":"A1"},{"id":"A0","type":"IN","name":"A0"},{"id":"B3","type":"IN","name":"B3"},{"id":"B2","type":"IN","name":"B2"},{"id":"B1","type":"IN","name":"B1"},{"id":"B0","type":"IN","name":"B0"},{"id":"C0","type":"IN","name":"C0"},{"id":"f0","type":"FA"},{"id":"f1","type":"FA"},{"id":"f2","type":"FA"},{"id":"f3","type":"FA"},{"id":"S0","type":"OUT","name":"S0"},{"id":"S1","type":"OUT","name":"S1"},{"id":"S2","type":"OUT","name":"S2"},{"id":"S3","type":"OUT","name":"S3"},{"id":"C4","type":"OUT","name":"C4"}],"wires":[{"from":"A0.out","to":"f0.a"},{"from":"B0.out","to":"f0.b"},{"from":"C0.out","to":"f0.cin"},{"from":"A1.out","to":"f1.a"},{"from":"B1.out","to":"f1.b"},{"from":"f0.cout","to":"f1.cin"},{"from":"A2.out","to":"f2.a"},{"from":"B2.out","to":"f2.b"},{"from":"f1.cout","to":"f2.cin"},{"from":"A3.out","to":"f3.a"},{"from":"B3.out","to":"f3.b"},{"from":"f2.cout","to":"f3.cin"},{"from":"f0.s","to":"S0.in"},{"from":"f1.s","to":"S1.in"},{"from":"f2.s","to":"S2.in"},{"from":"f3.s","to":"S3.in"},{"from":"f3.cout","to":"C4.in"}],"caption":"Mano Fig 4.9: 4-bit ripple-carry adder (C1, C2, C3 are the internal carries between the stages)"}
```

### 4.1 Worked example first: Fall 2025 Part III, 1101 + 1011

Write the numbers with **index 0 on the right**: A = 1101 → A₃ A₂ A₁ A₀ = 1 1 0 1; B = 1011 → B₃ B₂ B₁ B₀ = 1 0 1 1.
Work from stage 0 (right) to stage 3 (left), carrying as you go.

| stage i | 3 | 2 | 1 | 0 |
|---|---|---|---|---|
| input carry Cᵢ | 1 | 1 | 1 | **0** (C₀) |
| Aᵢ | 1 | 1 | 0 | 1 |
| Bᵢ | 1 | 0 | 1 | 1 |
| Sᵢ | 1 | 0 | 0 | 0 |
| output carry Cᵢ₊₁ | **1** (C₄) | 1 | 1 | 1 |

Stage 0: 1 + 1 + 0 = 10 → S₀ = 0, C₁ = 1. Stage 1: 0 + 1 + 1 = 10 → S₁ = 0, C₂ = 1.
Stage 2: 1 + 0 + 1 = 10 → S₂ = 0, C₃ = 1. Stage 3: 1 + 1 + 1 = 11 → S₃ = 1, C₄ = 1.

(a) 1101 + 1011 = **1 1000** (13 + 11 = 24)
(b) **A₀ = 1, A₁ = 0, A₂ = 1, A₃ = 1**
(c) **B₀ = 1, B₁ = 1, B₂ = 0, B₃ = 1**
(d) **C₀ = 0, C₁ = 1, C₂ = 1, C₃ = 1, C₄ = 1**
(e) **S₀ = 0, S₁ = 0, S₂ = 0, S₃ = 1**

### 4.2 Variant: Mano's example (p.138), A = 1011, B = 0011

| i | 3 | 2 | 1 | 0 |
|---|---|---|---|---|
| input carry Cᵢ | 0 | 1 | 1 | 0 |
| Aᵢ | 1 | 0 | 1 | 1 |
| Bᵢ | 0 | 0 | 1 | 1 |
| Sᵢ | 1 | 1 | 1 | 0 |
| output carry Cᵢ₊₁ | 0 | 0 | 1 | 1 |

S = **1110** (11 + 3 = 14), C₄ = 0. More (verified): 0111 + 0110 = 1101, carries C₁..C₄ = 0, 1, 1, 0;
1001 + 0111 = 1 0000, C₁..C₄ = 1, 1, 1, 1.

### 4.3 Carry propagation (Mano p.138-141)

The S₃ output is not correct until the carry has rippled through all four stages: the delay grows with the number of
bits (2 gate levels per stage for the carry). **Carry lookahead** removes the ripple: with Gᵢ = AᵢBᵢ (generate) and
Pᵢ = Aᵢ ⊕ Bᵢ (propagate), Sᵢ = Pᵢ ⊕ Cᵢ and Cᵢ₊₁ = Gᵢ + PᵢCᵢ, so C₂ = G₁ + P₁G₀ + P₁P₀C₀ etc. are two-level circuits
computed in parallel (Fig 4.12). The 74283 IC (Fig P4.16) is a 4-bit adder built this way; file 08 covers its delay.

---

## 5. Exam traps

1. **S and C swapped.** C (carry) is the AND-like output (1 only for two or more 1's); S is the XOR.
2. **Half adder has 2 inputs, full adder has 3.** A full adder without the carry input is a half adder.
3. **Index 0 is the rightmost bit.** In "A = 1101", A₀ = 1, A₁ = 0, A₂ = 1, A₃ = 1.
4. **C₀ is the input carry** (0 for addition), C₄ the final carry out. There are 5 carries for 4 bits.
5. **Truth tables in ascending order with 0/1**, both outputs as columns.
6. **Label each gate output** when analysing (T1, T2, …); the grader looks for the intermediate expressions.
7. **Rows = 2ⁿ, columns = inputs + outputs.**
8. The full-adder circuit must show all three inputs and both outputs, labelled.

## 6. What the exam asks (quick reference)

| Likely question | Section | Full answer |
|---|---|---|
| truth tables + circuits for HA and FA (Quiz 7, Spring 2026) | 2, 3 | both tables (ascending), S and C equations, labelled circuits |
| derive F1, F2 from a circuit | 1.1 | labelled gate outputs, F2 = AB + AC + BC, F1 = A ⊕ B ⊕ C |
| rows/columns for n inputs, m outputs | 1.2 | 2ⁿ rows, n + m columns |
| design from a verbal description | 1.3 | truth table, K-maps, SOP, logic diagram |
| 4-bit adder: all A, B, C, S values | 4.1 | values per index, carries C₀ … C₄ |

Checklist:
- [ ] HA: S = x ⊕ y, C = xy; FA: S = x ⊕ y ⊕ z, C = xy + xz + yz
- [ ] Index 0 = LSB; carries computed right to left
- [ ] Circuit inputs and outputs labelled
