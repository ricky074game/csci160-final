# 09 - Stretch: sequential circuits: latches, flip-flops, clock edges, state diagrams (Mano 5.1-5.5)

> **Priority: low-medium (extra credit + one short-answer page).** Only the Spring 2025 final reaches Chapter 5:
> - **Part V** (18 pts, short answers): combinational vs sequential; latch vs flip-flop; **draw one clock pulse and
>   label the positive and negative edges**; how many flip-flops for a code of the 26 letters (**5**).
> - **Extra credit**: follow the input sequence 010110111011110 through a state diagram (Mano Fig 5.16) from state 00
>   and give the states and outputs.
>
> This guide is "enough for the extra credit": definitions you can write in two sentences, the three flip-flop tables,
> one timing picture, and the state-diagram walk.

**Learning goals.**
1. Explain combinational vs sequential and latch vs flip-flop in two sentences each.
2. Draw a clock pulse with the positive (rising) and negative (falling) edges labelled.
3. Know the SR latch, D latch, and the D, JK, T flip-flop characteristic tables and equations.
4. Follow an input sequence through a Mealy state diagram (labels input/output) and list states and outputs.
5. Count flip-flops: ⌈log₂(number of states or codes)⌉.

---

## 1. Combinational vs sequential (Mano 5.1-5.2, p.190-192)

**Worked answer (Spring 2025 Part V Q1):** A **combinational** circuit's outputs depend **only on the present inputs**
(no memory: gates only). A **sequential** circuit contains **storage elements** (latches/flip-flops), so its outputs
depend on the present inputs **and the present state**, i.e. on the past sequence of inputs.

Mano: "the outputs of a sequential circuit are a function not only of the inputs, but also of the present state of the
storage elements. The next state of the storage elements is also a function of external inputs and the present state."
**Synchronous** sequential circuits change state only at discrete instants set by a **clock**; asynchronous ones can
change whenever the inputs change. Clocked synchronous circuits use flip-flops.

---

## 2. Latches (Mano 5.3, p.193-196)

A latch stores one bit and is **level-sensitive**: while its enable (control) is active, the output follows the inputs.

**SR latch (two cross-coupled NOR gates, Fig 5.3):**

| S | R | Q (next) | |
|---|---|---|---|
| 0 | 0 | Q (no change) | hold |
| 0 | 1 | 0 | reset |
| 1 | 0 | 1 | set |
| 1 | 1 | (Q = Q′ = 0) | **forbidden / undefined** |

The NAND version (S′R′ latch, Fig 5.4) is active-low: 0 on S′ sets, 0 on R′ resets, 00 is forbidden, 11 holds.

**D latch (Fig 5.6):** the SR latch with control En and R = S′, so the forbidden state cannot happen.
**En = 1: Q = D (transparent). En = 0: Q holds** its last value.

```figure
{"kind":"circuit","components":[{"id":"D","type":"IN","name":"D"},{"id":"En","type":"IN","name":"En"},{"id":"l","type":"DLATCH"},{"id":"Q","type":"OUT","name":"Q"},{"id":"Qn","type":"OUT","name":"Q′"}],"wires":[{"from":"D.out","to":"l.d"},{"from":"En.out","to":"l.en"},{"from":"l.q","to":"Q.in"},{"from":"l.qn","to":"Qn.in"}],"caption":"D latch (Mano Fig 5.6): transparent while En = 1"}
```

---

## 3. Flip-flops and clock edges (Mano 5.4, p.196-203)

### 3.1 Latch vs flip-flop (Spring 2025 Part V Q2)

**Worked answer:** A **latch** is **level-triggered**: it responds to its inputs during the whole time the enable/clock
is at its active level (it is transparent). A **flip-flop** is **edge-triggered**: it samples its input and changes
state only at a clock **transition** (the positive or the negative edge), and ignores the input the rest of the time.
Mano: latches are not suitable for clocked feedback circuits because the output could change again and again while the
clock stays high; flip-flops change once per clock cycle.

### 3.2 One clock pulse with its edges (Spring 2025 Part V Q3; Mano Fig 5.8, p.197)

```figure
{"kind":"timing","signals":[{"name":"Clock","wave":"0110","clock":true}],"labels":["low (0)","↑ positive edge (0 → 1)","high (1)","↓ negative edge (1 → 0)"],"caption":"One clock pulse: the positive (rising) edge is the 0 → 1 transition, the negative (falling) edge is the 1 → 0 transition"}
```

Hand drawing:

```
            positive edge      negative edge
                 ↓                  ↓
                 +------------------+
                 |                  |
   ______________|                  |______________
       0                1                  0
```

A **positive-edge-triggered** flip-flop acts on the 0 → 1 transition; a **negative-edge-triggered** one on the
1 → 0 transition (drawn with a bubble at the clock input).

### 3.3 Latch vs flip-flop in a timing diagram (same D and clock)

