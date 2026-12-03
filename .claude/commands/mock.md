---
description: Take a full timed mock final on the Logic Board and get it graded
argument-hint: "[mock id, e.g. mock-1]"
---
Mock final: $ARGUMENTS (default: the first mock from `study mock list` not yet taken).

1. `study mock list` (points, minutes). `study sheet <id>` with Bash `run_in_background: true` — it opens the mock on the
   Logic Board (one question per page, every part, countdown). Tell the student: they have N minutes from now (state the
   clock time it ends), and click **Submit** when finished — you'll get their answers automatically. Closing the window
   pauses; `study sheet <id> --resume answers/<file>.json` continues. Note the start time.
2. Do not help, hint or grade during the exam. If they ask, reply only "exam conditions". If they ask for time, compute it.
3. When they submit: the command prints every answer and the PNG paths. Run `study grade <mock-id> --file <the answers
   file>` (auto-check verdicts for every part of every question), **Read every PNG**, `study mock show <id> --answers`,
   and grade every question strictly against its rubric with partial credit in exam points. Re-run the engines for anything
   computable. Present a table: question · topic · points earned/possible · what lost points. Then the total, the split
   quiz-style vs old-final/extra, a predicted grade, and the 3 highest-value fixes.
4. `study mock record <id> --scores <qid>=<pts>,... --minutes <used>`. Log real misconceptions with `study weak add`.
5. Offer to go over the lost points one by one, showing the model answers with `study view <qid> --answer`.
