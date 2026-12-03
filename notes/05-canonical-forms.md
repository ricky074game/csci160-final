# 05 - Canonical forms: minterms, maxterms, Σ and Π (Mano 2.6-2.7; Quiz 5)

> **Priority: highest. This is the most-missed quiz topic, and it will be on the final.** Quiz 5 Q2-Q5 gave
> the full-adder truth table and asked: C as a product of maxterms, C as a sum of minterms, S as a product of maxterms,
> S as a sum of minterms. Your answers had **one consistent mix-up**:
> 1. Σ was built from the **0-rows** and Π from the **1-rows** (backwards).
> 2. In minterms, the variables whose bit is **1** were primed (backwards).
> 3. Maxterms were written as **AND products** (xy′z′) instead of **OR sums** (x + y′ + z′).
> 4. Σ was written as "A(…)".
>
> Learn the one rule in section 1 and drill sections 3-4 until it is automatic. Every K-map (file 06) and every
> MUX/decoder implementation (file 08) starts from a correct minterm list.

**Learning goals.**
1. Write the minterm **mⱼ** and the maxterm **Mⱼ** for any row j, with correct priming.
2. Read a truth table as **F = Σm(1-rows)** and as **F = ΠM(0-rows)**, in short form and written out.
3. Convert between Σ and Π (swap the symbol, list the missing numbers), and get F′.
4. Expand a non-canonical expression into Σ or Π (Mano Examples 2.4-2.5).
5. Tell canonical forms from standard SOP/POS.

**Conventions (Mano 2.6):**

| Item | Rule |
|---|---|
| Variable order | The first variable is the **MSB**: in F(x, y, z), row j = xyz in binary (row 5 = 101 → x = 1, y = 0, z = 1). |
| Symbols | **Σ** (capital sigma) = "sum of"; **Π** (capital pi) = "product of". Write F(x, y, z) = Σm(1, 2, 4, 7) or Σ(1, 2, 4, 7). If you cannot draw a Σ, write "Sum m(…)". Never "A(…)". |
| Lowercase m / capital M | mⱼ = minterm j (AND term). Mⱼ = maxterm j (OR term). Mano Table 2.3 p.51. |
| Prime | x′ = NOT x. |

---

## 1. The one rule (Mano p.51-52, Table 2.3)

| | **minterm mⱼ** | **maxterm Mⱼ** |
|---|---|---|
| comes from rows where | **F = 1** | **F = 0** |
| operator inside the term | **AND** (product): x′yz | **OR** (sum): (x + y′ + z′) |
| variable **plain** when its bit is | **1** | **0** |
| variable **primed** when its bit is | **0** | **1** |
| the term equals | **1 at row j only** | **0 at row j only** |
| the function is | **F = Σm(…)** = OR of minterms (sum of products) | **F = ΠM(…)** = AND of maxterms (product of sums) |

Memory hook: **m**interm **m**akes a 1; **M**axterm **M**akes a 0 (it is the one row where the OR term fails).
**Self-test for any term you write:** plug its own row in. A minterm must evaluate to 1 (x′yz at 011: 1·1·1 = 1 ✔).
A maxterm must evaluate to 0 ((x + y′ + z′) at 011: 0 + 0 + 0 = 0 ✔). If the check fails, your primes are backwards.

Mano: "each maxterm is the complement of its corresponding minterm, and vice versa": **Mⱼ = mⱼ′**. m3 = x′yz,
M3 = (x′yz)′ = x + y′ + z′ (DeMorgan).

```figure
{"kind":"table","header":["x y z","row j","minterm mⱼ (F = 1 rows)","maxterm Mⱼ (F = 0 rows)"],"rows":[["0 0 0","0","m0 = x′y′z′","M0 = x + y + z"],["0 0 1","1","m1 = x′y′z","M1 = x + y + z′"],["0 1 0","2","m2 = x′yz′","M2 = x + y′ + z"],["0 1 1","3","m3 = x′yz","M3 = x + y′ + z′"],["1 0 0","4","m4 = xy′z′","M4 = x′ + y + z"],["1 0 1","5","m5 = xy′z","M5 = x′ + y + z′"],["1 1 0","6","m6 = xyz′","M6 = x′ + y′ + z"],["1 1 1","7","m7 = xyz","M7 = x′ + y′ + z′"]],"caption":"Mano Table 2.3 (p.51). Minterm: prime the 0 bits, AND. Maxterm: prime the 1 bits, OR."}
```

