# CSCI 160 Final study system: architecture and shared contracts

This file is the contract every part of the system is built against. If you change a schema, update this file.

Course: **CSCI 16000 Computer Architecture 1, Hunter College, Fall 2026** (lecturer: Melissa Lynch).
Textbook: **Mano & Ciletti, *Digital Design*, 5th ed.** (Pearson 2012). Local copy (never committed):
`material/textbook/DigitalDesign5e.pdf` (565 pages; extract text with `pdftotext -f A -l B -layout`).

**What the final looks like (the lecturer, Dec 3 2026):** about **80% of the final comes from the quizzes** (Quizzes
1–8, the blank PDFs in `material/quizzes/`, the graded copies on Gradescope). The rest is extra credit or a SMALL part,
drawn from the old finals in `material/finals/`. Old finals go much further (MUX implementation, decoders, priority
encoders, three-state buffers, flip-flops, state diagrams) than what was taught. So quiz-style questions get about 80% of the
practice and the mocks, and old-final topics are "stretch / extra credit".

Quiz topics (from `material/quizzes/*.pdf` and `material/text/quizzes_*.txt`):
- Q1 (blank copy not posted; see Gradescope): number systems, base conversion (Mano 1.1–1.6).
- Q2: one 8-bit register read as two BCD digits / unsigned / signed-2's-complement / signed-magnitude; fill a register with −(62)₁₀ in 2's complement.
- Q3: ASCII + parity bit in MSB (even/odd) for a 4-letter string; ranges of unsigned/signed n-bit registers; minimum bits for a code of k items; **timing diagram** for a small gate circuit (inputs in ascending order).
- Q4: 4-bit signed-2's-complement addition with overflow yes/no; truth table + **logic diagram (AND/OR/NOT only)** for a function such as A(x,y,z) = (x+z)y′; extra credit: timing diagram.
- Q5: **draw the logic circuit** for an expression such as (z(x+y)′) ⊕ x; express C and S (full-adder truth table) as a product of maxterms / sum of minterms; extra credit: list the minterms grouped in given K-maps.
- Q6: write the simplified expression from **given grouped K-maps (4-variable, with X don't-cares)**; reduce F = Σ(1,2,3), G = Σ(0,2,3,7) with 3-variable K-maps.
- Q7: truth tables + circuit diagrams for a **half adder and a full adder** (Mano 4.5).
- Q8 (Dec 8 2026): participation only ("what topics are you working on"), no content. So the quiz material is Q1–Q7.

## Repo layout

```
CLAUDE.md                tutor brain (how Claude teaches, grades, tracks)
README.md                public-facing intro
docs/ARCHITECTURE.md     this file
.claude/commands/*.md    slash commands (/setup /start /learn /quiz /drill /draw /mock /cram /status /save)
tools/study.py           tracker + CLI front door ("study ..."); dispatches to everything below
tools/numsys.py          number systems, complements, signed numbers, codes (BCD, excess-3, Gray, ASCII, parity), 2's-comp arithmetic
tools/boolalg.py         Boolean expression parser, truth tables, minterms/maxterms, Quine-McCluskey, K-map layout + group checks, expr -> netlist
tools/circuits.py        netlist simulator (gates + MSI blocks + tri-state), constraints, propagation delay, standard circuit builders
tools/seqlogic.py        latches/flip-flops, characteristic/excitation tables, state diagrams/tables, input-sequence simulation
tools/grade.py           auto-checker: answers/<ID>.json vs a question's "check" specs -> per-part verdicts
tools/board.py           Logic Board launcher: local HTTP server + window; answer / sheet / view / snap / draw
tools/board/             Logic Board web app (index.html, board.js, render.js, board.css): editors + read-only figure renderer
tools/focus.py, studybrowser.py, browser_common.py, winplace.py, pagestyle.py, focus_config.json, allowlist.json   (ported from csci335)
tools/studysetup.py      what /setup runs
tools/export_public.py   writes the public template
notes/*.md               study guides (can embed ```figure fenced JSON blocks, rendered by render.js)
bank/<topic>.json        question bank
mocks/mock-N.json        full mock finals
progress/progress.json   tracker state (same shape as the csci335 repos)
answers/                 student answers: <ID>.json (+ <ID>-<part>.png images exported by the board)
material/                course files (local only in the public template; committed in the private repo except textbook/pages)
```

Python 3.8+ stdlib only for every engine and for study.py. The board is plain HTML/CSS/JS (no npm, no CDN, works
offline). PyQt6 + PyQt6-WebEngine (in `.venv`, installed by `study setup browser`) is optional and is used for the study
browser window and for headless PNG snapshots. `rsvg-convert` may exist but must not be required.

## Topics (ids used everywhere)

| id | title | weight | notes |
|---|---|---|---|
| `numbers` | Number systems, base conversion, complements (Mano 1.1–1.5) | 14 | notes/01-number-systems.md |
| `signed` | Signed numbers, 2's-complement arithmetic, overflow, register ranges (1.6) | 16 | notes/02-signed-arithmetic.md |
| `codes` | Binary codes: BCD, excess-3, Gray, ASCII, parity, registers (1.7–1.9) | 12 | notes/03-codes.md |
| `boolean` | Boolean algebra, gates, truth tables, logic diagrams, timing diagrams (Ch 2) | 16 | notes/04-boolean-gates.md |
| `canonical` | Minterms, maxterms, sum of minterms / product of maxterms (2.6) | 12 | notes/05-canonical-forms.md |
| `kmaps` | K-maps (2–4 vars), don't-cares, minimal SOP/POS (Ch 3) | 16 | notes/06-kmaps.md |
| `adders` | Half/full adder, ripple adder, adder-subtractor, overflow, inc/dec (4.1–4.5) | 10 | notes/07-adders.md |
| `msi` | Stretch: decoders, encoders, MUX implementation, three-state, delay, code converters (4.6–4.11) | 3 | notes/08-msi-stretch.md |
| `sequential` | Stretch: latches, flip-flops, clock edges, state diagrams (Ch 5) | 1 | notes/09-sequential-stretch.md |

`notes/00-cheatsheet.md` is the exam-morning sheet. `notes/10-external-resources.md` lists links.

## Notation (everywhere: prompts, answers, the parser, the board)

- Complement: prime `x'` (also accept `x′`, `~x`, `!x`, `¬x`, `x̄`). AND: juxtaposition `xy`, `x·y`, `x*y`, `x&y`. OR: `+`, `|`.
  XOR `⊕` or `^`. XNOR `⊙`. Parentheses. Constants `0`, `1`. Complement of a group `(x+y)'`.
