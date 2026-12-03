# 08 - Stretch: MSI circuits: decoders, encoders, multiplexers, three-state, delay, adder-subtractor, converters (Mano 4.5-4.11)

> **Priority: medium. This is the extra-credit / "small part" material, but every old final has a full page of it.**
> No quiz covered these topics, so the old finals are the guide:
> - **MUX implementation**: on every final. 4x1 and 8x1, Σ and Π, with and without external gates; a full adder
>   from two 4x1 MUXes; a majority circuit from a MUX.
> - **Half-adder incrementer and decrementer** (Spring 2025 and Fall 2025, Part I/II).
> - **Propagation delay of Fig P4.16** (Spring 2025, Spring 2026).
> - **Adder-subtractor (Fig 4.13)** values of S, C, V (Spring 2025, Spring 2026).
> - **Priority encoder** with D0 highest; **decoder + OR gates**; **three-state** MUXes (Spring 2025).
> - **Code converters**: excess-3 → BCD (Spring 2026), BCD → seven-segment (Fall 2025).
>
> Learn the recipes. Each one is mechanical once the minterm list is right (file 05).

**Learning goals.** Use each recipe below without notes: MUX implementation table, decoder + OR, priority-encoder
truth table, three-state MUX, longest-path delay, adder-subtractor trace, incrementer/decrementer, code converter.

**Conventions:**

| Item | Rule |
|---|---|
| MUX selects | The **first variables of F go on the select lines**, the first variable = MSB select (S1 for 4x1, S2 for 8x1). The **last variable** goes into the data inputs (Mano 4.11 p.161). Netlist pin s0 = LSB select. |
| Decoder outputs | Output Dⱼ is minterm mⱼ of the inputs (first variable = MSB). Netlist pin a0 = LSB input. |
| Three-state | Enable = 1 → output = input; enable = 0 → **high impedance (Z)**, as if disconnected (Fig 4.29). |
| Delay | Total propagation delay = **the longest input-to-output path**: add the gate delays along each path and take the maximum. |

---

## 1. Multiplexers and function implementation (Mano 4.11, p.158-163)

A 2ⁿ x 1 MUX selects one of 2ⁿ data inputs with n select lines: 4x1: **Y = S1′S0′I0 + S1′S0I1 + S1S0′I2 + S1S0I3**
(Fig 4.25/4.26 function table: S1S0 = 00 → I0, 01 → I1, 10 → I2, 11 → I3).

### 1.1 The recipe (n + 1 variables with a 2ⁿ x 1 MUX)

1. Put the first n variables on the selects (MSB first). Each select value picks a **pair** of rows of the truth table:
   select k covers minterms 2k and 2k + 1, which differ only in the last variable (call it z).
2. For each pair, compare F with z:
   - F = 0, 0 → **0**; F = 1, 1 → **1**; F = 0, 1 → **z**; F = 1, 0 → **z′**.
3. Wire those constants / z / z′ to I0 … I(2ⁿ − 1).

### 1.2 Worked example first: Fall 2025 Part IV Q1, F(A, B, C) = Σ(1, 3, 4) with a 4x1 MUX

| AB (select) | rows | F | Iₖ |
|---|---|---|---|
| 00 | m0, m1 | 0, 1 | **C** |
| 01 | m2, m3 | 0, 1 | **C** |
| 10 | m4, m5 | 1, 0 | **C′** |
| 11 | m6, m7 | 0, 0 | **0** |

```figure
{"kind":"circuit","components":[{"id":"A","type":"IN","name":"A"},{"id":"B","type":"IN","name":"B"},{"id":"C","type":"IN","name":"C"},{"id":"nc","type":"NOT"},{"id":"k0","type":"CONST","value":0},{"id":"m","type":"MUX","size":4},{"id":"F","type":"OUT","name":"F"}],"wires":[{"from":"C.out","to":"m.i0"},{"from":"C.out","to":"m.i1"},{"from":"C.out","to":"nc.in"},{"from":"nc.out","to":"m.i2"},{"from":"k0.out","to":"m.i3"},{"from":"A.out","to":"m.s1"},{"from":"B.out","to":"m.s0"},{"from":"m.y","to":"F.in"}],"caption":"Fall 2025, 4x1 MUX: F = A′B′C + A′BC + AB′C′; data inputs I0 = C, I1 = C, I2 = C′, I3 = 0"}
```

Mano Fig 4.27: F(x, y, z) = Σ(1, 2, 6, 7) → I0 = z, I1 = z′, I2 = 0, I3 = 1.

### 1.3 Worked example: Spring 2025 extra credit, F(A, B, C, D) = Σ(1, 3, 4, 11, 12, 13, 14, 15) with an 8x1 MUX (Mano Fig 4.28)

| ABC | rows | F | Iₖ |
|---|---|---|---|
| 000 | 0, 1 | 0, 1 | D |
| 001 | 2, 3 | 0, 1 | D |
| 010 | 4, 5 | 1, 0 | D′ |
| 011 | 6, 7 | 0, 0 | 0 |
| 100 | 8, 9 | 0, 0 | 0 |
| 101 | 10, 11 | 0, 1 | D |
| 110 | 12, 13 | 1, 1 | 1 |
| 111 | 14, 15 | 1, 1 | 1 |

