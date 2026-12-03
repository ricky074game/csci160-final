---
description: Start a study session — sync progress, show the dashboard, plan the session
argument-hint: "[minutes available]"
---
Start a study session following the "Session protocol" in CLAUDE.md:

1. If `study status` says the student is not set up yet, run `/setup` instead (tell them why in one line).
2. Sync progress with a pull from GitHub (git-guard `git` tool if available, else Bash; skip if there is no remote).
3. `study session start --minutes <minutes>`; if focus mode is enabled on this machine, `study focus start --minutes
   <minutes + 10>` (one line on what it blocks). Then `study status`.
4. Time available: $ARGUMENTS (if empty, ask once, briefly — and meanwhile assume 60 minutes).
5. Short briefing (3–5 lines): time left until the final, overall readiness and the **quiz-topic readiness** (that is
   ~80% of the final), weakest 2–3 quiz topics, due reviews, open weak spots (the Gradescope ones first), mocks taken,
   and a concrete plan following the CLAUDE.md study plan for today's date — e.g. "10 min learn maxterms vs minterms →
   Logic Board: full-adder Σ/Π → 4 generated K-maps → 2 due reviews". Stretch topics (msi, sequential) only if the
   quiz topics are ≥ 70%. Follow the learner profile.
6. Begin the first activity immediately.