- Variables are single letters, optionally followed by digits (`A0`, `D3`, `x1`). Juxtaposition splits letters: `xyz` = x·y·z.
  Multi-letter names are not allowed (Mano style). Variable order for minterm numbering = order given (`F(x,y,z)`: x is the MSB).
- Σ(…) / Π(…) in text: `Σm(1,2,3)` or `sum(1,2,3)`; `ΠM(0,4)` or `prod(0,4)`; don't-cares `d(…)`.
- Mano K-map layout: 2-var rows x, cols y. 3-var rows x (0,1), cols yz in Gray order 00 01 11 10. 4-var rows wx Gray
  00 01 11 10, cols yz Gray 00 01 11 10. Cells carry the small m-number in the corner like the textbook.
- Signed numbers: "signed-2's-complement", "signed-1's-complement", "signed-magnitude" (Mano 1.6 terms).
- MUX: Mano Fig 4.25/4.26: selects S1 S0 (S1 MSB), data I0..I3, output Y. Function implementation (Mano 4.11): the first
  n−1 variables go to the selects and the last variable gives each data input as 0, 1, z or z′.

## Question schema (bank/<topic>.json, mocks/mock-N.json)

```json
{
  "topic": "kmaps",
  "title": "K-maps (Ch 3)",
  "questions": [
    {
      "id": "kmaps-001",
      "type": "kmap",              // numbers|codes|trace|truthtable|kmap|circuit|timing|expr|knowledge|design|sequential
      "points": 4,
      "difficulty": 1,             // 1 quiz-level, 2 harder quiz, 3 old-final / stretch
      "source": "quiz6",           // quizN | final-s25 | final-f25 | final-s26 | final-old | textbook-3.12 | generated
      "tags": ["4var", "dontcare"],
      "prompt": "Markdown. Unicode math (x′, Σ, ⊕). No LaTeX.",
      "figures": [ FIGURE, ... ],  // shown above the parts (read-only), drawn by render.js
      "parts": [
        {
          "id": "a",
          "prompt": "Reduce F(x,y,z) = Σ(1,2,3) with a K-map.",
          "points": 2,
          "answer_kind": "kmap",   // text|expr|number|bits|truthtable|kmap|circuit|timing|statediagram|statetable|choice
          "config": { ... },       // how the board sets up the workspace (see "Answer kinds")
          "answer": { ... },       // model answer in the SAME shape the board produces (rendered for the grader view)
          "check": { ... },        // optional auto-check spec (grade.py); omit when only Claude can grade it
          "rubric": "2 = minimal SOP with valid groups; 1 = correct but not minimal; 0 = wrong function"
        }
      ],
      "answer": "Markdown model answer for the whole question (what Claude shows after grading)",
      "rubric": ["full credit: ...", "-1: ..."]
    }
  ]
}
```