```figure
{"kind":"circuit","components":[{"id":"A","type":"IN","name":"A"},{"id":"B","type":"IN","name":"B"},{"id":"C","type":"IN","name":"C"},{"id":"D","type":"IN","name":"D"},{"id":"nd","type":"NOT"},{"id":"k0","type":"CONST","value":0},{"id":"k1","type":"CONST","value":1},{"id":"m","type":"MUX","size":8},{"id":"F","type":"OUT","name":"F"}],"wires":[{"from":"D.out","to":"m.i0"},{"from":"D.out","to":"m.i1"},{"from":"D.out","to":"nd.in"},{"from":"nd.out","to":"m.i2"},{"from":"k0.out","to":"m.i3"},{"from":"k0.out","to":"m.i4"},{"from":"D.out","to":"m.i5"},{"from":"k1.out","to":"m.i6"},{"from":"k1.out","to":"m.i7"},{"from":"A.out","to":"m.s2"},{"from":"B.out","to":"m.s1"},{"from":"C.out","to":"m.s0"},{"from":"m.y","to":"F.in"}],"caption":"Mano Fig 4.28: Σ(1,3,4,11,12,13,14,15), inputs D, D, D′, 0, 0, D, 1, 1"}
```

### 1.4 All the old-final MUX questions (verified with the tools' MUX table)

| final | function | MUX | I0 … I(last) |
|---|---|---|---|
| Fall 2025 Q2 | Σ(1, 3, 4, 12, 13, 14, 15) | 8x1 | D, D, D′, 0, 0, 0, 1, 1 |
| p2 Q1 | Σ(0, 1, 2, 4) | 4x1 | 1, C′, C′, 0 |
| p2 Q2 | **Π**(1, 3, 4, 5) = Σ(0, 2, 6, 7) | 4x1 | C′, C′, 0, 1 |
| p2 Q3 | Σ(0, 2, 4, 11, 13, 15) | 8x1 | D′, D′, D′, 0, 0, D, D, D |
| p2 Q4 | **Π**(1, 3, 4, 12, 13, 14, 15) = Σ(0, 2, 5, 6, 7, 8, 9, 10, 11) | 8x1 | D′, D′, D, 1, 1, 1, 0, 0 |

**Π questions:** first convert to Σ (the missing numbers, file 05), then use the recipe.

### 1.5 4x1 MUX with external gates for a 4-variable function (Spring 2025 Part IV Q2)

F(A, B, C, D) = Σ(1, 3, 4, 12, 13, 14, 15): selects A, B; each data input is a function of **C and D** (4 rows each).

| AB | rows (CD = 00, 01, 10, 11) | F | Iₖ |
|---|---|---|---|
| 00 | 0, 1, 2, 3 | 0 1 0 1 | **D** |
| 01 | 4, 5, 6, 7 | 1 0 0 0 | **C′D′** (a NOR gate) |
| 10 | 8, 9, 10, 11 | 0 0 0 0 | **0** |
| 11 | 12, 13, 14, 15 | 1 1 1 1 | **1** |

```figure
{"kind":"circuit","components":[{"id":"A","type":"IN","name":"A"},{"id":"B","type":"IN","name":"B"},{"id":"C","type":"IN","name":"C"},{"id":"D","type":"IN","name":"D"},{"id":"g","type":"NOR","n":2},{"id":"k0","type":"CONST","value":0},{"id":"k1","type":"CONST","value":1},{"id":"m","type":"MUX","size":4},{"id":"F","type":"OUT","name":"F"}],"wires":[{"from":"D.out","to":"m.i0"},{"from":"C.out","to":"g.in0"},{"from":"D.out","to":"g.in1"},{"from":"g.out","to":"m.i1"},{"from":"k0.out","to":"m.i2"},{"from":"k1.out","to":"m.i3"},{"from":"A.out","to":"m.s1"},{"from":"B.out","to":"m.s0"},{"from":"m.y","to":"F.in"}],"caption":"Spring 2025 Part IV Q2: F = A′B′D + A′BC′D′ + AB; data inputs I0 = D, I1 = C′D′, I2 = 0, I3 = 1"}
```

(If the function also contains 11, as in the extra-credit version, I2 becomes **CD**.)

### 1.6 Full adder with two 4x1 MUXes (Spring 2025 Part IV Q1, Fall 2025 Part IV Q3)

Selects x, y (same for both MUXes), data from z: **C: I = 0, z, z, 1**; **S: I = z, z′, z′, z**.

