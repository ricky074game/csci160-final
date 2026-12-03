# 06 - Karnaugh maps: 2-, 3-, 4-variable maps, don't-cares, POS (Mano 3.1-3.5; Quizzes 5 EC and 6)

> **Priority: very high.** Quiz 6 was all K-maps:
> - **Q1**: two 4-variable maps (A, B, C, D) **with the groups already drawn**. Write the simplified expression.
>   Left: **B′D′ + CD′**. Right: **B′ + C′D′ + CD**.
> - **Q2**: reduce F(x, y, z) = Σ(1, 2, 3) and G(x, y, z) = Σ(0, 2, 3, 7) with 3-variable maps:
>   **F = x′y + x′z**, **G = x′z′ + yz**.
>
> The Quiz 5 extra credit used the full-adder maps (Mano Fig 4.7). **Known weak spot:** reading a group as single
> cells (listing xy′z, xyz, … one at a time) instead of as **one product term**. A group of 2ᵏ cells is ONE term
> with k variables removed. Section 2 drills exactly this.

**Learning goals.**
1. Draw 2-, 3- and 4-variable maps in Mano's layout, with the Gray-code labels and the minterm number of each cell.
2. Place a function (Σ list, truth table or expression) on the map.
3. **Read any group as one product term** (keep the variables that stay constant).
4. Choose groups for a minimal SOP: largest possible rectangles of 1, 2, 4, 8 cells, wraparound, fewest groups;
   essential prime implicants first.
5. Use don't-cares (X), and get a minimal POS by grouping the 0's.

**Conventions (Mano):**

| Item | Rule |
|---|---|
| 3-variable map (Fig 3.3, p.75) | rows **x = 0, 1**; columns **yz = 00, 01, 11, 10** (Gray order, not binary). |
| 4-variable map (Fig 3.8, p.80) | rows **wx (or AB) = 00, 01, 11, 10**; columns **yz (or CD) = 00, 01, 11, 10**. |
| Cell numbers | 3-var: row 0 = 0 1 3 2, row 1 = 4 5 7 6. 4-var: rows 0 1 3 2 / 4 5 7 6 / 12 13 15 14 / 8 9 11 10. |
| Adjacent | Cells that differ in one bit: neighbours, plus **wraparound** (left edge ↔ right edge, top ↔ bottom; the 4 corners form one group). |
| Group sizes | 1, 2, 4, 8, 16 cells, rectangles only. In a 4-variable map these give 4, 3, 2, 1, 0 literals (p.80). |
| Don't-care | X (Mano 3.5): may be included in a group if it helps, never has to be covered. |

---

## 1. The maps (Mano 3.2-3.3)

```figure
{"kind":"kmap","vars":["x","y","z"],"cells":{},"show_minterm_numbers":true,"caption":"3-variable map (Mano Fig 3.3): rows x, columns yz in the order 00 01 11 10. Cells: 0 1 3 2 / 4 5 7 6.","blank":true}
```

```figure
{"kind":"kmap","vars":["w","x","y","z"],"cells":{},"show_minterm_numbers":true,"caption":"4-variable map (Mano Fig 3.8): rows wx and columns yz, both 00 01 11 10. Cells: 0 1 3 2 / 4 5 7 6 / 12 13 15 14 / 8 9 11 10.","blank":true}
```

Why Gray order: neighbouring cells differ in exactly one variable, so two adjacent 1's combine:
x′yz + xyz = (x′ + x)yz = **yz**. "Any two adjacent squares in the map differ by only one variable, which is primed in
one square and unprimed in the other" (p.75).

---

## 2. Reading a group as ONE product term (Quiz 5 EC, Quiz 6 Q1)

**The procedure:** write the bit pattern of every cell in the group, one under the other. A variable that has the
**same value in every cell stays** (plain if it is 1, primed if it is 0). A variable that **changes is dropped**.

### 2.1 Worked example first: Quiz 5 extra credit (the full adder's carry C)

```figure
{"kind":"kmap","vars":["x","y","z"],"cells":{"3":"1","5":"1","6":"1","7":"1"},"groups":[[3,7],[5,7],[6,7]],"show_minterm_numbers":true,"caption":"Quiz 5 EC, map 2 (Mano Fig 4.7 carry): C = yz + xz + xy"}
```

| group | cells (x y z) | constant | term |
|---|---|---|---|
| {m3, m7} | 011, 111 | y = 1, z = 1 (x changes) | **yz** |
| {m5, m7} | 101, 111 | x = 1, z = 1 (y changes) | **xz** |
| {m6, m7} | 110, 111 | x = 1, y = 1 (z changes) | **xy** |

