---
description: Generated, auto-graded practice from the engines — conversions, signed arithmetic, codes, K-maps, canonical forms, circuits, timing
argument-hint: "[kind|topic|mix] [n]"
---
Generated practice. Arguments: $ARGUMENTS (default: 5 problems, `mix` = the student's weakest quiz topics per
`study status`; a topic id picks kinds from that topic; a kind from `study gen list` repeats that kind).

For each problem:
1. `study gen list` once to see the kinds and their topics. Generate: `study gen <KIND>` (prints the problem and its id
   `gen:KIND:SEED`, never the answer). Paste the problem exactly. Prefer quiz-style kinds; stretch kinds (msi, sequential)
   only when the quiz topics are ≥ 70%.
2. The student answers: one-line answers in chat; anything with a table, register boxes, a K-map, a circuit or a
   timing diagram on the Logic Board — `study answer gen:KIND:SEED` with Bash `run_in_background: true`.
3. Check: `study grade gen:KIND:SEED` for board answers (Read the PNGs it lists), or compare chat answers with
   `study solve gen:KIND:SEED` (the engines are exact — never hand-check what an engine can verify; for your own
   variations use `study num ...`, `study code ...`, `study bool ...`, `study circ ...`). Walk through the exact step
   they missed, with a picture (`study view gen:KIND:SEED --answer`).
4. Score 0–4 (4 = all parts right; one slip = 3; method right but several slips = 2; wrong method = 1) and
   `study record gen:KIND:SEED <score> --note "..."` (the topic is inferred from the kind).
End with the score and the most common mistake; log a weak spot if a mistake repeated.
