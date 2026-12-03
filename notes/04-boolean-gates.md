# 04 - Boolean algebra, logic gates, truth tables, timing diagrams, circuits (Mano 1.9, 2.1-2.5, 2.8; Quizzes 3, 4, 5)

> **Priority: very high.** Quizzes 3, 4 and 5 all ask some form of "expression ↔ truth table ↔ circuit ↔ timing
> diagram":
> - **Quiz 3** Q6: the **timing diagram** for A = x + y′.
> - **Quiz 4** Q5-Q6: **truth table** and **circuit** for A = (x + z)y′. Extra credit: its **timing diagram** with
>   x = 00001111, y = 00110011, z = 01010101.
> - **Quiz 5** Q1: read a **circuit** and write its expression and truth table.
>
> **Known weak spots (worst first):**
> 1. A timing diagram was answered with a truth table. The answer must be **drawn waveforms** (section 4).
> 2. "**Ascending order**" was ignored: a truth table started at 111, and T/F was written instead of **0/1**.
>    The rows always go 000, 001, … 111, and the values are 0 and 1 (section 3).

**Learning goals.**
1. Use the postulates and theorems of Table 2.1 (DeMorgan, absorption, consensus) to simplify and to complement.
2. Know the symbol, expression and truth table of AND, OR, NOT, NAND, NOR, XOR, XNOR and the buffer (Fig 2.5).
3. Build a truth table from an expression **in ascending order with 0/1**, with helper columns.
4. Draw a **timing diagram** for an expression from given input waveforms.
5. Draw a circuit from an expression, and read an expression off a circuit.

**Conventions (textbook + this lecturer):**

| Item | Rule |
|---|---|
| Complement | Prime: x′ (Mano), also written x̄. (xy)′ ≠ x′y′. |
| Precedence (Mano p.45) | (1) parentheses, (2) NOT, (3) AND, (4) OR. xy′ + z means (x·(y′)) + z. |
| Truth table order | **Ascending binary order**, first variable = MSB: for x, y, z the rows are 000, 001, 010, 011, 100, 101, 110, 111 (row number = minterm number). Values are **0 and 1**. |
| Timing diagrams | Each **column is a moment in time** t1, t2, …; the inputs are listed "**in ascending order**" exactly like truth-table rows; the output is computed column by column (quiz-3 notes p.3: a = 0011, b = 0101, M = a + b = 0111, N = (a ⊕ b)′ = 1001, a ⊕ b = 0110). The answer is a **drawn waveform** (high = 1, low = 0). |
| Gates | Mano Fig 2.5 (p.61). The lecturer: "Know the truth tables and gates for AND, OR, NOT, XOR, XNOR" (quiz-3 notes p.3). |

---

## 1. Boolean algebra (Mano 2.3-2.4, Table 2.1 p.43)

### 1.1 Worked example first: simplify F = x′y′z + x′yz + xy′ (Mano p.47)

x′y′z + x′yz + xy′ = x′z(y′ + y) + xy′   (distributive)
             = x′z·1 + xy′             (x + x′ = 1)
             = **x′z + xy′**             (x·1 = x)

### 1.2 Table 2.1: postulates and theorems

| # | (a) | (b) (dual) |
|---|---|---|
| Postulate 2 | x + 0 = x | x · 1 = x |
| Postulate 5 | x + x′ = 1 | x · x′ = 0 |
| Theorem 1 | x + x = x | x · x = x |
| Theorem 2 | x + 1 = 1 | x · 0 = 0 |
| Theorem 3 (involution) | (x′)′ = x | |
| Postulate 3 (commutative) | x + y = y + x | xy = yx |
| Theorem 4 (associative) | x + (y + z) = (x + y) + z | x(yz) = (xy)z |
| Postulate 4 (distributive) | x(y + z) = xy + xz | **x + yz = (x + y)(x + z)** |
| Theorem 5 (**DeMorgan**) | **(x + y)′ = x′y′** | **(xy)′ = x′ + y′** |
| Theorem 6 (absorption) | x + xy = x | x(x + y) = x |

**Duality** (p.43): swap + ↔ · and 0 ↔ 1 and the identity stays true. **DeMorgan for n variables** (p.49):
(A + B + C)′ = A′B′C′, (ABC)′ = A′ + B′ + C′: "break the bar, change the sign".

### 1.3 Classic simplifications (Mano p.47-49; all verified by truth table)

