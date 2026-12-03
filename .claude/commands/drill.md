---
description: Drill weak spots (incl. the Gradescope quiz mistakes) and questions you previously got wrong
argument-hint: "[n]"
---
Weak-spot drill. Arguments: $ARGUMENTS (default 6 questions).

1. `study weak list` and `study next --mode due --n 20` to see what's open. The Gradescope-seeded weak spots (Σ/Π swap,
   missing timing diagrams, signed-magnitude instead of 2's complement, ascending order / 0-1 format, K-map groups read as
   single cells) come first — they cost real quiz points.
2. For each open weak spot: re-explain the concept in ≤ 8 lines (a different way than last time, per the learner
   profile, with a picture via `study view` / `study notes`), then test it with a question that targets it (a due bank
   question, a generated problem `study gen KIND`, or a fresh one in the quiz style). Drawings go on the Logic Board
   (`study answer ID`, run in background). Resolve the weak spot (`study weak resolve N`) only after two correct answers
   on it across this and earlier sessions.
3. Then work through due reviews lowest box first. Grade and record everything per CLAUDE.md.