---

## 2. Worked example first: Quiz 5 Q2-Q5, the full adder's C and S

The quiz gave the full-adder truth table (Mano Table 4.4 p.135):

```figure
{"kind":"truthtable","inputs":["x","y","z"],"outputs":["C","S"],"rows":[["0","0","0","0","0"],["0","0","1","0","1"],["0","1","0","0","1"],["0","1","1","1","0"],["1","0","0","0","1"],["1","0","1","1","0"],["1","1","0","1","0"],["1","1","1","1","1"]],"caption":"Full adder (Mano Table 4.4): C = xy + xz + yz; S = x ⊕ y ⊕ z"}
```

**Step 1: circle the rows.** C = 1 at rows **3, 5, 6, 7**; C = 0 at rows **0, 1, 2, 4**.
S = 1 at rows **1, 2, 4, 7**; S = 0 at rows **0, 3, 5, 6**. (Each list together covers 0-7 exactly once.)

**Q3. C as a sum of minterms** (1-rows, AND terms, prime the 0 bits):

C(x, y, z) = **Σm(3, 5, 6, 7)** = m3 + m5 + m6 + m7 = **x′yz + xy′z + xyz′ + xyz**

| row | bits | minterm |
|---|---|---|
| 3 | 0 1 1 | x′yz |
| 5 | 1 0 1 | xy′z |
| 6 | 1 1 0 | xyz′ |
| 7 | 1 1 1 | xyz |

**Q2. C as a product of maxterms** (0-rows, OR terms, prime the 1 bits):

C(x, y, z) = **ΠM(0, 1, 2, 4)** = M0 · M1 · M2 · M4 = **(x + y + z)(x + y + z′)(x + y′ + z)(x′ + y + z)**

| row | bits | maxterm |
|---|---|---|
| 0 | 0 0 0 | x + y + z |
| 1 | 0 0 1 | x + y + z′ |
| 2 | 0 1 0 | x + y′ + z |
| 4 | 1 0 0 | x′ + y + z |

**Q5. S as a sum of minterms:** S = **Σm(1, 2, 4, 7)** = **x′y′z + x′yz′ + xy′z′ + xyz**.

**Q4. S as a product of maxterms:** S = **ΠM(0, 3, 5, 6)** = **(x + y + z)(x + y′ + z′)(x′ + y + z′)(x′ + y′ + z)**.

### 2.1 Side by side: what went wrong on Quiz 5 and the fix

| question | your answer | why it is wrong | correct |
|---|---|---|---|
| C, Π | Π(3,5,6,7) as products xy′z′ … | used the **1-rows**; maxterms must be **OR sums** | ΠM(0,1,2,4) = (x+y+z)(x+y+z′)(x+y′+z)(x′+y+z) |
| C, Σ | "A"(0,1,2,4) as xyz, xyz′ … | used the **0-rows**; primed the **1 bits** | Σm(3,5,6,7) = x′yz + xy′z + xyz′ + xyz |
| S, Π | Π(1,2,4,7) as products | 1-rows; products | ΠM(0,3,5,6) = (x+y+z)(x+y′+z′)(x′+y+z′)(x′+y′+z) |
| S, Σ | "A"(0,3,5,6) | 0-rows; priming inverted | Σm(1,2,4,7) = x′y′z + x′yz′ + xy′z′ + xyz |

Quick sanity checks that would have caught every one of these:
- Σ goes with the rows where **F is 1**: "sum of minterms" lists the places the function is ON.
- The Σ list and the Π list must be **complementary** (together 0-7, no overlap).
- Plug a row into its own term (section 1 self-test).

---

## 3. Drill set: the same procedure, different functions (all verified)

Do each one on paper before opening the answer.

