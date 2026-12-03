---
description: Practice questions chosen by spaced repetition, weakest topics and the 80/20 quiz-vs-old-final split
argument-hint: "[topic] [type: numbers|codes|truthtable|kmap|circuit|timing|expr|knowledge|design|sequential] [n]"
---
Run a quiz. Arguments: $ARGUMENTS (any of: a topic id, a question type, a number of questions; default 5 mixed).

1. `study next` with matching `--topic/--type/--n` flags (without a topic it already keeps ~80% quiz-style questions
   and holds stretch topics back until the quiz topics are ≥ 70%).
2. For each question, one at a time: `study show ID`, paste the full prompt and parts, state points and the time budget.
   If it has figures, `study view ID` so they see them drawn.
   - Short answers (a number, a bit pattern, Yes/No, one expression) can be typed in chat.
   - Anything to draw or fill in (circuit, K-map, truth table, timing diagram, registers, several parts): run
     `study answer ID` with Bash `run_in_background: true`. Say: "The Logic Board is open — answer each part, then
     click **Submit** (Ctrl+Enter)." When it finishes you get the answers + PNG paths.
3. Grade: `study grade ID` (auto-check verdicts), **Read every PNG** it lists (mandatory for circuits, K-maps, timing),
   `study show ID --answer`, then score 0–4 with the rubric. Show the model answer as a picture with
   `study view ID --answer`. Feedback + `study record` immediately (rules in CLAUDE.md).
4. After the set: a 3-line summary (score, what's solid, what to fix) and suggest the next activity.