| expression | result | how |
|---|---|---|
| x(x′ + y) | xy | xx′ + xy = 0 + xy |
| x + x′y | x + y | (x + x′)(x + y) |
| (x + y)(x + y′) | x | x + yy′ |
| xy + x′z + yz | **xy + x′z** | **consensus theorem**: yz = yz(x + x′) is absorbed |
| (x + y)(x′ + z)(y + z) | (x + y)(x′ + z) | dual of consensus |
| xyz + x′y + xyz′ | y | xy(z + z′) + x′y = xy + x′y |

### 1.4 Complement of a function (Mano Examples 2.2-2.3, p.50)

Apply DeMorgan repeatedly, or **take the dual and complement each literal**:
- F₁ = x′yz′ + x′y′z → F₁′ = (x + y′ + z)(x + y + z′).
- F₂ = x(y′z′ + yz) → F₂′ = x′ + (y + z)(y′ + z′).

### Check yourself
1. Simplify AB + A′C + BC. 2. Complement (A + B)C′. 3. Simplify (x + y)(x′ + y).

<details><summary>Answer</summary>

1. AB + A′C (consensus: BC is redundant). 2. A′B′ + C. 3. y (xx′ + y = y).
</details>

---

## 2. Logic gates (Mano 1.9 p.30-33, 2.8 Fig 2.5 p.61)

