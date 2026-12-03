---
description: First-time setup — asks your name, imports the course PDFs + textbook, sets the exam date, installs the study browser / Logic Board window, focus mode, your own progress repo
argument-hint: "[your name]"
---
Set this study system up for a new student, end to end. Be friendly and quick; do every step yourself and only ask
what you can't find out. Run commands from the repo root (`python` on Windows, `python3` on Linux/macOS — check once).

1. **Check the machine:** `study setup check`. Fix what you can as you go (below). If Python < 3.8, stop and say so.
   PDF tools: `pdftotext` + `pdftoppm` (poppler) are needed to import the course PDFs — if missing, give the one-line
   install for their OS (Ubuntu `sudo apt install poppler-utils`, macOS `brew install poppler`, Windows
   `winget install oschwartz10612.Poppler`; ask them to run sudo commands themselves with `! ...`).
2. **Ask about them** (one AskUserQuestion round, or plain questions if that tool isn't available). Name: $ARGUMENTS
   (if given, don't ask again). Ask:
   - their **name** (what to call them),
   - **hours per day** they can study until the final,
   - **how the quizzes went / what they find hardest** (number systems, signed 2's complement, codes/ASCII/parity,
     truth tables + timing diagrams, minterms/maxterms, K-maps, adders),
   - **how they learn best** (examples first, pictures, short chunks, lots of practice problems...),
   - whether they want **focus mode** (closes browsers/chat/social/games/streaming during sessions) — and which
     categories, and any app they need to keep open.
   Then: `study setup name "<name>" --hours <h>`, record each learning preference as a learner note
   (`study style add "..." --kind works|avoid|pace|pref`) and each self-reported weakness as a weak spot
   (`study weak add "..." --topic <topic>`). Focus: `study focus config on|off`, `study focus config categories a,b,...`,
   `study focus config allow "<app>"` / `add "<app>"` as they asked (`study focus config show` to confirm).
3. **Exam date:** `study status` shows the final (default: Tuesday Dec 15 2026, 11:30 AM–1:30 PM, regular lecture room,
   from Hunter's Fall 2026 final exam schedule). Ask them to confirm; if the lecturer moved it, set it:
   `study setup exam "YYYY-MM-DD HH:MM" --minutes 120 [--room "..."]`.
4. **Course files:** this course posts its files as **Brightspace announcement attachments** (quiz PDFs, old finals,
   lecture-notes PDFs). Ask where they saved them (a folder, loose PDFs, or zips; also look in this repo folder and
   `~/Downloads` for `*quiz*.pdf`, `*final*.pdf`, `*notes*.pdf`, `*.zip`). Run
   `study setup material <folder|pdf|zip> [...]` — it sorts them into `material/quizzes`, `finals`, `notes` (and graded
   Gradescope page photos into `material/gradescope`), extracts text to `material/text/` and renders page PNGs to
   `material/pages/` (local only) so you can look at the diagrams. Never search the whole disk; if they don't know,
   ask them to drop the files into this folder.
   **Graded quizzes:** if `material/gradescope/mistakes.json` exists (a summary of their graded quiz mistakes), run
   `study setup import-gradescope` — it seeds the weak spots. Otherwise, if they have their graded quizzes from
   Gradescope, ask for photos/PDFs (import them as above), look at them, and add the real mistakes as weak spots.
5. **Textbook (optional but best):** ask for the path to Mano & Ciletti, *Digital Design* (5th ed.) PDF.
   `study setup textbook "<path>"` copies it to `material/textbook/DigitalDesign5e.pdf` (git-ignored) and extracts
   chapters 1–5 to `material/textbook/ch1.txt` … `ch5.txt`. Without it, teaching uses the notes + quizzes.
6. **Study browser + Logic Board window:** `study setup browser` (creates `.venv` and installs PyQt6 WebEngine +
   markdown; may take a few minutes — run with a long timeout). Linux may need `sudo apt install python3-venv` first.
   Without it, the Logic Board opens in their normal web browser (fine, but focus mode would close that browser — say
   so). Then `study setup allowlist` (the browser's allow list from the links in the notes/material).
   Quick test: `study gen list`, then `study view` of a generated problem, so they see the board once.
7. **Their own progress repo** (so progress syncs between computers): `study setup repo-info` explains it. If `gh` is
   installed and logged in, offer to create a **private** repo for them. If the current `origin` remote is the shared
   template (`ricky074game/csci160-final`), rename it to `upstream` first (so they can pull new questions later), then
   `gh repo create <their-user>/csci160-final-study --private --source . --remote origin --push`.
   Use the git-guard `git` tool if available; every mutating git command needs their OK, and if one is denied, stop
   and ask. If they decline or have no gh, skip — progress still saves locally.
8. Finish: `study setup check` and `study status`, then a 5-line summary: what's set up, what's missing (and whether it
   matters), and how to use it — `/start [minutes]` to begin a session, `/save` to end one, `/practice` for unlimited
   auto-graded problems, `/draw` for circuits/K-maps/timing diagrams on the Logic Board. Offer to start the first session.