```figure
{"kind":"timing","signals":[{"name":"Clock / En","wave":"0011001100110011","clock":true},{"name":"D","wave":"0001100001101100"},{"name":"Q (D latch)","wave":"0001110000100000"},{"name":"Q (positive-edge D flip-flop)","wave":"0000000000111100"}],"labels":["1","2","3","4","5","6","7","8","9","10","11","12","13","14","15","16"],"caption":"The latch follows D whenever the clock is high; the flip-flop copies D only at the rising edges (slots 3, 7, 11, 15)"}
```

### 3.4 Characteristic tables and equations (Table 5.1 p.202, equations p.203)

**D flip-flop:** Q(t + 1) = **D**

| D | Q(t + 1) | |
|---|---|---|
| 0 | 0 | reset |
| 1 | 1 | set |

**JK flip-flop:** Q(t + 1) = **JQ′ + K′Q**

| J | K | Q(t + 1) | |
|---|---|---|---|
| 0 | 0 | Q(t) | no change |
| 0 | 1 | 0 | reset |
| 1 | 0 | 1 | set |
| 1 | 1 | Q′(t) | complement (toggle) |

**T flip-flop:** Q(t + 1) = **T ⊕ Q = TQ′ + T′Q**

| T | Q(t + 1) | |
|---|---|---|
| 0 | Q(t) | no change |
| 1 | Q′(t) | complement |

```figure
{"kind":"circuit","components":[{"id":"D","type":"IN","name":"D"},{"id":"J","type":"IN","name":"J"},{"id":"K","type":"IN","name":"K"},{"id":"T","type":"IN","name":"T"},{"id":"clk","type":"IN","name":"Clk"},{"id":"fd","type":"DFF","edge":"pos"},{"id":"fj","type":"JKFF","edge":"pos"},{"id":"ft","type":"TFF","edge":"pos"},{"id":"q1","type":"OUT","name":"QD"},{"id":"q2","type":"OUT","name":"QJK"},{"id":"q3","type":"OUT","name":"QT"}],"wires":[{"from":"D.out","to":"fd.d"},{"from":"clk.out","to":"fd.clk"},{"from":"J.out","to":"fj.j"},{"from":"K.out","to":"fj.k"},{"from":"clk.out","to":"fj.clk"},{"from":"T.out","to":"ft.t"},{"from":"clk.out","to":"ft.clk"},{"from":"fd.q","to":"q1.in"},{"from":"fj.q","to":"q2.in"},{"from":"ft.q","to":"q3.in"}],"caption":"Positive-edge-triggered D, JK and T flip-flops (the triangle at the clock input marks edge triggering)"}
```

A JK flip-flop with J = K = T is a T flip-flop. A D flip-flop with D = Q′ toggles on every clock edge.

---

## 4. How many flip-flops? (Spring 2025 Part V Q4)

A flip-flop stores one bit, so N distinct codes or states need **⌈log₂ N⌉ flip-flops** (same rule as file 03 section 5).
26 letters: 2⁴ = 16 < 26 ≤ 32 = 2⁵ → **5 flip-flops**. A 4-state machine: 2. A 10-state counter: 4.

---

## 5. State diagrams (Mano 5.5, p.204-216)

### 5.1 Reading a Mealy state diagram

Each circle is a **state** (the flip-flop values, e.g. AB = 01). Each arrow is a transition taken **at the clock edge**,
labelled **input/output** (Mealy machine: the output depends on the present state and the present input).
In a **Moore** machine the output is written inside the state circle instead (output depends on the state only).

Mano Fig 5.15/5.16 (the Spring 2025 extra-credit circuit): two D flip-flops A, B, input x, output y:
A(t + 1) = Ax + Bx, B(t + 1) = A′x, y = (A + B)x′. It **detects a 0 after a run of 1's**: "the circuit outputs 1 when
the input changes to 0 after being 1" (p.209).

```figure
{"kind":"statediagram","states":[{"id":"00"},{"id":"01"},{"id":"11"},{"id":"10"}],"transitions":[{"from":"00","to":"00","label":"0/0"},{"from":"00","to":"01","label":"1/0"},{"from":"01","to":"00","label":"0/1"},{"from":"01","to":"11","label":"1/0"},{"from":"11","to":"00","label":"0/1"},{"from":"11","to":"10","label":"1/0"},{"from":"10","to":"10","label":"1/0"},{"from":"10","to":"00","label":"0/1"}],"initial":"00","caption":"Mano Fig 5.16 (Spring 2025 extra credit): labels are input/output"}
```

State table (Mano Table 5.2/5.3):

| present AB | next (x = 0) | next (x = 1) | y (x = 0) | y (x = 1) |
|---|---|---|---|---|
| 00 | 00 | 01 | 0 | 0 |
| 01 | 00 | 11 | 1 | 0 |
| 10 | 00 | 10 | 1 | 0 |
| 11 | 00 | 10 | 1 | 0 |