### 2.1 The eight gates

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"g1","type":"AND","n":2},{"id":"g2","type":"OR","n":2},{"id":"g3","type":"NOT"},{"id":"g4","type":"BUF"},{"id":"g5","type":"NAND","n":2},{"id":"g6","type":"NOR","n":2},{"id":"g7","type":"XOR","n":2},{"id":"g8","type":"XNOR","n":2},{"id":"o1","type":"OUT","name":"AND"},{"id":"o2","type":"OUT","name":"OR"},{"id":"o3","type":"OUT","name":"NOTx"},{"id":"o4","type":"OUT","name":"BUFx"},{"id":"o5","type":"OUT","name":"NAND"},{"id":"o6","type":"OUT","name":"NOR"},{"id":"o7","type":"OUT","name":"XOR"},{"id":"o8","type":"OUT","name":"XNOR"}],"wires":[{"from":"x.out","to":"g1.in0"},{"from":"y.out","to":"g1.in1"},{"from":"x.out","to":"g2.in0"},{"from":"y.out","to":"g2.in1"},{"from":"x.out","to":"g3.in"},{"from":"x.out","to":"g4.in"},{"from":"x.out","to":"g5.in0"},{"from":"y.out","to":"g5.in1"},{"from":"x.out","to":"g6.in0"},{"from":"y.out","to":"g6.in1"},{"from":"x.out","to":"g7.in0"},{"from":"y.out","to":"g7.in1"},{"from":"x.out","to":"g8.in0"},{"from":"y.out","to":"g8.in1"},{"from":"g1.out","to":"o1.in"},{"from":"g2.out","to":"o2.in"},{"from":"g3.out","to":"o3.in"},{"from":"g4.out","to":"o4.in"},{"from":"g5.out","to":"o5.in"},{"from":"g6.out","to":"o6.in"},{"from":"g7.out","to":"o7.in"},{"from":"g8.out","to":"o8.in"}],"caption":"Mano Fig 2.5: the gate symbols. AND (flat back, round front), OR (curved back, pointed front), NOT (triangle + bubble), buffer (triangle), NAND/NOR (AND/OR + bubble), XOR (OR with an extra curved line at the back), XNOR (XOR + bubble)."}
```

| gate | expression | x y = 00 | 01 | 10 | 11 | in words |
|---|---|---|---|---|---|---|
| AND | F = xy | 0 | 0 | 0 | 1 | 1 only if all inputs are 1 |
| OR | F = x + y | 0 | 1 | 1 | 1 | 1 if any input is 1 |
| NAND | F = (xy)′ | 1 | 1 | 1 | 0 | 0 only if all inputs are 1 |
| NOR | F = (x + y)′ | 1 | 0 | 0 | 0 | 1 only if all inputs are 0 |
| XOR | F = x ⊕ y = xy′ + x′y | 0 | 1 | 1 | 0 | 1 if the inputs differ (odd number of 1's) |
| XNOR (equivalence) | F = (x ⊕ y)′ = xy + x′y′ | 1 | 0 | 0 | 1 | 1 if the inputs are equal |

NOT (inverter): F = x′ (0 → 1, 1 → 0). Buffer: F = x (only amplifies). NAND and NOR are **universal** (Mano 3.6): any
circuit can be built from them alone. XOR facts (Mano 3.8, p.104): x ⊕ 0 = x, x ⊕ 1 = x′, x ⊕ x = 0, x ⊕ x′ = 1.
Multi-input AND/OR gates are fine (Fig 1.6 p.33): a 3-input AND outputs 1 only when all three are 1. Multi-input XOR =
odd function (1 when an odd number of inputs are 1).

---

## 3. Truth table from an expression (Quiz 4 Q5)

### 3.1 Worked example first: Quiz 4, A = (x + z)y′

"Draw the truth table. **List the inputs in ascending order.**" Three variables → 2³ = 8 rows, x is the MSB.
Add helper columns for the sub-expressions, then compute A row by row.

| x | y | z | x + z | y′ | **A = (x + z)y′** |
|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 1 | **0** |
| 0 | 0 | 1 | 1 | 1 | **1** |
| 0 | 1 | 0 | 0 | 0 | **0** |
| 0 | 1 | 1 | 1 | 0 | **0** |
| 1 | 0 | 0 | 1 | 1 | **1** |
| 1 | 0 | 1 | 1 | 1 | **1** |
| 1 | 1 | 0 | 1 | 0 | **0** |
| 1 | 1 | 1 | 1 | 0 | **0** |

```figure
{"kind":"truthtable","inputs":["x","y","z"],"outputs":["A"],"rows":[["0","0","0","0"],["0","0","1","1"],["0","1","0","0"],["0","1","1","0"],["1","0","0","1"],["1","0","1","1"],["1","1","0","0"],["1","1","1","0"]],"caption":"Quiz 4 Q5: A = (x + z)y′; rows in ascending order 000 → 111. A is 1 at rows 1, 4, 5: A = Σm(1,4,5)."}
```

Column A read top to bottom: **0 1 0 0 1 1 0 0**. A = Σm(1, 4, 5) (file 05); minimal SOP **xy′ + y′z** (file 06).

**How to write the input columns fast:** the last column alternates 0 1 0 1 …, the middle one 0 0 1 1 …, the first
0 0 0 0 1 1 1 1 (that is counting 0-7 in binary, file 01).

### 3.2 Variants (verified)

| expression | output column (rows 000 → 111) | minterms |
|---|---|---|
| (x + y′)z | 0 1 0 0 0 1 0 1 | Σm(1, 5, 7) |
| (y + z′)x′ | 1 0 1 1 0 0 0 0 | Σm(0, 2, 3) |
| ((x + y)z′)′ | 1 1 0 1 1 1 0 1 | Σm(0, 1, 3, 5, 7) |
| (x(y + z)′) ⊕ z | 0 1 0 1 1 1 0 1 | Σm(1, 3, 4, 5, 7) |
| xy + x′z | 0 1 0 1 0 0 1 1 | Σm(1, 3, 6, 7) |
| x + y′ (2 variables) | 1 0 1 1 | Σm(0, 2, 3) |

### Check yourself
1. Truth table of F = x′y + z, ascending order. 2. How many rows for 4 variables? For 7 inputs (Spring 2025 final)?

<details><summary>Answer</summary>

1. Rows 000 → 111: F = 0 1 1 1 0 1 0 1 (Σm(1, 2, 3, 5, 7)).
2. 2⁴ = 16 rows. 2⁷ = **128** rows (the Spring 2025 final asks exactly this).
</details>

---

## 4. Timing diagrams (Mano Fig 1.5 p.32; Quiz 3 Q6, Quiz 4 extra credit)

A timing diagram shows each signal as a waveform over time: **high (1)** or **low (0)**. Mano Fig 1.5 shows AND/OR/NOT
responding to x = 0011…, y = 0101… The gate output at each moment depends only on the inputs at that same moment
(ignoring propagation delay). This is the **same computation as a truth table**, but the answer is a picture.

### 4.1 Worked example first: Quiz 3, A = x + y′

Given x = 0011 and y = 0101 (four time slots t1-t4: exactly the rows 00, 01, 10, 11 in ascending order):

| time | t1 | t2 | t3 | t4 |
|---|---|---|---|---|
| x | 0 | 0 | 1 | 1 |
| y | 0 | 1 | 0 | 1 |
| y′ | 1 | 0 | 1 | 0 |
| **A = x + y′** | **1** | **0** | **1** | **1** |

Now **draw** it (this is the step that cost points: a table alone is not a timing diagram):

```figure
{"kind":"timing","signals":[{"name":"x","wave":"0011"},{"name":"y","wave":"0101"},{"name":"y'","wave":"1010"},{"name":"A","wave":"1011"}],"labels":["t1","t2","t3","t4"],"caption":"Quiz 3 Q6: A = x + y′; A is high in t1, low in t2, high in t3 and t4"}
```

How to draw by hand: (1) copy the input waveforms, (2) draw a dotted vertical line at every time boundary, (3) for each
slot compute the output and draw a **horizontal line high (1) or low (0)** across the slot, (4) join the slots with
**vertical edges** where the value changes. A run of equal values is one long flat line.

### 4.2 Variant: Quiz 4 extra credit, A = (x + z)y′ with 8 time slots

x = 00001111, y = 00110011, z = 01010101 (the 8 truth-table rows in ascending order).
A = column of section 3.1 = **01001100**.

```figure
{"kind":"timing","signals":[{"name":"x","wave":"00001111"},{"name":"y","wave":"00110011"},{"name":"z","wave":"01010101"},{"name":"A","wave":"01001100"}],"labels":["t1","t2","t3","t4","t5","t6","t7","t8"],"caption":"Quiz 4 extra credit: A = (x + z)y′. A is high in t2, t5, t6."}
```

### 4.3 The lecturer's example (quiz-3 notes p.3): a = 0011, b = 0101

```figure
{"kind":"timing","signals":[{"name":"a","wave":"0011"},{"name":"b","wave":"0101"},{"name":"M","wave":"0111"},{"name":"N","wave":"1001"},{"name":"P","wave":"0110"}],"labels":["t1","t2","t3","t4"],"caption":"Lecture: M = a + b; N = a ⊙ b; P = a ⊕ b (N is the XNOR)."}
```

### 4.4 More drills (verified)

| expression | inputs | output wave |
|---|---|---|
| F = xy′ | x = 0011, y = 0101 | 0010 |
| F = (x + y)′ (NOR) | x = 0011, y = 0101 | 1000 |
| F = (xy)′ (NAND) | x = 0011, y = 0101 | 1110 |
| F = x ⊕ y | x = 0110 1001, y = 0011 0011 | 0101 1010 |
| F = xy + z | x = 00001111, y = 00110011, z = 01010101 | 01010111 |

```figure
{"kind":"timing","signals":[{"name":"x","wave":"00001111"},{"name":"y","wave":"00110011"},{"name":"z","wave":"01010101"},{"name":"F","wave":"01010111"}],"labels":["t1","t2","t3","t4","t5","t6","t7","t8"],"caption":"Drill: F = xy + z."}
```

### Check yourself
Draw the timing diagram of F = x′ + y for x = 0011, y = 0101.

<details><summary>Answer</summary>

F = 1101: high in t1, t2, low in t3, high in t4.

```figure
{"kind":"timing","signals":[{"name":"x","wave":"0011"},{"name":"y","wave":"0101"},{"name":"F","wave":"1101"}],"labels":["t1","t2","t3","t4"],"caption":"F = x′ + y"}
```
</details>

---

## 5. Circuits: expression → circuit and circuit → expression (Mano 2.6 Fig 2.1-2.2, 4.3)

### 5.1 Worked example first: Quiz 4 Q6, draw the circuit for A = (x + z)y′

Work **from the inside out**: each operator is one gate. x + z → OR gate; y′ → NOT gate; the product → AND gate.

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"g1","type":"OR","n":2},{"id":"n1","type":"NOT"},{"id":"g2","type":"AND","n":2},{"id":"A","type":"OUT","name":"A"}],"wires":[{"from":"x.out","to":"g1.in0"},{"from":"z.out","to":"g1.in1"},{"from":"y.out","to":"n1.in"},{"from":"g1.out","to":"g2.in0"},{"from":"n1.out","to":"g2.in1"},{"from":"g2.out","to":"A.in"}],"caption":"Quiz 4 Q6: A = (x + z)y′ (OR, NOT, AND)"}
```