| xy | C rows (z = 0, 1) | C input | S rows | S input |
|---|---|---|---|---|
| 00 | 0, 0 | 0 | 0, 1 | z |
| 01 | 0, 1 | z | 1, 0 | z′ |
| 10 | 0, 1 | z | 1, 0 | z′ |
| 11 | 1, 1 | 1 | 0, 1 | z |

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"nz","type":"NOT"},{"id":"k0","type":"CONST","value":0},{"id":"k1","type":"CONST","value":1},{"id":"mc","type":"MUX","size":4},{"id":"ms","type":"MUX","size":4},{"id":"C","type":"OUT","name":"C"},{"id":"S","type":"OUT","name":"S"}],"wires":[{"from":"z.out","to":"nz.in"},{"from":"k0.out","to":"mc.i0"},{"from":"z.out","to":"mc.i1"},{"from":"z.out","to":"mc.i2"},{"from":"k1.out","to":"mc.i3"},{"from":"z.out","to":"ms.i0"},{"from":"nz.out","to":"ms.i1"},{"from":"nz.out","to":"ms.i2"},{"from":"z.out","to":"ms.i3"},{"from":"x.out","to":"mc.s1"},{"from":"y.out","to":"mc.s0"},{"from":"x.out","to":"ms.s1"},{"from":"y.out","to":"ms.s0"},{"from":"mc.y","to":"C.in"},{"from":"ms.y","to":"S.in"}],"caption":"Full adder with two 4x1 MUXes: C = xy + xz + yz; S = x ⊕ y ⊕ z"}
```

### 1.7 Majority circuit (Spring 2026 Q3)

4-input majority: output 1 when **more 1's than 0's**, i.e. at least three 1's: F(A, B, C, D) = **Σ(7, 11, 13, 14, 15)**
= ABC + ABD + ACD + BCD. 8x1 MUX with selects A, B, C: **I0 … I7 = 0, 0, 0, D, 0, D, D, 1**.
(Exactly two 1's is a tie, not a majority: 0.)

---

## 2. Decoders (Mano 4.9, p.150-155)

An n-to-2ⁿ decoder has one output per minterm: **Dⱼ = mⱼ**. 3-to-8 (Fig 4.18, Table 4.6): D0 = x′y′z′ … D7 = xyz.
2-to-4 with enable (Fig 4.19) uses NAND gates: **active-low** outputs and enable (E = 0 enables; the selected output
is 0). Decoders with enable work as demultiplexers.

### 2.1 Recipe: any functions = a decoder + one OR gate per function

Write each function as Σ of minterms; OR together the decoder outputs with those numbers.

**Mano Fig 4.21 (full adder):** S = Σ(1, 2, 4, 7) → OR(D1, D2, D4, D7); C = Σ(3, 5, 6, 7) → OR(D3, D5, D6, D7).

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"dec","type":"DEC","n":3},{"id":"os","type":"OR","n":4},{"id":"oc","type":"OR","n":4},{"id":"S","type":"OUT","name":"S"},{"id":"C","type":"OUT","name":"C"}],"wires":[{"from":"x.out","to":"dec.a2"},{"from":"y.out","to":"dec.a1"},{"from":"z.out","to":"dec.a0"},{"from":"dec.d1","to":"os.in0"},{"from":"dec.d2","to":"os.in1"},{"from":"dec.d4","to":"os.in2"},{"from":"dec.d7","to":"os.in3"},{"from":"dec.d3","to":"oc.in0"},{"from":"dec.d5","to":"oc.in1"},{"from":"dec.d6","to":"oc.in2"},{"from":"dec.d7","to":"oc.in3"},{"from":"os.out","to":"S.in"},{"from":"oc.out","to":"C.in"}],"caption":"Mano Fig 4.21: full adder from a 3x8 decoder: S = x ⊕ y ⊕ z; C = xy + xz + yz"}
```

### 2.2 Worked example: Spring 2025 Part IV Q3