### 5.2 Worked example: Spring 2025 extra credit, input 010110111011110 from state 00

Rule per step: in the **present state**, find the arrow whose input matches; write its **output**; move to its
**next state**. One input bit per clock edge.

| step | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| present state | 00 | 00 | 01 | 00 | 01 | 11 | 00 | 01 | 11 | 10 | 00 | 01 | 11 | 10 | 10 |
| input x | 0 | 1 | 0 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 0 |
| output y | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| next state | 00 | 01 | 00 | 01 | 11 | 00 | 01 | 11 | 10 | 00 | 01 | 11 | 10 | 10 | 00 |

**State sequence:** 00 → 00 → 01 → 00 → 01 → 11 → 00 → 01 → 11 → 10 → 00 → 01 → 11 → 10 → 10 → 00.
**Output sequence:** **001001000100001** (a 1 exactly where a 0 follows one or more 1's).

### 5.3 Variant: input 1101001110 from 00 (verified)

States: 00 → 01 → 11 → 00 → 01 → 00 → 00 → 01 → 11 → 10 → 00. Outputs: **0010100001**.

### 5.4 Analysis procedure, in one line each (Mano 5.5)

1. Write the flip-flop input equations (here DA = Ax + Bx, DB = A′x) and the output equation (y = (A + B)x′).
2. For a D flip-flop the next state equals D: A(t + 1) = DA, B(t + 1) = DB.
3. Build the state table: every present state × every input → next state and output.
4. Draw the state diagram from the table.

```figure
{"kind":"circuit","components":[{"id":"x","type":"IN","name":"x"},{"id":"clk","type":"IN","name":"clk"},{"id":"ga","type":"AND","n":2},{"id":"gb","type":"AND","n":2},{"id":"gda","type":"OR","n":2},{"id":"A","type":"DFF","edge":"pos"},{"id":"gdb","type":"AND","n":2},{"id":"B","type":"DFF","edge":"pos"},{"id":"nx","type":"NOT"},{"id":"gor","type":"OR","n":2},{"id":"gy","type":"AND","n":2},{"id":"y","type":"OUT","name":"y"}],"wires":[{"from":"x.out","to":"ga.in0"},{"from":"A.q","to":"ga.in1"},{"from":"x.out","to":"gb.in0"},{"from":"B.q","to":"gb.in1"},{"from":"ga.out","to":"gda.in0"},{"from":"gb.out","to":"gda.in1"},{"from":"gda.out","to":"A.d"},{"from":"clk.out","to":"A.clk"},{"from":"A.qn","to":"gdb.in0"},{"from":"x.out","to":"gdb.in1"},{"from":"gdb.out","to":"B.d"},{"from":"clk.out","to":"B.clk"},{"from":"x.out","to":"nx.in"},{"from":"A.q","to":"gor.in0"},{"from":"B.q","to":"gor.in1"},{"from":"gor.out","to":"gy.in0"},{"from":"nx.out","to":"gy.in1"},{"from":"gy.out","to":"y.in"}],"caption":"Mano Fig 5.15: DA = Ax + Bx, DB = A′x, output y = (A + B)x′"}
```

### Check yourself
1. JK flip-flop, Q = 1, J = 1, K = 1. Next Q? 2. T flip-flop, Q = 0, T = 1, three clock edges. Q after each?
3. From state 11 of Fig 5.16, input 0. Output and next state? 4. How many flip-flops for 100 states?

<details><summary>Answer</summary>

1. Complement → **0**. 2. 1, 0, 1. 3. Output **1**, next state **00**. 4. 2⁶ = 64 < 100 ≤ 128 → **7**.
</details>

---

## 6. Exam traps

1. **Latch = level, flip-flop = edge.** Say both halves of the comparison.
2. **Label the edges on the drawing**: positive = rising (0 → 1), negative = falling (1 → 0).
3. **Mealy labels are input/output**: "1/0" means input 1, output 0. Read the output from the arrow you take, not from
   the state you arrive in.
4. **The output sequence has one bit per input bit**; the state list has one more entry (the start state).
5. **SR = 11 is forbidden** in the NOR latch; JK = 11 toggles (that is the improvement of the JK).
6. **Flip-flop count rounds up**: 26 → 5, not 4.7.

## 7. What the exam asks (quick reference)

| Likely question | Section | Full answer |
|---|---|---|
| combinational vs sequential | 1 | present inputs only vs inputs + stored state (memory) |
| latch vs flip-flop | 3.1 | level-sensitive / transparent vs edge-triggered |
| draw a clock pulse, label the edges | 3.2 | square pulse, rising = positive edge, falling = negative edge |
| flip-flops for N codes | 4 | ⌈log₂ N⌉ |
| state transitions + output sequence | 5.2 | table of present state, input, output, next state; final sequences |
| characteristic tables / equations | 3.4 | D: Q⁺ = D; JK: JQ′ + K′Q; T: T ⊕ Q |
