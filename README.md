# CSCI 160 Final — Claude Code study coach

A [Claude Code](https://claude.com/claude-code)–powered exam coach for **CSCI 16000 Computer Architecture 1 (Hunter
College, Fall 2026)**, **final exam: Tuesday Dec 15, 2026, 11:30 AM–1:30 PM** (per Hunter's final exam schedule — change
it with `study setup exam` if your section's date differs). Textbook: Mano & Ciletti, *Digital Design*, 5th ed.

Claude reads `CLAUDE.md` and becomes your tutor. It teaches from the study guides, quizzes you, grades you the way the
lecturer does, generates unlimited auto-graded problems, and tracks your progress in `progress/progress.json`.

About **80% of the final comes from the quizzes** (number systems, signed numbers and 2's-complement arithmetic, codes,
ASCII + parity, truth tables, logic and timing diagrams, minterms/maxterms, K-maps, half/full adders); the rest is extra
credit from the old finals (MUX, decoders, encoders, three-state buffers, flip-flops). The study plan, the question
picker, the mocks and the readiness score all follow that 80/20 split.

## The Logic Board

Most points on this exam are drawn: circuits, K-maps, truth tables, timing diagrams, register boxes. So answers aren't
typed into a chat box — Claude opens the **Logic Board**, a drawing-and-answering window:

- the question and its figures on top, one workspace per part below, a countdown, **Submit** (Ctrl+Enter);
- a gate palette (AND/OR/NOT/NAND/NOR/XOR, half/full adders, MUX, decoders…) with wires you drag, live simulation
  (turn it off in exam mode), K-maps you fill and group with loops, truth tables, timing diagrams you click into shape,
  register bit boxes, free pen strokes;
- when you submit, Claude gets your answer as data **and** as pictures (it looks at exactly what you drew), the
  auto-checker reports per-part PASS/FAIL, and Claude grades with the rubric;
- model answers and every figure Claude explains are shown drawn on the same board — never ASCII art.

Mocks open on the board too: one question per page, every part, the full countdown.

## Get started (5 minutes)

```bash
git clone https://github.com/ricky074game/csci160-final.git
cd csci160-final
claude
/setup
```

`/setup` asks your name, how much time you have, what you find hard and how you learn best, then:
- imports **your** course files — the quiz PDFs, old finals and lecture notes posted as Brightspace announcement
  attachments (point it at the PDFs, a folder or a zip); it sorts them, extracts the text and renders the pages so
  Claude can look at the diagrams,
- optionally extracts chapters 1–5 from your copy of the textbook PDF (stays on your machine),
- confirms the exam date,
- installs the locked-down **study browser** (it also hosts the Logic Board window),
- sets up **focus mode** if you want it (closes browsers, chat, social, games and streaming apps during a session; you
  pick the categories and which apps to keep),
- optionally creates **your own private GitHub repo** for your progress, so it syncs between computers. This
  template becomes `upstream`, so you can still pull new questions later.

Requirements: Python 3.8+ (no packages needed for the engines and the tracker), Claude Code, poppler (`pdftotext`,
`pdftoppm`) to import PDFs. Optional: `gh` (GitHub CLI); PyQt6 + PyQt6-WebEngine (installed into `.venv` by
`/setup`) for the study browser window — without it the Logic Board opens in your normal web browser.

## Daily use

```
/start 60        sync, dashboard, plan a 60-minute session
...
/save            log the session and push your progress
```

| Command | What it does |
|---|---|
| `/setup [name]` | First-time setup (above) |
| `/start [min]` | Sync, dashboard, plan for the session |
| `/learn <topic>` | Interactive lesson with pictures and check questions |
| `/quiz [topic] [type] [n]` | Spaced-repetition practice (default 5 mixed, ~80% quiz-style) |
| `/practice [kind\|topic] [n]` | Unlimited generated, auto-graded problems: conversions, signed sums, codes, Σ/Π, K-maps, adders, circuits… |
| `/draw [circuit\|kmap\|timing\|truthtable\|adder] [n]` | Drawing drill on the Logic Board |
| `/drill` | Your weak spots + questions you got wrong |
| `/mock [mock-1]` | Full timed mock final on the board, graded |
| `/cram` | Night-before / exam-morning rapid review |
| `/status` | Dashboard + what to do next |
| `/save` | End session, commit + push progress |

Topics: `numbers` `signed` `codes` `boolean` `canonical` `kmaps` `adders` (quiz topics), `msi` `sequential` (stretch).

You can also just talk to it: "explain maxterms again", "give me a harder K-map", "I have 20 minutes".

## The engines (usable without Claude)

Every answer Claude checks comes from exact engines that follow Mano's definitions (no hand-waving):

```bash
python tools/study.py num conv 156.25 --from 10 --to 2         # base conversion, with the work
python tools/study.py num encode -62 --bits 8                  # signed-magnitude / 1's / 2's complement
python tools/study.py num add 1011 1001 --bits 4 --signed      # 4-bit 2's-complement sum + overflow
python tools/study.py code ascii BYTE --parity even            # ASCII with the parity bit in the MSB
python tools/study.py bool table "(x+z)y'"                     # truth table
python tools/study.py bool min "Σ(0,2,3,7)" --vars x,y,z       # minimal SOP via K-map
python tools/study.py circ build "(z(x+y)')^x" --show          # expression -> circuit (picture)
python tools/study.py gen list                                 # every problem generator
python tools/study.py gen add4                                 # a new problem;  study solve <id> for the solution
python tools/study.py notes kmaps                              # a study guide with its figures drawn
```

## Layout

```
CLAUDE.md                tutor instructions (the "brain")
docs/ARCHITECTURE.md     the contract: topics, question schema, figures, answer kinds, board CLI
.claude/commands/        slash commands (/setup /start /learn /quiz /practice /draw /drill /mock /cram /status /save)
tools/study.py           tracker + CLI front door ("study ...")
tools/numsys.py, boolalg.py, circuits.py, seqlogic.py   engines (number systems/codes, Boolean algebra/K-maps,
                         circuit simulation, sequential logic);  tools/grade.py  auto-checker
tools/board.py, tools/board/   the Logic Board (plain HTML/JS, works offline)
tools/studysetup.py      what /setup runs;  tools/focus.py  focus mode;  tools/studybrowser*.py  study browser
notes/                   study guides (00-cheatsheet.md = exam-morning sheet)
bank/                    question bank: prompts, parts, model answers, auto-check specs, rubrics
mocks/                   full mock finals
progress/progress.json   your progress (created on first use; synced through YOUR repo)
answers/                 your board answers (JSON + PNG pictures)
material/                the lecturer's files + your graded quizzes, imported by /setup (not in this repo)
```

The course files, graded quizzes and the textbook are not included in this repo for copyright reasons. Everyone imports
their own. This is an unofficial study aid and is not affiliated with Hunter College or the lecturer.