**C = xy + xz + yz.** Three groups = three terms of two literals each. (Writing the four cells "xy′z, xyz, xyz′, x′yz"
lists minterms, which is the canonical form, not the grouped answer.)

The other map (sum S, 1's at m1, m2, m4, m7) has **no two adjacent 1's**: every 1 is its own group of one cell, so
nothing simplifies: S = x′y′z + x′yz′ + xy′z′ + xyz (= x ⊕ y ⊕ z). A checkerboard pattern means XOR.

```figure
{"kind":"kmap","vars":["x","y","z"],"cells":{"1":"1","2":"1","4":"1","7":"1"},"groups":[[1],[2],[4],[7]],"show_minterm_numbers":true,"caption":"Quiz 5 EC, map 1 (sum): S = x′y′z + x′yz′ + xy′z′ + xyz, no adjacent 1's"}
```

### 2.2 Worked example: Quiz 6 Q1, left map

```figure
{"kind":"kmap","vars":["A","B","C","D"],"cells":{"0":"1","2":"1","6":"1","8":"1","10":"X","11":"X","12":"X","13":"X","14":"X","15":"X"},"groups":[[0,2,8,10],[2,6,14,10]],"show_minterm_numbers":true,"caption":"Quiz 6 Q1 left: F = B′D′ + CD′"}
```

| group | cells (A B C D) | constant | term |
|---|---|---|---|
| four corners {0, 2, 8, 10} | 0000, 0010, 1000, 1010 | B = 0, D = 0 | **B′D′** |
| column CD = 10 {2, 6, 14, 10} | 0010, 0110, 1110, 1010 | C = 1, D = 0 | **CD′** |

**F = B′D′ + CD′.** (A group of 4 in a 4-variable map → 2 literals.)

### 2.3 Worked example: Quiz 6 Q1, right map

```figure
{"kind":"kmap","vars":["A","B","C","D"],"cells":{"0":"1","1":"1","2":"1","3":"1","4":"1","7":"1","8":"1","9":"1","10":"X","11":"X","12":"X","13":"X","14":"X","15":"X"},"groups":[[0,1,3,2,8,9,11,10],[0,4,12,8],[3,7,15,11]],"show_minterm_numbers":true,"caption":"Quiz 6 Q1 right: F = B′ + C′D′ + CD"}
```

| group | cells | constant | term |
|---|---|---|---|
| rows AB = 00 and 10 (8 cells) | 0000 … 0010, 1000 … 1010 | B = 0 | **B′** |
| column CD = 00 {0, 4, 12, 8} | 0000, 0100, 1100, 1000 | C = 0, D = 0 | **C′D′** |
| column CD = 11 {3, 7, 15, 11} | 0011, 0111, 1111, 1011 | C = 1, D = 1 | **CD** |

**F = B′ + C′D′ + CD.** (8 cells → 1 literal.)

### 2.4 Drill: read these groups (cover the right column)

| map variables | group | term |
|---|---|---|
| x, y, z | {0, 1} | x′y′ |
| x, y, z | {0, 2} (wraparound row 0) | x′z′ |
| x, y, z | {4, 6} | xz′ |
| x, y, z | {1, 3, 5, 7} | z |
| x, y, z | {0, 4, 2, 6} (both edge columns) | z′ |
| x, y, z | {2, 3, 6, 7} | y |
| A, B, C, D | {5, 7, 13, 15} | BD |
| A, B, C, D | {0, 1, 4, 5} | A′C′ |
| A, B, C, D | {8, 9, 10, 11} | AB′ |
| A, B, C, D | {1, 9} | B′C′D |
| A, B, C, D | {0, 2, 4, 6} | A′D′ |

Literal count check: in an n-variable map, a group of 2ᵏ cells gives a term with **n − k** literals.

---

## 3. Minimising with a map (Mano 3.2-3.3)

### 3.1 Worked example first: Quiz 6 Q2, F(x, y, z) = Σ(1, 2, 3)

1. Put a 1 in cells 1, 2, 3 (row x = 0: columns 01, 11, 10).
2. Group: {1, 3} (adjacent) and {3, 2} (adjacent). Cell 3 may be used twice. {1, 2} are **not** adjacent (01 vs 10).
3. Read: {1, 3} = 001, 011 → x = 0, z = 1 → **x′z**; {3, 2} = 011, 010 → x = 0, y = 1 → **x′y**.

```figure
{"kind":"kmap","vars":["x","y","z"],"cells":{"1":"1","2":"1","3":"1"},"groups":[[1,3],[3,2]],"show_minterm_numbers":true,"caption":"Quiz 6 Q2: F = x′z + x′y"}
```

**F = x′y + x′z** (= x′(y + z)).

### 3.2 Quiz 6 Q2, G(x, y, z) = Σ(0, 2, 3, 7)

Groups: {0, 2} (wraparound in row 0: 000, 010 → x′z′) and {3, 7} (011, 111 → yz). Cell 2 is covered already.

```figure
{"kind":"kmap","vars":["x","y","z"],"cells":{"0":"1","2":"1","3":"1","7":"1"},"groups":[[0,2],[3,7]],"show_minterm_numbers":true,"caption":"Quiz 6 Q2: G = x′z′ + yz"}
```

**G = x′z′ + yz.** (Grouping {2, 3} as x′y as well would add a redundant third term.)

### 3.3 Mano's 3-variable examples (verified)

| function | groups | minimal SOP |
|---|---|---|
| Ex 3.1: Σ(2, 3, 4, 5) | {2, 3}, {4, 5} | x′y + xy′ |
| Ex 3.2: Σ(3, 4, 6, 7) | {3, 7}, {4, 6} (wraparound) | yz + xz′ |
| Σ(0, 2, 4, 5, 6) | {0, 2, 4, 6}, {4, 5} | z′ + xy′ |
| Σ(0, 1, 2, 3, 6, 7) | {0, 1, 2, 3}, {2, 3, 6, 7} | x′ + y |
| Σ(0, 1, 5, 7) | {0, 1}, {5, 7} | x′y′ + xz |
| Σ(1, 3, 4, 6) | {1, 3}, {4, 6} | x′z + xz′ |
| Σ(1, 2, 5, 6) | {1, 5}, {2, 6} | y′z + yz′ |
| Quiz 4 A = Σ(1, 4, 5) | {1, 5}, {4, 5} | y′z + xy′ |
| Quiz 5 F = Σ(1, 4, 5, 6, 7) | {4, 5, 6, 7}, {1, 5} | x + y′z |

```figure
{"kind":"kmap","vars":["x","y","z"],"cells":{"3":"1","4":"1","6":"1","7":"1"},"groups":[[3,7],[4,6]],"show_minterm_numbers":true,"caption":"Mano Example 3.2: F = yz + xz′ (cells 4 and 6 are adjacent through the edge)"}
```

### 3.4 4-variable examples (Mano 3.3)

**Example 3.5:** F(w, x, y, z) = Σ(0, 1, 2, 4, 5, 6, 8, 9, 12, 13, 14) = **y′ + w′z′ + xz′**.

```figure
{"kind":"kmap","vars":["w","x","y","z"],"cells":{"0":"1","1":"1","2":"1","4":"1","5":"1","6":"1","8":"1","9":"1","12":"1","13":"1","14":"1"},"groups":[[0,1,4,5,12,13,8,9],[0,2,4,6],[4,6,12,14]],"show_minterm_numbers":true,"caption":"Mano Example 3.5: F = y′ + w′z′ + xz′"}
```

**Example 3.6:** F = A′B′C′ + B′CD′ + A′BCD′ + AB′C′ = Σ(0, 1, 2, 6, 8, 9, 10) = **B′D′ + B′C′ + A′CD′**.

```figure
{"kind":"kmap","vars":["A","B","C","D"],"cells":{"0":"1","1":"1","2":"1","6":"1","8":"1","9":"1","10":"1"},"groups":[[0,2,8,10],[0,1,8,9],[2,6]],"show_minterm_numbers":true,"caption":"Mano Example 3.6: F = B′D′ + B′C′ + A′CD′"}
```

More (verified): Σ(0, 2, 5, 7, 8, 10, 13, 15) = **B′D′ + BD** (corners + centre square).

### 3.5 Prime implicants (Mano p.82-84)

- A **prime implicant** is a group that cannot be made any bigger.
- An **essential** prime implicant covers some 1 that no other prime implicant covers. Take all essentials first,
  then cover the remaining 1's with as few extra prime implicants as possible.
- Mano Fig 3.11, F = Σ(0, 2, 3, 5, 7, 8, 9, 10, 11, 13, 15): essentials BD and B′D′; then CD or B′C, and AD or AB′:
  F = BD + B′D′ + CD + AD (four equally minimal answers).
- More than one minimal answer is fine: any is correct if it has the same number of terms and literals.

### Check yourself
1. Minimise F(x, y, z) = Σ(0, 1, 2, 4, 6). 2. Minimise F(A, B, C, D) = Σ(0, 1, 4, 5, 10, 14) with d(8, 12).
3. What term is the group {12, 13, 14, 15}? {1, 3, 9, 11}?

<details><summary>Answer</summary>

1. {0, 2, 4, 6} = z′; {0, 1} = x′y′ → **F = z′ + x′y′**.
2. {0, 1, 4, 5} = A′C′; {8, 12, 10, 14} uses the don't-cares 8, 12 → AD′ → **F = A′C′ + AD′**.
3. 1100-1111: A = 1, B = 1 → **AB**. 0001, 0011, 1001, 1011: B = 0, D = 1 → **B′D**.
</details>

---

## 4. Don't-care conditions (Mano 3.5, p.88-89)

Combinations that never occur (e.g. 1010-1111 in BCD) are marked **X**. Treat each X as 1 if it makes a group larger,
otherwise as 0. Never group only X's.

**Mano Example 3.8:** F(w, x, y, z) = Σ(1, 3, 7, 11, 15), d(0, 2, 5).
Groups: {3, 7, 11, 15} = **yz**, plus either {0, 1, 2, 3} = **w′x′** (using X0, X2) or {1, 3, 5, 7} = **w′z** (using X5).
F = yz + w′x′ = Σ(0, 1, 2, 3, 7, 11, 15) or F = yz + w′z = Σ(1, 3, 5, 7, 11, 15). Both are correct; they differ
only in the don't-care cells.

```figure
{"kind":"kmap","vars":["w","x","y","z"],"cells":{"1":"1","3":"1","7":"1","11":"1","15":"1","0":"X","2":"X","5":"X"},"groups":[[3,7,15,11],[0,1,3,2]],"show_minterm_numbers":true,"caption":"Mano Example 3.8: F = yz + w′x′"}
```

Variant (verified): F(A, B, C, D) = Σ(0, 3, 4, 7, 8, 12), d(2, 6, 10, 14) → groups {0, 4, 12, 8, 2, 6, 14, 10} = D′
(both edge columns) and {2, 3, 6, 7} = A′C → **F = D′ + A′C**.

---

## 5. Product of sums by grouping the 0's (Mano 3.4, p.84-88)

1. Group the **0's** (not the 1's) as if they were 1's → a minimal SOP for **F′**.
2. Complement with DeMorgan → minimal POS for F.