F1 = x′yz′ + xz, F2 = xy′z′ + x′y, F3 = x′y′z′ + xy. Expand each to minterms:
- F1: x′yz′ = m2; xz = m5, m7 → **F1 = Σ(2, 5, 7)**
- F2: xy′z′ = m4; x′y = m2, m3 → **F2 = Σ(2, 3, 4)**
- F3: x′y′z′ = m0; xy = m6, m7 → **F3 = Σ(0, 6, 7)**

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"y","type":"IN","name":"y"},{"id":"z","type":"IN","name":"z"},{"id":"dec","type":"DEC","n":3},{"id":"o1","type":"OR","n":3},{"id":"o2","type":"OR","n":3},{"id":"o3","type":"OR","n":3},{"id":"F1","type":"OUT","name":"F1"},{"id":"F2","type":"OUT","name":"F2"},{"id":"F3","type":"OUT","name":"F3"}],"wires":[{"from":"x.out","to":"dec.a2"},{"from":"y.out","to":"dec.a1"},{"from":"z.out","to":"dec.a0"},{"from":"dec.d2","to":"o1.in0"},{"from":"dec.d5","to":"o1.in1"},{"from":"dec.d7","to":"o1.in2"},{"from":"dec.d2","to":"o2.in0"},{"from":"dec.d3","to":"o2.in1"},{"from":"dec.d4","to":"o2.in2"},{"from":"dec.d0","to":"o3.in0"},{"from":"dec.d6","to":"o3.in1"},{"from":"dec.d7","to":"o3.in2"},{"from":"o1.out","to":"F1.in"},{"from":"o2.out","to":"F2.in"},{"from":"o3.out","to":"F3.in"}],"caption":"Spring 2025: F1 = x′yz′ + xz; F2 = xy′z′ + x′y; F3 = x′y′z′ + xy"}
```

Tip (Mano p.155): if a function has many minterms, use a NOR gate on the **missing** minterms to get it with fewer inputs.

---

## 3. Encoders and priority encoders (Mano 4.10, p.155-158)

An encoder is the reverse of a decoder: 2ⁿ inputs, n outputs. Octal-to-binary (Table 4.7): x = D4 + D5 + D6 + D7,
y = D2 + D3 + D6 + D7, z = D1 + D3 + D5 + D7 (assumes exactly one input is 1).

**Priority encoder (Table 4.8):** if several inputs are 1, the one with the highest priority wins; **V** (valid) = 0
when no input is 1. Mano's version (D3 highest): **x = D2 + D3, y = D3 + D1D2′, V = D0 + D1 + D2 + D3** (Fig 4.22-4.23).

### 3.1 Worked example: Spring 2025 Part III Q2, D0 highest priority (D3 lowest)

Inputs in Table 4.8 order D0 D1 D2 D3 (D0 = the MSB of the K-map minterm). X = don't care.

| D0 D1 D2 D3 | x y | V |
|---|---|---|
| 0 0 0 0 | X X | 0 |
| 1 X X X | 0 0 | 1 |
| 0 1 X X | 0 1 | 1 |
| 0 0 1 X | 1 0 | 1 |
| 0 0 0 1 | 1 1 | 1 |

K-maps (with 0000 as a don't-care for x and y):
- x = 1 only in the rows "0 0 1 X" and "0 0 0 1" → **x = D0′D1′**
- y = 1 in "0 1 X X" and "0 0 0 1" → **y = D0′D1 + D0′D2′**
- **V = D0 + D1 + D2 + D3**

```figure
{"kind":"circuit","components":[{"id":"D0","type":"IN","name":"D0"},{"id":"D1","type":"IN","name":"D1"},{"id":"D2","type":"IN","name":"D2"},{"id":"D3","type":"IN","name":"D3"},{"id":"n0","type":"NOT"},{"id":"n1","type":"NOT"},{"id":"n2","type":"NOT"},{"id":"gx","type":"AND","n":2},{"id":"gy1","type":"AND","n":2},{"id":"gy2","type":"AND","n":2},{"id":"oy","type":"OR","n":2},{"id":"ov","type":"OR","n":4},{"id":"x","type":"OUT","name":"x"},{"id":"y","type":"OUT","name":"y"},{"id":"V","type":"OUT","name":"V"}],"wires":[{"from":"D0.out","to":"n0.in"},{"from":"D1.out","to":"n1.in"},{"from":"D2.out","to":"n2.in"},{"from":"n0.out","to":"gx.in0"},{"from":"n1.out","to":"gx.in1"},{"from":"n0.out","to":"gy1.in0"},{"from":"D1.out","to":"gy1.in1"},{"from":"n0.out","to":"gy2.in0"},{"from":"n2.out","to":"gy2.in1"},{"from":"gy1.out","to":"oy.in0"},{"from":"gy2.out","to":"oy.in1"},{"from":"D0.out","to":"ov.in0"},{"from":"D1.out","to":"ov.in1"},{"from":"D2.out","to":"ov.in2"},{"from":"D3.out","to":"ov.in3"},{"from":"gx.out","to":"x.in"},{"from":"oy.out","to":"y.in"},{"from":"ov.out","to":"V.in"}],"caption":"Priority encoder, D0 highest: x = D0′D1′; y = D0′D1 + D0′D2′; V = D0 + D1 + D2 + D3"}
```

---

## 4. Three-state gates (Mano 4.11, Fig 4.29-4.30, p.162-163)

### 4.1 The three states (Spring 2025 Part VI Q1)

A three-state buffer has a data input and a control (enable) input. Its output is in one of **three states: logic 0,
logic 1, and high impedance (Z)**. Enable = 1: output = input (0 or 1). Enable = 0: high impedance: "the output is
disconnected and the gate has no logic significance". This lets several gate outputs share one wire, provided only
one is enabled at a time.

### 4.2 2-to-1 MUX from 2 three-state buffers and an inverter (Fig 4.30 a)

Select S: buffer for A enabled by S′ (through the inverter), buffer for B enabled by S. Outputs tied together:
Y = A when S = 0, Y = B when S = 1.

```figure
{"kind":"circuit","components":[{"id":"A","type":"IN","name":"A"},{"id":"B","type":"IN","name":"B"},{"id":"S","type":"IN","name":"S"},{"id":"n","type":"NOT"},{"id":"t0","type":"TRI","active":"high"},{"id":"t1","type":"TRI","active":"high"},{"id":"Y","type":"OUT","name":"Y"}],"wires":[{"from":"S.out","to":"n.in"},{"from":"A.out","to":"t0.in"},{"from":"n.out","to":"t0.en"},{"from":"B.out","to":"t1.in"},{"from":"S.out","to":"t1.en"},{"from":"t0.out","to":"Y.in"},{"from":"t1.out","to":"Y.in"}],"caption":"Mano Fig 4.30(a): 2-to-1 MUX with three-state buffers: Y = AS′ + BS"}
```

### 4.3 4-to-1 MUX from 4 three-state buffers and a 2x4 decoder (Fig 4.30 b)

The decoder turns S1 S0 into exactly one enable line, so exactly one buffer drives Y at any time.

```figure
{"kind":"circuit","components":[{"id":"I0","type":"IN","name":"I0"},{"id":"I1","type":"IN","name":"I1"},{"id":"I2","type":"IN","name":"I2"},{"id":"I3","type":"IN","name":"I3"},{"id":"S1","type":"IN","name":"S1"},{"id":"S0","type":"IN","name":"S0"},{"id":"dec","type":"DEC","n":2},{"id":"t0","type":"TRI"},{"id":"t1","type":"TRI"},{"id":"t2","type":"TRI"},{"id":"t3","type":"TRI"},{"id":"Y","type":"OUT","name":"Y"}],"wires":[{"from":"S1.out","to":"dec.a1"},{"from":"S0.out","to":"dec.a0"},{"from":"I0.out","to":"t0.in"},{"from":"I1.out","to":"t1.in"},{"from":"I2.out","to":"t2.in"},{"from":"I3.out","to":"t3.in"},{"from":"dec.d0","to":"t0.en"},{"from":"dec.d1","to":"t1.en"},{"from":"dec.d2","to":"t2.en"},{"from":"dec.d3","to":"t3.en"},{"from":"t0.out","to":"Y.in"},{"from":"t1.out","to":"Y.in"},{"from":"t2.out","to":"Y.in"},{"from":"t3.out","to":"Y.in"}],"caption":"Mano Fig 4.30(b): 4-to-1 MUX from four three-state buffers and a 2x4 decoder"}
```

---

## 5. Propagation delay (Mano Fig P4.16, p.184; Spring 2025 Part III Q1, Spring 2026 Q1)

Total propagation delay = the **longest path** from any input to any output: add the delays of the gates on each
path, take the maximum. (Wires cost nothing.)

```figure
{"kind":"circuit","components":[{"id":"B0","type":"IN","name":"B0"},{"id":"A0","type":"IN","name":"A0"},{"id":"C0","type":"IN","name":"C0"},{"id":"g1","type":"NAND","n":2},{"id":"g2","type":"NOR","n":2},{"id":"n1","type":"NOT"},{"id":"g3","type":"AND","n":2},{"id":"g4","type":"AND","n":2,"invert":[1]},{"id":"n2","type":"NOT"},{"id":"g5","type":"NOR","n":2},{"id":"g6","type":"XOR","n":2},{"id":"C1","type":"OUT","name":"C1"},{"id":"S0","type":"OUT","name":"S0"}],"wires":[{"from":"B0.out","to":"g1.in0"},{"from":"A0.out","to":"g1.in1"},{"from":"B0.out","to":"g2.in0"},{"from":"A0.out","to":"g2.in1"},{"from":"C0.out","to":"n1.in"},{"from":"g1.out","to":"g3.in0"},{"from":"n1.out","to":"g3.in1"},{"from":"g1.out","to":"g4.in0"},{"from":"g2.out","to":"g4.in1"},{"from":"n1.out","to":"n2.in"},{"from":"g2.out","to":"g5.in0"},{"from":"g3.out","to":"g5.in1"},{"from":"g4.out","to":"g6.in0"},{"from":"n2.out","to":"g6.in1"},{"from":"g5.out","to":"C1.in"},{"from":"g6.out","to":"S0.in"}],"caption":"Mano Fig P4.16 (first stage of the 74283 adder): S0 = A0 ⊕ B0 ⊕ C0; C1 = A0B0 + A0C0 + B0C0. The AND g4 has a bubble on its NOR input."}
```

**Spring 2025: XOR 20 ns, inverters 5 ns, all other gates 10 ns.**

| path | delays | total |
|---|---|---|
| A0/B0 → NAND → AND (g4) → XOR → S0 | 10 + 10 + 20 | **40 ns** ← longest |
| A0/B0 → NOR → AND (g4) → XOR → S0 | 10 + 10 + 20 | 40 ns |
| C0 → NOT → NOT → XOR → S0 | 5 + 5 + 20 | 30 ns |
| A0/B0 → NAND → AND (g3) → NOR → C1 | 10 + 10 + 10 | 30 ns |
| C0 → NOT → AND (g3) → NOR → C1 | 5 + 10 + 10 | 25 ns |

**Answer: 40 ns.** (If you count the bubble on g4's input as a separate 5 ns inverter, the path through the NOR is
10 + 5 + 10 + 20 = 45 ns. Mano draws it as part of the AND gate, so 40 ns is the expected answer; say which you assumed.)

**Spring 2026: all gates 5 ns.** The longest path has 3 gates (NAND/NOR → AND → XOR) → **15 ns** (20 ns if the bubble
is counted as a gate; the NOT → NOT → XOR path is also 3 gates = 15 ns).

---

## 6. Adder-subtractor (Mano Fig 4.13, p.142-143; Spring 2025 Part III Q3, Spring 2026 Q5)

Four full adders; each Bᵢ goes through an XOR with the mode M; M is also the input carry C₀.
**M = 0: S = A + B** (B ⊕ 0 = B, C₀ = 0). **M = 1: S = A − B = A + B′ + 1** (2's complement of B).
Outputs: S₃..S₀, **C = C₄**, **V = C₃ ⊕ C₄** (overflow for signed numbers).

```figure
{"kind":"circuit","components":[{"id":"M","type":"IN","name":"M"},{"id":"A3","type":"IN","name":"A3"},{"id":"A2","type":"IN","name":"A2"},{"id":"A1","type":"IN","name":"A1"},{"id":"A0","type":"IN","name":"A0"},{"id":"B3","type":"IN","name":"B3"},{"id":"B2","type":"IN","name":"B2"},{"id":"B1","type":"IN","name":"B1"},{"id":"B0","type":"IN","name":"B0"},{"id":"x0","type":"XOR","n":2},{"id":"x1","type":"XOR","n":2},{"id":"x2","type":"XOR","n":2},{"id":"x3","type":"XOR","n":2},{"id":"f0","type":"FA"},{"id":"f1","type":"FA"},{"id":"f2","type":"FA"},{"id":"f3","type":"FA"},{"id":"xv","type":"XOR","n":2},{"id":"S0","type":"OUT","name":"S0"},{"id":"S1","type":"OUT","name":"S1"},{"id":"S2","type":"OUT","name":"S2"},{"id":"S3","type":"OUT","name":"S3"},{"id":"C","type":"OUT","name":"C"},{"id":"V","type":"OUT","name":"V"}],"wires":[{"from":"B0.out","to":"x0.in0"},{"from":"M.out","to":"x0.in1"},{"from":"B1.out","to":"x1.in0"},{"from":"M.out","to":"x1.in1"},{"from":"B2.out","to":"x2.in0"},{"from":"M.out","to":"x2.in1"},{"from":"B3.out","to":"x3.in0"},{"from":"M.out","to":"x3.in1"},{"from":"A0.out","to":"f0.a"},{"from":"x0.out","to":"f0.b"},{"from":"M.out","to":"f0.cin"},{"from":"A1.out","to":"f1.a"},{"from":"x1.out","to":"f1.b"},{"from":"f0.cout","to":"f1.cin"},{"from":"A2.out","to":"f2.a"},{"from":"x2.out","to":"f2.b"},{"from":"f1.cout","to":"f2.cin"},{"from":"A3.out","to":"f3.a"},{"from":"x3.out","to":"f3.b"},{"from":"f2.cout","to":"f3.cin"},{"from":"f2.cout","to":"xv.in0"},{"from":"f3.cout","to":"xv.in1"},{"from":"f0.s","to":"S0.in"},{"from":"f1.s","to":"S1.in"},{"from":"f2.s","to":"S2.in"},{"from":"f3.s","to":"S3.in"},{"from":"f3.cout","to":"C.in"},{"from":"xv.out","to":"V.in"}],"caption":"Mano Fig 4.13: 4-bit adder-subtractor with overflow V = C3 ⊕ C4 (M = 0 add, M = 1 subtract)"}
```

### 6.1 Worked example: M = 0, A = 0111, B = 0110 (7 + 6)

B ⊕ M = 0110, C₀ = 0. 0111 + 0110: carries C₀..C₄ = 0, 0, 1, 1, 0 → **S = 1101, C = 0, V = C₃ ⊕ C₄ = 1 ⊕ 0 = 1**
(+13 does not fit in 4-bit signed: overflow).

### 6.2 All the old-final cases (verified)

| M | A | B | B ⊕ M | S | C | V | meaning (signed) |
|---|---|---|---|---|---|---|---|
| 0 | 0111 | 0110 | 0110 | **1101** | **0** | **1** | 7 + 6 = 13 overflows |
| 0 | 0010 | 0001 | 0001 | **0011** | **0** | **0** | 2 + 1 = 3 |
| 1 | 1000 | 0101 | 1010 | **0011** | **1** | **1** | −8 − 5 = −13 overflows |
| 1 | 0000 | 0001 | 1110 | **1111** | **0** | **0** | 0 − 1 = −1 |
| 1 | 0101 | 0011 | 1100 | 0010 | 1 | 0 | 5 − 3 = 2 (C = 1: no borrow) |

(Carries for −8 − 5: C₀..C₄ = 1, 0, 0, 0, 1 → V = 0 ⊕ 1 = 1.)

---

## 7. Incrementer and decrementer from half adders (Spring 2025 Part II, Fall 2025 Part I)

### 7.1 Incrementer, three half adders ONLY

A half adder adds two bits, so feed the constant **1** into the first one and ripple the carries:
HA0(A0, 1): S0 = A0′, c0 = A0. HA1(A1, c0): S1 = A1 ⊕ A0, c1 = A1A0. HA2(A2, c1): S2 = A2 ⊕ A1A0, c2 = A2A1A0
(the carry out = overflow 111 → 000).

```figure
{"kind":"circuit","components":[{"id":"A2","type":"IN","name":"A2"},{"id":"A1","type":"IN","name":"A1"},{"id":"A0","type":"IN","name":"A0"},{"id":"one","type":"CONST","value":1},{"id":"h0","type":"HA"},{"id":"h1","type":"HA"},{"id":"h2","type":"HA"},{"id":"S0","type":"OUT","name":"S0"},{"id":"S1","type":"OUT","name":"S1"},{"id":"S2","type":"OUT","name":"S2"},{"id":"C3","type":"OUT","name":"C3"}],"wires":[{"from":"A0.out","to":"h0.a"},{"from":"one.out","to":"h0.b"},{"from":"A1.out","to":"h1.a"},{"from":"h0.c","to":"h1.b"},{"from":"A2.out","to":"h2.a"},{"from":"h1.c","to":"h2.b"},{"from":"h0.s","to":"S0.in"},{"from":"h1.s","to":"S1.in"},{"from":"h2.s","to":"S2.in"},{"from":"h2.c","to":"C3.in"}],"caption":"3-bit incrementer from three half adders: S0 = A0′; S1 = A1 ⊕ A0; S2 = A2 ⊕ A1A0; C3 = A2A1A0"}
```

| A2A1A0 | 000 | 001 | 010 | 011 | 100 | 101 | 110 | 111 |
|---|---|---|---|---|---|---|---|---|
| +1 | 001 | 010 | 011 | 100 | 101 | 110 | 111 | 000 (carry 1) |
| −1 | 111 (borrow) | 000 | 001 | 010 | 011 | 100 | 101 | 110 |

### 7.2 Decrementer, half adders + external gates

Use **A − 1 = (A′ + 1)′**: invert the inputs, increment with the same half-adder chain, invert the outputs. Result:
D0 = A0′, D1 = A1 ⊕ A0′ (bit 1 flips when there is a borrow from bit 0, i.e. A0 = 0), D2 = A2 ⊕ A1′A0′.

```figure
{"kind":"circuit","components":[{"id":"A2","type":"IN","name":"A2"},{"id":"A1","type":"IN","name":"A1"},{"id":"A0","type":"IN","name":"A0"},{"id":"one","type":"CONST","value":1},{"id":"na0","type":"NOT"},{"id":"na1","type":"NOT"},{"id":"na2","type":"NOT"},{"id":"h0","type":"HA"},{"id":"h1","type":"HA"},{"id":"h2","type":"HA"},{"id":"nd0","type":"NOT"},{"id":"nd1","type":"NOT"},{"id":"nd2","type":"NOT"},{"id":"D0","type":"OUT","name":"D0"},{"id":"D1","type":"OUT","name":"D1"},{"id":"D2","type":"OUT","name":"D2"}],"wires":[{"from":"A0.out","to":"na0.in"},{"from":"A1.out","to":"na1.in"},{"from":"A2.out","to":"na2.in"},{"from":"na0.out","to":"h0.a"},{"from":"one.out","to":"h0.b"},{"from":"na1.out","to":"h1.a"},{"from":"h0.c","to":"h1.b"},{"from":"na2.out","to":"h2.a"},{"from":"h1.c","to":"h2.b"},{"from":"h0.s","to":"nd0.in"},{"from":"h1.s","to":"nd1.in"},{"from":"h2.s","to":"nd2.in"},{"from":"nd0.out","to":"D0.in"},{"from":"nd1.out","to":"D1.in"},{"from":"nd2.out","to":"D2.in"}],"caption":"3-bit decrementer: D0 = A0′; D1 = A1 ⊕ A0′; D2 = A2 ⊕ A1′A0′"}
```

Any equivalent circuit earns credit, e.g. the borrow-chain form: borrow into bit 1 = A0′, into bit 2 = A1′A0′ (an
AND), each Dᵢ = Aᵢ ⊕ borrow.

---

## 8. Code converters (Mano 4.4 p.130-133; Problems 4.9, 4.4)

Design procedure: 4 inputs, 4 outputs, truth table for the 10 valid codes, the 6 unused codes are **don't-cares**, one
K-map per output.

### 8.1 BCD → excess-3 (Mano Fig 4.3-4.4)

Inputs ABCD (BCD), outputs wxyz = digit + 3; d(10-15):
**w = A + BC + BD, x = B′C + B′D + BC′D′, y = CD + C′D′, z = D′.**

### 8.2 Excess-3 → BCD (Spring 2026 Q4)

Inputs wxyz (excess-3 = digit + 3), outputs ABCD = digit; don't-cares d(0, 1, 2, 13, 14, 15).

| digit | excess-3 wxyz (minterm) | BCD ABCD |
|---|---|---|
| 0 | 0011 (3) | 0000 |
| 1 | 0100 (4) | 0001 |
| 2 | 0101 (5) | 0010 |
| 3 | 0110 (6) | 0011 |
| 4 | 0111 (7) | 0100 |
| 5 | 1000 (8) | 0101 |
| 6 | 1001 (9) | 0110 |
| 7 | 1010 (10) | 0111 |
| 8 | 1011 (11) | 1000 |
| 9 | 1100 (12) | 1001 |

A = Σ(11, 12) → **A = wx + wyz**; B = Σ(7, 8, 9, 10) → **B = x′y′ + x′z′ + xyz**;
C = Σ(5, 6, 9, 10) → **C = y′z + yz′**; D = Σ(4, 6, 8, 10, 12) → **D = z′** (all with d(0, 1, 2, 13, 14, 15)).

```figure
{"kind":"kmap","vars":["w","x","y","z"],"cells":{"11":"1","12":"1","0":"X","1":"X","2":"X","13":"X","14":"X","15":"X"},"groups":[[12,13,15,14],[15,11]],"show_minterm_numbers":true,"caption":"Excess-3 → BCD, output A = wx + wyz"}
```

### 8.3 BCD → seven-segment (Fall 2025 Part I Q3, Mano Problem 4.9)

Segments: a top, b upper right, c lower right, d bottom, e lower left, f upper left, g middle. Common display
(Mano's): 6 shows a c d e f g (with the top bar), 7 shows a b c, 9 shows a b c d f g.

```figure
{"kind":"sevenseg","digit":6,"caption":"Digit 6: segments a, c, d, e, f, g"}
```

| digit | ABCD | a | b | c | d | e | f | g |
|---|---|---|---|---|---|---|---|---|
| 0 | 0000 | 1 | 1 | 1 | 1 | 1 | 1 | 0 |
| 1 | 0001 | 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| 2 | 0010 | 1 | 1 | 0 | 1 | 1 | 0 | 1 |
| 3 | 0011 | 1 | 1 | 1 | 1 | 0 | 0 | 1 |
| 4 | 0100 | 0 | 1 | 1 | 0 | 0 | 1 | 1 |
| 5 | 0101 | 1 | 0 | 1 | 1 | 0 | 1 | 1 |
| 6 | 0110 | 1 | 0 | 1 | 1 | 1 | 1 | 1 |
| 7 | 0111 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| 8 | 1000 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 9 | 1001 | 1 | 1 | 1 | 1 | 0 | 1 | 1 |
| 10-15 | | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

The question says "the six invalid combinations should result in a **blank display**", so rows 10-15 are **0**, not
don't-cares. The easiest two outputs (verified minimal SOP):
- **e = Σ(0, 2, 6, 8) = B′C′D′ + A′CD′**
- **c = Σ(0, 1, 3, 4, 5, 6, 7, 8, 9) = B′C′ + A′D + A′B**

```figure
{"kind":"kmap","vars":["A","B","C","D"],"cells":{"0":"1","2":"1","6":"1","8":"1","10":"0","11":"0","12":"0","13":"0","14":"0","15":"0"},"groups":[[0,8],[2,6]],"show_minterm_numbers":true,"caption":"Segment e with a blank display for 10-15: e = B′C′D′ + A′CD′"}
```

Others (blank display): a = A′C + A′B′D′ + A′BD + AB′C′; b = A′B′ + B′C′ + A′C′D′ + A′CD;
f = A′C′D′ + A′BC′ + A′BD′ + AB′C′; g = A′B′C + A′CD′ + A′BC′ + AB′C′.
If don't-cares were allowed for 10-15 the answers shrink: e = B′D′ + CD′, c = B + C′ + D, b = B′ + C′D′ + CD,
a = A + C + BD + B′D′. Write one line saying which assumption you used.

---

## 9. Exam traps

1. **MUX selects take the first variables; the data inputs use the last variable.** A on S1 (MSB), B on S0.
2. **Π in a MUX/decoder question: convert to Σ first** (the missing numbers).
3. **Decoder output j = minterm j**, so the OR gate gets exactly the Σ list.
4. **Delay = longest path**, not the sum of all gates, and not the number of gates times a delay unless all are equal.
5. **Adder-subtractor: M is the carry in.** For subtraction the B inputs are complemented by the XORs **and** 1 is
   added through C₀. V = C₃ ⊕ C₄, C = C₄.
6. **Three-state: high impedance is a third state**, not 0. Only one buffer on a shared line may be enabled.
7. **Priority encoder: read which input has the highest priority** (D0 on the Spring 2025 final, D3 in Mano).
8. **Incrementer with "three half adders ONLY"**: the 1 is a constant input of the first half adder.
9. **Blank display ≠ don't-care.**

## 10. What the exam asks (quick reference)

| Likely question | Section | Full answer |
|---|---|---|
| implement F with a 4x1 / 8x1 MUX (Σ or Π) | 1 | implementation table (pairs, F values, Iₖ) + MUX drawing with selects labelled |
| 4x1 MUX + external gates for 4 variables | 1.5 | table with 4 rows per select, gates for Iₖ |
| full adder with two 4x1 MUXes | 1.6 | C: 0, z, z, 1; S: z, z′, z′, z |
| decoder + gates for F1, F2, F3 | 2 | Σ lists + 3x8 decoder + OR gates |
| priority encoder (truth table, K-maps) | 3 | table with X's, x, y, V |
| three states; 2x1 / 4x1 MUX from three-state buffers | 4 | 0, 1, Z; Fig 4.30 drawings |
| delay of Fig P4.16 | 5 | path table, 40 ns (Spring 2025 delays) / 15 ns (all 5 ns) |
| adder-subtractor S, C, V | 6 | B ⊕ M, carries, S, C = C₄, V = C₃ ⊕ C₄ |
| incrementer / decrementer | 7 | HA chain with a constant 1 (+ inverters) |
| code converter / seven-segment | 8 | truth table, K-maps (dc or blank), SOP, diagram |
