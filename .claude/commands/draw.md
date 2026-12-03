---
description: Drawing drill on the Logic Board — circuit from an expression, K-map grouping, timing diagram, truth table + logic diagram, half/full adder
argument-hint: "[circuit|kmap|timing|truthtable|adder|mix] [n]"
---
Drawing drill. Arguments: $ARGUMENTS (default 3 drawings, `mix`, biased to what the student got wrong on the quizzes:
timing diagrams, K-map groups, Σ/Π with truth tables).

Every answer here is drawn on the **Logic Board** — never ASCII art.
1. Pick the task: a bank question of the matching type (`study next --type circuit|kmap|timing|truthtable --n 1`), a
   generated one (`study gen list`: e.g. half/full adder, analyze, K-map kinds), or write one in the quiz style
   ("Draw the logic circuit for F = (z(x+y)′) ⊕ x using AND, OR, NOT"; "Draw the timing diagram of A = (x+z)y′ for
   inputs in ascending order"; "Group the 1s of F(w,x,y,z) = Σ(…) with don't-cares d(…) and write the minimal SOP").
   For your own task, write the question JSON to `scratch/` and check it with the engines first.
2. `study show ID` and paste the prompt; `study view ID` if it has figures. Then `study answer ID` with Bash
   `run_in_background: true` (or `study draw --kind circuit|kmap|timing|truthtable` for a free drawing) and tell them
   to click **Submit** when done.
3. Grade: `study grade ID`, then **Read the PNGs** (look at every wire, loop and waveform edge), `study show ID --answer`,
   score 0–4 with the rubric. Show the model drawing with `study view ID --answer`; if you need to look at it yourself,
   `study snap ID scratch/model.png --answer` and Read it.
4. Professor's format: inputs in ascending order, 0/1, AND/OR/NOT only when asked, every gate input connected, label
   the output. `study record` + weak spots per CLAUDE.md.
