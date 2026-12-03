---
description: Learn a topic interactively from its study guide, with check questions and pictures
argument-hint: "<topic: numbers|signed|codes|boolean|canonical|kmaps|adders|msi|sequential> [subtopic]"
---
Teach topic: $ARGUMENTS (if empty, pick the weakest quiz topic from `study status`; stretch topics msi/sequential only
when the quiz topics are ≥ 70% or the student asks).

- Open the topic's notes (`study topics` lists them) in the study browser with its figures drawn:
  `study notes <topic> [--find "heading"]`. Read the related quiz PDFs/text in `material/quizzes`, `material/text/`, the
  page images in `material/pages/` when layout matters, and the textbook chapter `material/textbook/chN.txt` (if present).
  Follow the learner profile.
- Teach in small chunks (one concept at a time, ≤ ~25 lines, starting from a concrete example, Mano notation). Every
  picture goes on screen, never ASCII art: K-maps, truth tables, circuits, timing diagrams, registers via the notes
  figures, `study view <ID|figure.json>`, or an engine with `--show` (`study bool kmap "Σ(...)" --vars x,y,z --show`,
  `study circ build "(z(x+y)')^x" --show`). After each chunk ask 1–2 quick check questions and wait for the answer.
  Correct misconceptions immediately and log real ones with `study weak add`.
- Emphasise exactly what the quizzes ask and how they are graded (the "Professor's conventions" in CLAUDE.md): 0/1 not
  T/F, ascending input order, Σ = 1-rows / Π = 0-rows, 2's complement for negatives, draw the timing diagram.
- Anything to draw (circuit, K-map grouping, timing diagram, truth table) is answered on the **Logic Board**:
  `study answer ID` with Bash `run_in_background: true`; then `study grade ID` and Read the PNGs.
- Finish with 2–3 bank questions (`study next --topic <topic> --n 3 --mode new`) or generated ones (`study gen KIND`),
  graded and recorded per CLAUDE.md, then `study studied <topic>`.