**D1. Quiz 4's A = (x + z)y′** (truth-table column 0 1 0 0 1 1 0 0).
<details><summary>Answer</summary>

1-rows 1, 4, 5 → A = Σm(1, 4, 5) = x′y′z + xy′z′ + xy′z.
0-rows 0, 2, 3, 6, 7 → A = ΠM(0, 2, 3, 6, 7) = (x + y + z)(x + y′ + z)(x + y′ + z′)(x′ + y′ + z)(x′ + y′ + z′).
</details>

**D2. Quiz 5 Q1's F = (z(x + y)′) ⊕ x** (column 0 1 0 0 1 1 1 1).
<details><summary>Answer</summary>

F = Σm(1, 4, 5, 6, 7) = x′y′z + xy′z′ + xy′z + xyz′ + xyz.
F = ΠM(0, 2, 3) = (x + y + z)(x + y′ + z)(x + y′ + z′).
</details>

**D3. F = xy + x′z** (Mano Example 2.5).
<details><summary>Answer</summary>

Column 0 1 0 1 0 0 1 1 → F = Σm(1, 3, 6, 7) = x′y′z + x′yz + xyz′ + xyz.
F = ΠM(0, 2, 4, 5) = (x + y + z)(x + y′ + z)(x′ + y + z)(x′ + y + z′).
</details>

**D4. Write m6 and M6. Write m2 and M2 for F(A, B, C, D) (4 variables).**
<details><summary>Answer</summary>