**Example 3.7:** F(A, B, C, D) = Σ(0, 1, 2, 5, 8, 9, 10). 0's grouped: F′ = AB + CD + BD′ →
**F = (A′ + B′)(C′ + D′)(B′ + D)**. SOP for comparison: F = B′D′ + B′C′ + A′C′D.

Quiz 6 functions in POS (verified): G = Σ(0, 2, 3, 7): 0's at 1, 4, 5, 6 → G′ = xz′ + y′z → **G = (x′ + z)(y + z′)**.
F = Σ(1, 2, 3): 0's at 0, 4, 5, 6, 7 → F′ = x + y′z′ → **F = x′(y + z)**.

---

## 6. Exam traps

1. **One group = one product term.** Never list the cells of a group one by one (that is the canonical form).
2. **Column order 00 01 11 10.** Writing 00 01 10 11 puts 2 and 3 in the wrong places and every group breaks.
3. **Wraparound**: the left and right edges touch, the top and bottom touch, the four corners are one group of 4.
4. **Groups are 1, 2, 4, 8, 16 cells and rectangular.** Three cells or an L-shape are not groups.
5. **Make each group as large as possible**, then use as few groups as possible. Overlap is allowed.
6. **Keep the constant variables, drop the changing ones**: 1 → plain, 0 → primed.
7. **Don't-cares are optional**; do not add a group that only covers X's.
8. **Read the variable names off the given map** (A, B, C, D on Quiz 6, w, x, y, z in Mano). The first variable is
   the row MSB.
9. **POS**: group the 0's, get F′, then complement (the term B′D′ in F′ becomes (B + D) in F).

## 7. What the exam asks (quick reference)

| Likely question | Section | Full answer |
|---|---|---|
| maps with groups drawn → expression | 2 | one product term per group, OR-ed |
| reduce Σ(…) with a 3- or 4-variable map | 3 | labelled map, 1's placed, groups circled, expression |
| reduce with don't-cares | 4 | X's used only where they enlarge a group |
| minimal POS | 5 | 0's grouped → F′ → DeMorgan |
| "write the minterms that have been grouped" (Quiz 5 EC) | 2.1 | the cell numbers per group and the term of each group |

Checklist:
- [ ] Map labels in Gray order, cell numbers correct
- [ ] Every 1 covered, every group a power of 2 and rectangular
- [ ] Each group read as one term (count: n − k literals)
- [ ] No redundant group (each group covers at least one 1 no other group covers)