A mock is the same shape with `"id": "mock-1", "minutes": 75, "points": 100` at the top level and questions whose ids are
`mock1-q1` … Questions with no `parts` are answered as a single `text` part.

Generated problems use the same dict shape, with id `gen:<kind>:<seed>` (e.g. `gen:kmap3:48213`). Each engine module
has `generate(kind, seed) -> question dict` and lists its kinds in `GEN_KINDS`. study.py dispatches by kind prefix.

## FIGURE specs (read-only figures; render.js draws them, the board editors use the same data)

Every figure is `{"kind": ..., "caption": "optional", ...}`:

- `circuit`: a NETLIST (below). Positions are optional; render.js auto-lays out a netlist without positions
  (inputs on the left, levels by depth, outputs on the right, orthogonal wires).
- `kmap`: `{"vars":["w","x","y","z"], "cells":{"0":"1","5":"X",...}, "groups":[[0,2,8,10],[5,7]], "show_minterm_numbers":true, "show_cell_terms":false, "blank":false}`.
  `cells` maps minterm number -> "1"/"0"/"X" (missing = blank). Groups are lists of minterm numbers, drawn as coloured
  rounded loops, including wraparound (edge halves) and the four corners. `blank:true` draws the Mano blank map (fig 3.x (a) and (b)).
- `truthtable`: `{"inputs":["x","y","z"], "outputs":["C","S"], "rows":[["0","0"],["0","1"],...]}` rows in ascending input order; or `"function":{"C":"xy+xz+yz"}` to compute rows.
- `timing`: `{"signals":[{"name":"x","wave":"00001111"},{"name":"A","wave":"10111011"}], "labels":["000","001",...]}`
  one char per time slot: `0`, `1`, `x` (unknown), `.` (repeat previous). Optional `"clock":true` signal style.
- `statediagram`: `{"states":[{"id":"00","x":100,"y":80},...], "transitions":[{"from":"00","to":"01","label":"1/0"},...], "initial":"00"}`
  (positions optional; self-loops when from == to).
- `register`: `{"registers":[{"label":"B","bits":"11000010"}], "show_index":true}` (bit boxes like the quiz answer boxes; `bits:""` = blank boxes of `width`).
- `sevenseg`: `{"segments":"abcdefg"}` or `{"digit":5}`.
- `table`: `{"header":[...], "rows":[[...]]}` generic table (state tables, excitation tables).
- `image`: `{"src":"material/...png"}` only in the private repo (copyrighted scans). Public bank questions must use the
  drawn kinds above, never scans.

## NETLIST (circuit) schema

```json
{
  "kind": "circuit",
  "components": [
    {"id":"x",  "type":"IN",  "name":"x", "x":40, "y":60},
    {"id":"g1", "type":"OR",  "n":2, "x":160, "y":80, "label":"T1", "delay":10},
    {"id":"g2", "type":"NOT", "x":260, "y":80},
    {"id":"F",  "type":"OUT", "name":"F", "x":480, "y":100}
  ],
  "wires": [
    {"from":"x.out", "to":"g1.in0", "points":[[100,60],[100,75]]},
    {"from":"g1.out","to":"g2.in"}
  ],
  "notes": [{"text":"T1", "x":200, "y":70}],
  "ink": [ [[x,y],[x,y],...], ... ]          // freehand pen strokes (board only; ignored by the simulator)
}
```

Component types and pin names (`id.pin`):