Variant: F = xy′ + z → NOT on y, AND(x, y′), OR with z.

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"n1","type":"NOT"},{"id":"g1","type":"AND","n":2},{"id":"g2","type":"OR","n":2},{"id":"F","type":"OUT","name":"F"}],"wires":[{"from":"y.out","to":"n1.in"},{"from":"x.out","to":"g1.in0"},{"from":"n1.out","to":"g1.in1"},{"from":"g1.out","to":"g2.in0"},{"from":"z.out","to":"g2.in1"},{"from":"g2.out","to":"F.in"}],"caption":"Variant: F = xy′ + z"}
```

### 5.2 Worked example: Quiz 5 Q1, the circuit → expression → truth table (Mano 4.3 analysis procedure, p.127)

Analysis procedure: **label every gate output**, write each label as an expression of the inputs, substitute until the
output is in terms of the inputs only, then build the truth table.

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"g1","type":"OR","n":2},{"id":"n1","type":"NOT"},{"id":"g2","type":"AND","n":2},{"id":"g3","type":"XOR","n":2},{"id":"F","type":"OUT","name":"F"}],"wires":[{"from":"x.out","to":"g1.in0"},{"from":"y.out","to":"g1.in1"},{"from":"g1.out","to":"n1.in"},{"from":"n1.out","to":"g2.in0"},{"from":"z.out","to":"g2.in1"},{"from":"g2.out","to":"g3.in0"},{"from":"x.out","to":"g3.in1"},{"from":"g3.out","to":"F.in"}],"caption":"Quiz 5 Q1: F = (z(x + y)′) ⊕ x = x + y′z"}
```