m6 = xyz′ (110: prime the 0). M6 = x′ + y′ + z (110: prime the 1's).
4 variables, row 2 = 0010: m2 = A′B′CD′, M2 = A + B + C′ + D.
</details>

**D5. F(A, B, C, D) = Σm(0, 5, 10, 15). Write it out, and give the Π form (short).**
<details><summary>Answer</summary>

F = A′B′C′D′ + A′BC′D + AB′CD′ + ABCD. F = ΠM(1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14).
</details>

**D6. The XNOR, F(x, y) = (x ⊕ y)′.**
<details><summary>Answer</summary>

Column 1 0 0 1 → F = Σm(0, 3) = x′y′ + xy = ΠM(1, 2) = (x + y′)(x′ + y).
</details>

---

## 4. Converting between forms (Mano p.53-56)

### 4.1 Σ ↔ Π: "interchange the symbols Σ and Π and list those numbers missing from the original form" (p.55)

F(x, y, z) = Σm(1, 3, 6, 7) = ΠM(0, 2, 4, 5). Works because the 0-rows are exactly the rows that are not 1-rows.

### 4.2 The complement F′ (p.52-53)

F′ is 1 where F is 0, so **F′ = Σm(the 0-rows of F)**. Mano's example: f₁ = x′y′z + xy′z′ + xyz = m1 + m4 + m7, so
f₁′ = m0 + m2 + m3 + m5 + m6. By DeMorgan, F = (F′)′ = ΠM(0, 2, 3, 5, 6). For the full adder: C′ = Σm(0, 1, 2, 4).

### 4.3 Expression → Σ (Mano Example 2.4, p.53): F = A + B′C

Fill in the missing variables with (v + v′) = 1:
- A = A(B + B′)(C + C′) = ABC + ABC′ + AB′C + AB′C′
- B′C = B′C(A + A′) = AB′C + A′B′C

Combine and remove duplicates: F = A′B′C + AB′C′ + AB′C + ABC′ + ABC = m1 + m4 + m5 + m6 + m7 = **Σ(1, 4, 5, 6, 7)**.
Faster: build the truth table directly (A = 1 in rows 4-7, B′C = 1 in rows 1, 5). Same answer.

### 4.4 Expression → Π (Mano Example 2.5, p.54): F = xy + x′z

Distribute OR over AND: xy + x′z = (xy + x′)(xy + z) = (x + x′)(y + x′)(x + z)(y + z) = (x′ + y)(x + z)(y + z).
Add the missing variable as vv′ in each OR term:
- x′ + y = x′ + y + zz′ = (x′ + y + z)(x′ + y + z′) = M4 M5
- x + z = x + z + yy′ = (x + y + z)(x + y′ + z) = M0 M2
- y + z = y + z + xx′ = (x + y + z)(x′ + y + z) = M0 M4

F = **ΠM(0, 2, 4, 5)** (duplicates once).

### 4.5 Standard (non-canonical) forms (Mano 2.6 p.56-57)

- **SOP** (sum of products): F₁ = y′ + xy + x′yz′. Terms may have fewer literals. Two-level AND-OR circuit.
- **POS** (product of sums): F₂ = x(y′ + z)(x′ + y + z′). Two-level OR-AND circuit.
- **Canonical** = every term has **every** variable (minterms / maxterms). Quizzes that say "sum of minterms" or
  "product of maxterms" want the canonical form; "simplified SOP" wants the K-map result (file 06).
- Nonstandard: F₃ = AB + C(D + E) (neither); expand to AB + CD + CE.

### Check yourself
1. F(x, y, z) = ΠM(1, 3, 4, 5). Give Σ form and F′ as Σ.
2. Truth table F = 1 0 1 0 1 1 0 0 (rows 000 → 111). Σ and Π, written out.
3. Expand F = y′ + xz to Σ.
4. Which is a maxterm of F(x, y, z): (a) x′yz (b) x + y′ (c) x′ + y + z′?

<details><summary>Answer</summary>

1. F = Σm(0, 2, 6, 7); F′ = Σm(1, 3, 4, 5).
2. 1-rows 0, 2, 4, 5: F = Σm(0, 2, 4, 5) = x′y′z′ + x′yz′ + xy′z′ + xy′z.
   0-rows 1, 3, 6, 7: F = ΠM(1, 3, 6, 7) = (x + y + z′)(x + y′ + z′)(x′ + y′ + z)(x′ + y′ + z′).
3. y′ = rows 0, 1, 4, 5; xz = rows 5, 7 → Σm(0, 1, 4, 5, 7).
4. (c) = M5 (row 101: the 1 bits x and z are primed). (a) is a minterm (m3); (b) is missing z (not canonical).
</details>

---

## 5. Exam traps

1. **Σ = the 1-rows, Π = the 0-rows.** Never the other way round. The two lists are complementary.
2. **Minterm: prime the 0 bits.** Row 4 = 100 → xy′z′. **Maxterm: prime the 1 bits.** Row 4 → x′ + y + z.
3. **A maxterm is an OR term in parentheses**, and the maxterms are ANDed: (x + y + z)(x + y′ + z). A product like
   xy′z′ is a minterm, never a maxterm.
4. **The first variable is the MSB.** F(A, B, C, D) row 5 = 0101 = A′BC′D. If the question writes F(z, y, x), z is the MSB.
5. **Write the symbol properly**: Σm(…) and ΠM(…). "A(…)" is not a symbol.
6. **Every variable appears in every canonical term** (once, primed or not). x′y in a "sum of minterms" is wrong.
7. **Plug the row into the term**: minterm → 1, maxterm → 0. Ten seconds, catches every priming slip.
8. **Give both forms when asked** "as a sum of minterms" *and* "as a product of maxterms": short list plus written-out
   terms. Write the short list first, so a slip in the long form still shows the method.

## 6. What the exam asks (quick reference)

| Likely question | Section | Full answer |
|---|---|---|
| "Express F as a sum of minterms" (from a table, a circuit or an expression) | 2, 4.3 | Σm(1-rows) = written-out minterms |
| "Express F as a product of maxterms" | 2, 4.4 | ΠM(0-rows) = written-out maxterms |
| convert Σ ↔ Π, give F′ | 4.1-4.2 | swap symbol + missing numbers |
| mⱼ / Mⱼ for a given j | 1 | prime 0's (m) / prime 1's (M) |
| canonical vs standard | 4.5 | every variable in every term vs not |

Checklist:
- [ ] Circled the 1-rows and the 0-rows separately; the lists cover all rows once
- [ ] Σ ← 1-rows (AND terms); Π ← 0-rows (OR terms in parentheses)
- [ ] Each term checked by plugging in its own row
- [ ] Wrote Σm / ΠM, variable order as given in F(…)