| type | params | input pins | output pins |
|---|---|---|---|
| `IN` | `name` | — | `out` |
| `OUT` | `name` | `in` | — |
| `CONST` | `value` 0/1 | — | `out` |
| `AND` `OR` `NAND` `NOR` `XOR` `XNOR` | `n` = 2..8 (default 2) | `in0`..`in{n-1}` | `out` |
| `NOT` `BUF` | | `in` | `out` |
| `TRI` | `active` = "high" (default) / "low" | `in`, `en` | `out` (Z when disabled) |
| `HA` | | `a`, `b` | `s`, `c` |
| `FA` | | `a`, `b`, `cin` | `s`, `cout` |
| `MUX` | `size` = 2/4/8 | `i0`..`i{size-1}`, `s0`.. (`s0` = LSB), optional `en` (active-high) | `y` |
| `DEC` | `n` = 2/3, `enable` = "none"/"high"/"low" | `a0`..`a{n-1}` (`a0` = LSB), `en` | `d0`..`d{2^n-1}` |
| `ENC` | `n` = 4 (priority, Mano Table 4.8, D3 highest) or 8 | `d0`..`d{n-1}` | `x`,`y`(,`z`), `v` |
| `ADD4` | 4-bit ripple adder block | `a0`..`a3`, `b0`..`b3`, `cin` | `s0`..`s3`, `cout` |
| `DFF` `TFF` `JKFF` | edge = "pos"/"neg" | `d` / `t` / `j`,`k`, `clk` | `q`, `qn` |
| `SRLATCH` `DLATCH` | | `s`,`r` / `d`,`en` | `q`, `qn` |