T1 = x + y (OR), T2 = T1′ = (x + y)′ (NOT), T3 = zT2 = z(x + y)′ (AND), **F = T3 ⊕ x = (z(x + y)′) ⊕ x**.

| x y z | x + y | (x + y)′ | T3 = z(x + y)′ | F = T3 ⊕ x |
|---|---|---|---|---|
| 000 | 0 | 1 | 0 | 0 |
| 001 | 0 | 1 | 1 | 1 |
| 010 | 1 | 0 | 0 | 0 |
| 011 | 1 | 0 | 0 | 0 |
| 100 | 1 | 0 | 0 | 1 |
| 101 | 1 | 0 | 0 | 1 |
| 110 | 1 | 0 | 0 | 1 |
| 111 | 1 | 0 | 0 | 1 |

F = Σm(1, 4, 5, 6, 7) = **x + y′z** (when x = 1, T3 = 0 so F = 1; when x = 0, F = T3 = y′z).

### 5.3 Literal and gate count (Mano p.46)

"Each term requires a gate and each variable within the term designates an input to the gate." F = x′y′z + x′yz + xy′
needs 8 literals; x′z + xy′ needs 4. Fewer literals = fewer gate inputs = cheaper circuit.

### Check yourself
1. Draw the circuit for F = (xy)′ + z′. 2. A circuit has NAND(x, y) feeding an AND with z. Expression? Truth table?

<details><summary>Answer</summary>

1. NAND(x, y) → OR input 0; NOT(z) → OR input 1. (Or: F = (xyz)′ by DeMorgan: one 3-input NAND.)
2. F = (xy)′z = x′z + y′z = Σm(1, 3, 5): column 0 1 0 1 0 1 0 0.
</details>

---

## 6. Exam traps

1. **Timing diagram = drawn waveforms**, not a truth table. Copy the inputs, draw the output as high/low segments per
   time slot. (Writing the 0/1 sequence next to the drawing is good, but the drawing is the answer.)
2. **Ascending order**: truth-table rows run 000, 001, …, 111, top to bottom. Starting at 111 makes every row wrong
   relative to the key.
3. **0/1, never T/F.** This is digital logic, not a philosophy class.
4. **Precedence**: xy′ + z is (xy′) + z; (x + z)y′ needs the parentheses. AND binds tighter than OR.
5. **(xy)′ ≠ x′y′** and **(x + y)′ ≠ x′ + y′**. DeMorgan changes the operator.
6. **XOR vs OR**: XOR of 1, 1 is 0.
7. **Bubbles**: a small circle on a gate input or output means NOT. NAND = AND + bubble.
8. **One gate per operator** when drawing: do not merge x + z and y′ into one gate.

## 7. What the exam asks (quick reference)

| Likely question | Section | Full answer |
|---|---|---|
| truth table for an expression ("ascending order") | 3 | 2ⁿ rows 0…0 → 1…1, helper columns, output in 0/1 |
| timing diagram for an expression | 4 | input waves copied, output wave drawn slot by slot |
| draw the circuit for an expression | 5.1 | one gate per operator, labelled inputs/outputs |
| analyse a circuit (expression + table) | 5.2 | labelled intermediate outputs, final expression, table |
| simplify with Boolean algebra / complement | 1 | each step with the theorem used |
| how many rows / columns does the truth table have? | 3 | 2ⁿ rows; inputs + outputs columns |

Checklist before handing in:
- [ ] rows in ascending order, values 0/1
- [ ] timing answer is a drawing, each slot computed
- [ ] every gate output labelled when analysing a circuit
- [ ] DeMorgan applied with the operator flipped