Gates may carry `"invert": [i, ...]`: those input pins have an inversion bubble (Mano Fig P4.16's AND gate). A bubble is
part of the gate (no extra delay unless the delay table has a `"bubble"` entry). Several `IN` components with the same
`name` are one signal (textbook figures repeat A, B, C at each gate).

Rules: one driver per net except several `TRI` outputs may drive one net (at most one enabled; otherwise "conflict").
A pin may be read by many wires (fan-out). An unconnected input = error for grading ("floating"), shown in the board.
Combinational loops are an error unless they pass through a latch. The simulator (circuits.py, and an equivalent in
board.js for live simulation) evaluates outputs for every input combination -> truth table. Inputs are ordered by their
order in `components` unless the question's config gives `"inputs":[...]`.

## Answer kinds: config (from the question) -> answer (what the board saves)

| answer_kind | config | answer JSON |
|---|---|---|
| `text` | `{"lines":4}` | `{"text":"..."}` |
| `expr` | `{"vars":["x","y","z"], "label":"F ="}` | `{"text":"x'z + x'y"}` |
| `number` | `{"label":"(−5)+(−7) =", "unit":""}` | `{"text":"1100"}` |
| `choice` | `{"options":["Yes","No"], "label":"Overflow?"}` | `{"choice":"No"}` |
| `bits` | `{"registers":[{"label":"B","width":8}], "labels":true}` | `{"registers":["11000010", ...]}` |
| `truthtable` | `{"inputs":["x","y","z"], "outputs":["A"], "editable_headers":false, "dontcare":true}` | `{"inputs":[...],"outputs":[...],"rows":[["0"],["1"],...]}` |
| `kmap` | `{"vars":["x","y","z"], "fill":"student"|"given", "cells":{...}, "expr":true}` | `{"vars":[...],"cells":{...},"groups":[[...],...],"expr":"..."}` |
| `circuit` | `{"inputs":["x","y","z"], "outputs":["F"], "palette":["AND","OR","NOT"], "max_inputs":3}` | NETLIST + `"png":"answers/<ID>-<part>.png"` |
| `timing` | `{"signals":[{"name":"x","wave":"00001111","given":true},{"name":"A","given":false}], "slots":8, "labels":[...]}` | `{"signals":[{"name":"x","wave":"..."},...]}` |
| `statediagram` | `{"states":["00","01","10","11"]}` | statediagram figure JSON |
| `statetable` | `{"header":["Present","Input","Next","Output"], "rows":8}` | `{"header":[...],"rows":[[...]]}` |

Every answer may also carry `"ink"` (pen strokes) and the board exports `answers/<ID>-<part>.png` for every graphical
answer (circuit, kmap, timing, statediagram, truthtable) so Claude can look at exactly what the student drew.

Saved file `answers/<ID>.json`:
```json
{"id":"kmaps-001","started":"2026-12-03T14:05","submitted":"2026-12-03T14:11","seconds":360,"exam_mode":false,
 "parts":{"a":{...answer...}, "b":{...}}, "pngs":{"a":"answers/kmaps-001-a.png"}}
```

## Auto-check specs ("check" in a part; grade.py)

```
{"equiv": "x'z + x'y", "vars": [...]}                  expr / circuit / kmap.expr: same function (don't-cares from "dontcare")
{"function": {"vars":[...], "minterms":[...], "dontcare":[...]}, "output": "F"}   same, given as minterms
{"form": "sop"|"pos"|"minimal-sop"|"minimal-pos"|"canonical-sop"|"canonical-pos"}   extra form requirements for expr
{"literals_max": 4} {"terms_max": 2}
{"text_any": ["1100", "1100₂"], "normalize": "bits"|"spaces"|"case"}     text/number
{"choice": "No"}
{"registers": ["11000010", ...]}
{"rows": {"A": [0,0,1,...]} }                           truthtable outputs in ascending order (X allowed in rows if "dontcare")
{"kmap": {"minterms":[...],"dontcare":[...], "minimal": true}}   cells match, every group valid (2^k rectangle with wrap,
                                                         only 1/X cells), groups cover all 1s, minimal number of groups
                                                         and each group prime; reports each problem
{"circuit": {"outputs": {"F": "x'z + x'y"}, "allowed": ["AND","OR","NOT"], "max_gate_inputs": 3,
             "require": {"HA": 3}, "only": ["HA"]}}       simulate + constraints
{"timing": {"signals": {"A": "10111011"}}}               output waves per slot
{"statetable"/"statediagram": {...}}                    transitions match (seqlogic.py)
```
`python tools/grade.py answers/<ID>.json --question <ID>` (study.py: `study grade <ID>`) prints, per part:
`a: PASS` / `a: FAIL: <reason>` / `a: MANUAL (no check)`, followed by a JSON line for the machine. Claude still gives the
0–4 score with the rubric. Auto-check verdicts are evidence, not the grade.

## Board CLI (tools/board.py; study.py wraps it)

```
board.py answer --question bank/kmaps.json#kmaps-001 | --gen GEN_ID | --json FILE  [--out answers/ID.json] [--minutes N] [--exam] [--fresh]
      opens the board: question + figures on top, one workspace per part below, countdown, Submit (Ctrl+Enter).
      BLOCKS until Submit (or the window closes = "paused"), then prints a plain-text summary of every part + the PNG paths.
board.py sheet mocks/mock-1.json [--out answers/mock-1-<time>.json] [--resume FILE] [--minutes 75]
      one question per page, arrows, all parts; same blocking/submit behaviour.
board.py view FIGURE_OR_QUESTION.json|ID [--title T]     read-only picture page (figures, model answers); does not block
board.py snap  FIGURE.json|ID OUT.png [--answer]          headless render to PNG (QtWebEngine offscreen; falls back to firefox --headless --screenshot)
board.py draw  [--kind circuit|kmap|timing|...] [--out FILE]   blank scratch board, saves on Submit
```
Window: the study browser (PyQt6 WebEngine in `.venv`) if installed, else the default web browser. The server binds
127.0.0.1 on a random port, serves only `tools/board/` + the requested JSON + PNG upload endpoint, and exits after Submit.

## study.py command surface (the tutor runs these)

```
study status | topics | validate | next [--n N --topic T --type X --mode mix|due|new] | show ID [--answer] | record ID SCORE --note
study answer ID [--minutes N] [--exam] [--fresh]     -> board.py answer (run in background; prints the answer when submitted)
study grade ID [--file answers/ID.json]               -> grade.py
study sheet mock-1 [--resume FILE]                    -> board.py sheet
study view ID|FILE [--answer] | study snap ID OUT.png [--answer] | study draw [--kind K]
study gen KIND [--seed S] | study gen list            generated problems (gen:KIND:SEED ids, recorded like bank ids)
study solve GEN_ID                                    model answer for a generated problem
study num conv 156.25 --from 10 --to 2 | num comp 1010 --kind 2s | num signed 10100001 | num add 0111 1110 --bits 4 | num range 32
study code bcd 10100001 | code ascii BITS --parity even | code gray 1011 | code excess3 ...
study bool table "x'z+xy" | bool min "Σ(1,2,3)" --vars x,y,z [--dc ...] [--pos] | bool canon EXPR | bool equiv E1 E2 | bool kmap "Σ(...)" --vars ... [--show]
study circ sim FILE.json | circ delay FILE.json --gate 5 | circ build "(z(x+y)')^x" [--show] | circ mux "Σ(1,3,4)" --vars A,B,C --size 4
study seq run diagram.json --input 010110 --start 00
study weak ... | style ... | session ... | clock ... | mock ... | focus ... | setup ... | studied T
```

## Who owns what (during the build)

engines: numsys.py, boolalg.py (+ grade.py) · circuits.py, seqlogic.py · board/ + board.py · notes/ · bank/ + mocks/ ·
study.py + CLAUDE.md + commands + setup/focus/browser/export. Only edit files you own; read anything.
