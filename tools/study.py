#!/usr/bin/env python3
"""CSCI 160 (Computer Architecture 1) FINAL EXAM study tracker + CLI front door ("study ...").

Everything the tutor (Claude Code) needs to pick questions, record grades, show progress, and to drive the
engines (numsys, boolalg, circuits, seqlogic, grade) and the Logic Board (board.py). Progress lives in
progress/progress.json, which is committed and pushed so a `git pull` on any machine resumes where you left off.

The final: ~80% comes from the quizzes (Quizzes 1-7, quiz topics), the rest (extra credit / a small part) from the
old finals (stretch topics msi + sequential, and harder old-final questions). The plan, the picker and the readiness
score follow that split. See docs/ARCHITECTURE.md for every schema.

Run `python tools/study.py -h` (or `python3 ...` on Linux/macOS) for the command list.
"""

import argparse
import importlib
import json
import random
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

ROOT = TOOLS.parent
BANK_DIR = ROOT / "bank"
MOCK_DIR = ROOT / "mocks"
PROGRESS = ROOT / "progress" / "progress.json"
ANSWER_DIR = ROOT / "answers"
SCRATCH = ROOT / "scratch"
NOTES_DIR = ROOT / "notes"

EXAM_NAME = "CSCI 160 Final Exam"
# Hunter's official Fall 2026 final exam schedule (T/Th 1:00-2:15 classes): Tue Dec 15 2026, 11:30 AM - 1:30 PM,
# regular lecture room. Instructors may reschedule: change it with `study setup exam "YYYY-MM-DD HH:MM" ...`.
DEFAULT_EXAM_TIME = "2026-12-15T11:30"
DEFAULT_EXAM_MINUTES = 120
DEFAULT_EXAM_ROOM = "regular lecture room"

# weight = rough share of the final; group: quiz (~80% of the final) or stretch (old finals / extra credit)
TOPICS = {
    "numbers":    {"title": "Number systems, base conversion, complements (1.1-1.5)", "weight": 14, "group": "quiz",
                   "notes": "notes/01-number-systems.md"},
    "signed":     {"title": "Signed numbers, 2's-comp arithmetic, overflow, ranges (1.6)", "weight": 16, "group": "quiz",
                   "notes": "notes/02-signed-arithmetic.md"},
    "codes":      {"title": "Codes: BCD, excess-3, Gray, ASCII, parity, registers (1.7-1.9)", "weight": 12,
                   "group": "quiz", "notes": "notes/03-codes.md"},
    "boolean":    {"title": "Boolean algebra, gates, truth tables, logic & timing diagrams (Ch 2)", "weight": 16,
                   "group": "quiz", "notes": "notes/04-boolean-gates.md"},
    "canonical":  {"title": "Minterms, maxterms, sum of minterms / product of maxterms (2.6)", "weight": 12,
                   "group": "quiz", "notes": "notes/05-canonical-forms.md"},
    "kmaps":      {"title": "K-maps (2-4 vars), don't-cares, minimal SOP/POS (Ch 3)", "weight": 16, "group": "quiz",
                   "notes": "notes/06-kmaps.md"},
    "adders":     {"title": "Half/full adder, ripple adder, adder-subtractor (4.1-4.5)", "weight": 10, "group": "quiz",
                   "notes": "notes/07-adders.md"},
    "msi":        {"title": "Stretch: decoders, encoders, MUX, three-state, delay (4.6-4.11)", "weight": 3,
                   "group": "stretch", "notes": "notes/08-msi-stretch.md"},
    "sequential": {"title": "Stretch: latches, flip-flops, state diagrams (Ch 5)", "weight": 1, "group": "stretch",
                   "notes": "notes/09-sequential-stretch.md"},
}
QUIZ_TOPICS = [t for t, i in TOPICS.items() if i["group"] == "quiz"]
STRETCH_TOPICS = [t for t, i in TOPICS.items() if i["group"] == "stretch"]
STRETCH_GATE = 0.70           # stretch topics stay low priority until quiz-topic readiness reaches this
EXTRA_SHARE = 0.20            # share of picked questions from old finals / stretch (the "20" of 80/20)

QTYPES = ("numbers", "codes", "trace", "truthtable", "kmap", "circuit", "timing", "expr", "knowledge", "design",
          "sequential")
ANSWER_KINDS = ("text", "expr", "number", "bits", "truthtable", "kmap", "circuit", "timing", "statediagram",
                "statetable", "choice")
FIGURE_KINDS = ("circuit", "kmap", "truthtable", "timing", "statediagram", "register", "sevenseg", "table", "image")
CHECK_KEYS = ("equiv", "vars", "function", "output", "form", "literals_max", "terms_max", "text_any", "normalize",
              "choice", "registers", "rows", "kmap", "circuit", "timing", "statetable", "statediagram", "dontcare")

# engine modules that generate problems: module -> default topic for its kinds
ENGINES = {"numsys": "numbers", "boolalg": "boolean", "circuits": "adders", "seqlogic": "sequential"}

# generated kind -> topic, from the engines' GEN_KINDS / TOPIC_OF (checked against the engines on Dec 3). This table
# wins; kinds added to an engine later are inferred (engine TOPIC_OF, the topic its generate() declares, keywords).
GEN_TOPIC = {
    # numsys.py
    "conv": "numbers", "comp": "numbers", "sub": "numbers",
    "signed": "signed", "regfill": "signed", "range": "signed", "add4": "signed",
    "register": "codes", "ascii": "codes", "minbits": "codes", "bcd": "codes", "gray": "codes", "excess3": "codes",
    # boolalg.py
    "kmap3": "kmaps", "kmap4": "kmaps", "kmapdc": "kmaps", "kmapread": "kmaps", "kmappos": "kmaps", "nand": "kmaps",
    "canon": "canonical",
    "table": "boolean", "circuit": "boolean", "timing": "boolean", "simplify": "boolean", "equiv": "boolean",
    # circuits.py ("analyze" = circuits' combinational analysis; seqlogic's "analyze" is shadowed, as in grade.py)
    "halfadder": "adders", "fulladder": "adders", "addsub": "adders", "adder4": "adders", "incdec": "adders",
    "analyze": "boolean", "delay": "msi", "mux": "msi", "decoder": "msi",
    # seqlogic.py
    "fsm": "sequential", "ffchar": "sequential", "excitation": "sequential",
}

# keyword heuristics for kinds not in GEN_TOPIC (checked in order; first match wins)
GEN_HINTS = [
    (r"kmap|k-map|minimi|simplif|dontcare|reduce", "kmaps"),
    (r"minterm|maxterm|canon|sop|pos|sum.?of|prod", "canonical"),
    (r"bcd|ascii|gray|parity|excess|xs3|code", "codes"),
    (r"signed|twos|2s|ones|1s|comp|overflow|range|sub|add|arith|neg", "signed"),
    (r"conv|base|radix|bin|oct|hex|dec2|num", "numbers"),
    (r"mux|decod|encod|dec\b|enc\b|tri|delay|priority", "msi"),
    (r"adder|half|full|ha\b|fa\b|ripple|inc|carry", "adders"),
    (r"latch|flip|ff|state|seq|clock|counter", "sequential"),
    (r"timing|truth|table|gate|circuit|expr|bool|logic|diagram", "boolean"),
]

# Leitner boxes -> days until the next review. Box 0 = review again this session.
INTERVALS = [0, 1, 2, 4, 7]

SCORE_MEANING = {
    0: "blank / wrong idea",
    1: "major errors",
    2: "partially right",
    3: "minor slip only",
    4: "full credit",
}


# ---------------------------------------------------------------- storage

def today():
    return date.today()


def load_progress():
    if PROGRESS.exists():
        with open(PROGRESS, encoding="utf-8") as f:
            p = json.load(f)
    else:
        p = {}
    p.setdefault("version", 1)
    p.setdefault("exam", {})
    p["exam"].setdefault("name", EXAM_NAME)
    p["exam"].setdefault("time", DEFAULT_EXAM_TIME)
    p["exam"].setdefault("minutes", DEFAULT_EXAM_MINUTES)
    p["exam"].setdefault("room", DEFAULT_EXAM_ROOM)
    p["exam"].setdefault("confirmed", True)
    p["exam"].setdefault("source", "Hunter Fall 2026 final exam schedule")
    p.setdefault("questions", {})
    p.setdefault("generated", [])
    p.setdefault("topics", {})
    p.setdefault("weak_spots", [])
    p.setdefault("mocks", [])
    p.setdefault("sessions", [])
    p.setdefault("learner", [])
    p.setdefault("student", {})
    p.setdefault("settings", {})
    for t in TOPICS:
        p["topics"].setdefault(t, {"notes_studied": None, "learn_sessions": 0})
    return p


def save_progress(p):
    PROGRESS.parent.mkdir(parents=True, exist_ok=True)
    tmp = PROGRESS.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(p, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write("\n")
    tmp.replace(PROGRESS)


def exam_time(p=None):
    p = p or load_progress()
    try:
        return datetime.fromisoformat(p["exam"]["time"])
    except (KeyError, ValueError, TypeError):
        return datetime.fromisoformat(DEFAULT_EXAM_TIME)


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_bank():
    """Returns {question_id: question} with 'topic' filled in (files that fail to parse are skipped)."""
    qs = {}
    for path in sorted(BANK_DIR.glob("*.json")):
        try:
            data = _read_json(path)
        except (OSError, ValueError):
            continue
        for q in data.get("questions", []):
            q = dict(q)
            q.setdefault("topic", data.get("topic"))
            q["_file"] = path.name
            qs[q["id"]] = q
    return qs


def load_mocks():
    mocks = {}
    for path in sorted(MOCK_DIR.glob("*.json")):
        try:
            data = _read_json(path)
        except (OSError, ValueError):
            continue
        data["_file"] = path.name
        mocks[data.get("id", path.stem)] = data
    return mocks


def mock_points(m):
    return m.get("points", m.get("total_points", sum(q.get("points", 0) for q in m.get("questions", []))))


def is_extra(q):
    """True for the '20%' part: stretch topics, or questions taken from the old finals."""
    return q.get("topic") in STRETCH_TOPICS or str(q.get("source", "")).lower().startswith("final")


# ---------------------------------------------------------------- engines (lazy: study.py works without them)

def engine(name, quiet=False):
    """Import tools/<name>.py, or None (with a 'not available yet' message unless quiet)."""
    try:
        return importlib.import_module(name)
    except Exception as e:  # noqa: BLE001  (missing, or broken while another agent writes it)
        if not quiet:
            why = "" if isinstance(e, ModuleNotFoundError) and getattr(e, "name", "") == name else f" ({e})"
            print(f"{name} is not available yet (tools/{name}.py missing){why}.")
        return None


def _kinds_of(mod):
    """GEN_KINDS as {kind: info} (info may be a description string, a topic id, a dict or None)."""
    kinds = getattr(mod, "GEN_KINDS", None) or {}
    if isinstance(kinds, dict):
        return dict(kinds)
    return {k: None for k in kinds}


def gen_catalog():
    """{kind: (module_name, topic, description)} over every engine that is present."""
    cat = {}
    for modname, default in ENGINES.items():
        mod = engine(modname, quiet=True)
        if mod is None:
            continue
        for kind, info in _kinds_of(mod).items():
            desc = ""
            topic = None
            if isinstance(info, dict):
                topic = info.get("topic")
                desc = info.get("desc") or info.get("description") or info.get("title") or ""
            elif isinstance(info, (tuple, list)):
                for x in info:
                    if isinstance(x, str) and x in TOPICS and topic is None:
                        topic = x
                    elif isinstance(x, str) and not desc:
                        desc = x
            elif isinstance(info, str):
                if info in TOPICS:
                    topic = info
                else:
                    desc = info
            if kind in cat:
                # same rule as grade.py: the first engine (numsys, boolalg, circuits, seqlogic) that knows a kind wins
                SHADOWED.add((modname, kind))
                continue
            topic = GEN_TOPIC.get(kind) or (topic if topic in TOPICS else None) or _module_topic(mod, kind) or \
                _sample_topic(mod, kind) or _hint_topic(kind, modname, default)
            cat[kind] = (modname, topic, desc)
    return cat


SHADOWED = set()   # (module, kind) pairs hidden because an earlier engine has a kind with the same name


def _module_topic(mod, kind):
    for attr in ("TOPIC_OF", "GEN_TOPIC", "GEN_TOPICS", "KIND_TOPIC"):
        table = getattr(mod, attr, None)
        if isinstance(table, dict) and table.get(kind) in TOPICS:
            return table[kind]
    return None


_SAMPLE_TOPIC = {}


def _sample_topic(mod, kind):
    """The topic a generated question of this kind declares (generate(kind, 1)['topic']), cached."""
    key = (mod.__name__, kind)
    if key not in _SAMPLE_TOPIC:
        try:
            t = mod.generate(kind, 1).get("topic")
        except Exception:  # noqa: BLE001
            t = None
        _SAMPLE_TOPIC[key] = t if t in TOPICS else None
    return _SAMPLE_TOPIC[key]


def _hint_topic(kind, modname, default):
    k = kind.lower()
    allowed = {"numsys": ("numbers", "signed", "codes"), "boolalg": ("boolean", "canonical", "kmaps"),
               "circuits": ("adders", "msi", "boolean"), "seqlogic": ("sequential",)}.get(modname, tuple(TOPICS))
    for pat, topic in GEN_HINTS:
        if topic in allowed and re.search(pat, k):
            return topic
    return default


def parse_gen(gen_id):
    parts = gen_id.split(":")
    if len(parts) < 3 or parts[0] != "gen":
        raise ValueError(f"bad generated id {gen_id!r} (expected gen:<kind>:<seed>)")
    return ":".join(parts[1:-1]), int(parts[-1])


def gen_topic(gen_id):
    try:
        kind, _ = parse_gen(gen_id)
    except ValueError:
        return "boolean"
    hit = gen_catalog().get(kind)
    if hit:
        return hit[1]
    return GEN_TOPIC.get(kind) or _hint_topic(kind, "", "boolean")


def generate_question(gen_id):
    """The generated question dict for gen:<kind>:<seed>, or exit with a message."""
    try:
        kind, seed = parse_gen(gen_id)
    except ValueError as e:
        sys.exit(str(e))
    hit = gen_catalog().get(kind)
    if not hit:
        sys.exit(f"unknown generated kind {kind!r} (see `study gen list`; engines may not be available yet)")
    q = engine(hit[0]).generate(kind, seed)
    q = dict(q)
    q.setdefault("id", gen_id)
    q.setdefault("topic", hit[1])
    q.setdefault("source", "generated")
    return q


def find_question(qid):
    """A bank, mock or generated question by id, or None."""
    if qid.startswith("gen:"):
        return generate_question(qid)
    q = load_bank().get(qid)
    if q is not None:
        return q
    for m in load_mocks().values():
        for mq in m.get("questions", []):
            if mq.get("id") == qid:
                mq = dict(mq)
                mq["_mock"] = m.get("_file")
                return mq
    return None


def question_ref(qid, q):
    """What board.py / grade.py get for a question: 'bank/<file>#<id>', 'mocks/<file>#<id>' or a JSON file."""
    if q.get("_file"):
        return ["--question", f"bank/{q['_file']}#{qid}"]
    if q.get("_mock"):
        return ["--question", f"mocks/{q['_mock']}#{qid}"]
    return ["--json", rel(write_question_json(q))]


def safe_id(qid):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", qid)


def write_question_json(q):
    """Write a (generated) question to scratch/gen/<id>.json for the board / grader; returns the path."""
    d = SCRATCH / "gen"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{safe_id(q['id'])}.json"
    clean = {k: v for k, v in q.items() if not k.startswith("_")}
    path.write_text(json.dumps(clean, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def answer_file(qid):
    return ANSWER_DIR / f"{safe_id(qid)}.json"


def rel(path):
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def run_tool(script, argv, capture=False):
    """Run tools/<script> with this Python; pass its output through (or capture). Returns the exit code."""
    path = TOOLS / script
    if not path.exists():
        print(f"tools/{script} is not available yet.")
        return 2
    cmd = [sys.executable, str(path)] + [str(a) for a in argv]
    sys.stdout.flush()
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT))
    except KeyboardInterrupt:
        return 130
    return proc.returncode


def forward(modname, argv):
    """`study num|code|bool|circ|seq ...` -> the engine's own CLI (main(argv) if it has one, else subprocess)."""
    import inspect
    mod = engine(modname)
    if mod is None:
        return 2
    main_fn = getattr(mod, "main", None)
    if callable(main_fn):
        try:
            params = inspect.signature(main_fn).parameters
        except (TypeError, ValueError):
            params = {}
        try:
            if params:
                rc = main_fn(list(argv))
            else:
                old = sys.argv
                sys.argv = [f"{modname}.py"] + list(argv)
                try:
                    rc = main_fn()
                finally:
                    sys.argv = old
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
            if not isinstance(e.code, (int, type(None))):
                print(e.code)
        return rc or 0
    return run_tool(f"{modname}.py", argv)


# ---------------------------------------------------------------- scoring model

def latest_score(rec):
    return rec["attempts"][-1]["score"] if rec.get("attempts") else None


def apply_score(rec, score):
    first = not rec.get("attempts")
    box = rec.get("box", 0)
    if score >= 4:
        box = 2 if first else min(len(INTERVALS) - 1, box + 1)
    elif score == 3:
        box = 1 if first else max(1, box)
    else:
        box = 0
    rec["box"] = box
    rec["due"] = (today() + timedelta(days=INTERVALS[box])).isoformat()


def topic_stats(p, bank):
    stats = {}
    for t in TOPICS:
        ids = [qid for qid, q in bank.items() if q.get("topic") == t]
        scores = []
        for qid in ids:
            s = latest_score(p["questions"].get(qid, {}))
            if s is not None:
                scores.append(s / 4)
        gen = [g["score"] / 4 for g in p["generated"] if g.get("topic") == t][-15:]
        attempted = len(scores)
        total = len(ids)
        accuracy_pool = scores + gen
        accuracy = sum(accuracy_pool) / len(accuracy_pool) if accuracy_pool else 0.0
        coverage = attempted / total if total else 0.0
        # mastery rewards both breadth (coverage) and correctness (accuracy); generated problems count a bit
        cov = min(1.0, coverage * 1.5 + (min(0.45, 0.06 * len(gen)) if gen else 0)) if total else (1.0 if gen else 0)
        mastery = accuracy * cov
        due = sum(1 for qid in ids
                  if qid in p["questions"] and p["questions"][qid].get("due", "9999") <= today().isoformat())
        stats[t] = {"total": total, "attempted": attempted, "coverage": coverage,
                    "accuracy": accuracy, "mastery": mastery, "due": due, "generated": len(gen)}
    return stats


def readiness(stats, topics=None):
    topics = list(topics or TOPICS)
    tw = sum(TOPICS[t]["weight"] for t in topics)
    return sum(TOPICS[t]["weight"] * stats[t]["mastery"] for t in topics) / tw if tw else 0.0


def bar(frac, width=20):
    n = round(max(0.0, min(1.0, frac)) * width)
    return "#" * n + "." * (width - n)


def time_left(p=None):
    delta = exam_time(p) - datetime.now()
    if delta.total_seconds() <= 0:
        return "exam time has passed"
    d = delta.days
    h = delta.seconds // 3600
    return f"{d} day{'s' if d != 1 else ''}, {h} h"


# ---------------------------------------------------------------- clocks (question timer + session clock)

CLOCK_FILE = ROOT / ".focus" / "clock.json"   # machine-local, git-ignored (.focus/)
CLOCK_RECENT_SECONDS = 30 * 60                # a stopped timer is usable by `record` for this long


def fmt_dur(seconds):
    """3m 42s / 1m 05s / 42s."""
    seconds = int(round(seconds))
    m, s = divmod(abs(seconds), 60)
    return f"{m}m {s:02d}s" if m else f"{s}s"


def load_clock():
    try:
        with open(CLOCK_FILE, encoding="utf-8") as f:
            c = json.load(f)
    except (OSError, ValueError):
        c = {}
    if not isinstance(c, dict):
        c = {}
    c.setdefault("running", None)
    c.setdefault("last", None)
    return c


def save_clock(c):
    CLOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CLOCK_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(c, f, indent=2)
        f.write("\n")
    tmp.replace(CLOCK_FILE)


def recent_clock_seconds(qid):
    """Seconds from the last stopped timer if it was for `qid` and stopped within 30 minutes."""
    last = load_clock().get("last")
    if not last or last.get("label") != qid:
        return None
    try:
        age = (datetime.now() - datetime.fromisoformat(last["stopped"])).total_seconds()
        if age <= CLOCK_RECENT_SECONDS:
            return int(last["seconds"])
    except (KeyError, ValueError, TypeError):
        pass
    return None


def answer_file_seconds(qid):
    """Seconds the student spent on the board for qid (answers/<ID>.json 'seconds'), if submitted recently."""
    try:
        data = _read_json(answer_file(qid))
        sub = datetime.fromisoformat(str(data.get("submitted"))[:16])
        if (datetime.now() - sub).total_seconds() <= 6 * 3600 and data.get("seconds") is not None:
            return int(data["seconds"])
    except (OSError, ValueError, TypeError):
        pass
    return None


def session_clock_line(p):
    """`session: 14 min used, 46 min left (planned 60, ends 14:56)`, or None if no session is open."""
    if not p["sessions"] or p["sessions"][-1].get("end"):
        return None
    cur = p["sessions"][-1]
    try:
        start = datetime.fromisoformat(cur["start"])
    except (KeyError, ValueError, TypeError):
        return None
    used = max(0, int((datetime.now() - start).total_seconds() // 60))
    planned = cur.get("planned_minutes")
    if not planned:
        return f"session: {used} min used"
    left = round(planned - used)
    ends = (start + timedelta(minutes=planned)).strftime("%H:%M")
    left_txt = f"{left} min left" if left >= 0 else f"{-left} min over"
    return f"session: {used} min used, {left_txt} (planned {planned:g}, ends {ends})"


def cmd_clock(args):
    c = load_clock()
    now = datetime.now()
    if args.action == "start":
        if not args.label:
            sys.exit("usage: clock start LABEL [--target MIN]")
        c["running"] = {"label": args.label, "started": now.isoformat(timespec="seconds"),
                        "target_min": args.target}
        save_clock(c)
        print(f"timer started: {args.label}" + (f" (target {args.target:g}m)" if args.target else ""))
    elif args.action == "stop":
        r = c.get("running")
        if not r:
            sys.exit("no timer running")
        secs = max(0, int(round((now - datetime.fromisoformat(r["started"])).total_seconds())))
        c["last"] = {"label": r["label"], "seconds": secs, "target_min": r.get("target_min"),
                     "stopped": now.isoformat(timespec="seconds")}
        c["running"] = None
        save_clock(c)
        msg = f"{r['label']}: {fmt_dur(secs)}"
        tgt = r.get("target_min")
        if tgt:
            diff = secs - round(tgt * 60)
            msg += f" (target {tgt:g}m) - {fmt_dur(diff)} " + ("over target" if diff > 0 else "under target")
        print(msg)
    else:
        r = c.get("running")
        if r:
            secs = (now - datetime.fromisoformat(r["started"])).total_seconds()
            tgt = r.get("target_min")
            print(f"timer: {r['label']} - {fmt_dur(secs)} elapsed" + (f" (target {tgt:g}m)" if tgt else ""))
        else:
            print("timer: none running")
        line = session_clock_line(load_progress())
        if line:
            print(line)


# ---------------------------------------------------------------- dashboard

def exam_line(p):
    ex = p["exam"]
    t = exam_time(p)
    extra = []
    if ex.get("minutes"):
        extra.append(f"{ex['minutes']:g} min")
    if ex.get("room"):
        extra.append(ex["room"] if "room" in str(ex["room"]).lower() else f"room {ex['room']}")
    flag = "" if ex.get("confirmed") else "  [date UNCONFIRMED: set it with  study setup exam \"YYYY-MM-DD HH:MM\"]"
    return (f"== {ex.get('name') or EXAM_NAME} — {t:%a %b %d, %I:%M %p}" + (f" ({', '.join(extra)})" if extra else "")
            + f" — time left: {time_left(p)} =={flag}")


def source_split(p, bank):
    """(attempted, total, accuracy) for quiz-style questions and for old-final / stretch questions."""
    out = {}
    for label, pred in (("quiz", lambda q: not is_extra(q)), ("extra", is_extra)):
        ids = [qid for qid, q in bank.items() if pred(q)]
        sc = [latest_score(p["questions"][i]) for i in ids if i in p["questions"] and p["questions"][i].get("attempts")]
        out[label] = (len(sc), len(ids), (sum(sc) / 4 / len(sc)) if sc else 0.0)
    return out


def cmd_status(args):
    p, bank = load_progress(), load_bank()
    stats = topic_stats(p, bank)
    who = p["student"].get("name")
    print(exam_line(p))
    if who:
        print(f"Student: {who}" + (f" · ~{p['student']['hours_per_day']:g} h/day" if p["student"].get("hours_per_day") else ""))
    else:
        print("Student: (not set up yet - run /setup)")
    r_all, r_quiz, r_str = readiness(stats), readiness(stats, QUIZ_TOPICS), readiness(stats, STRETCH_TOPICS)
    print(f"Overall readiness: [{bar(r_all, 30)}] {r_all * 100:.0f}%   (weighted by topic weight)")
    gate = "open" if r_quiz >= STRETCH_GATE else f"closed until quiz topics reach {STRETCH_GATE * 100:.0f}%"
    print(f"  Quiz topics   (~80% of the final): [{bar(r_quiz)}] {r_quiz * 100:.0f}%")
    print(f"  Stretch/extra (~20%, old finals) : [{bar(r_str)}] {r_str * 100:.0f}%   stretch gate: {gate}")
    sp = source_split(p, bank)
    print(f"  Bank: quiz-style {sp['quiz'][0]}/{sp['quiz'][1]} done ({sp['quiz'][2] * 100:.0f}% acc) · "
          f"old-final/stretch {sp['extra'][0]}/{sp['extra'][1]} done ({sp['extra'][2] * 100:.0f}% acc) · "
          f"generated {len(p['generated'])}")
    print()
    print(f"{'topic':<11} {'w':>2} {'mastery':<22} {'done':>9} {'acc':>5} {'due':>4}  notes")
    order = sorted(TOPICS, key=lambda t: (TOPICS[t]["group"] != "quiz", stats[t]["mastery"]))
    for t in order:
        s = stats[t]
        notes = p["topics"][t]["notes_studied"] or "-"
        gen = f" +{s['generated']} gen" if s["generated"] else ""
        tag = "" if TOPICS[t]["group"] == "quiz" else " (stretch)"
        print(f"{t:<11} {TOPICS[t]['weight']:>2} [{bar(s['mastery'])}] {s['attempted']:>3}/{s['total']:<4} "
              f"{s['accuracy'] * 100:>4.0f}% {s['due']:>4}  {notes}{gen}{tag}")
    total_due = sum(s["due"] for s in stats.values())
    print()
    print(f"Questions due for review: {total_due}")
    open_weak = [w for w in p["weak_spots"] if not w.get("resolved")]
    if open_weak:
        print(f"Open weak spots ({len(open_weak)}):")
        for w in open_weak[-8:]:
            print(f"  #{w['n']} [{w.get('topic') or '-'}] {w['text']}")
    live = [x for x in p["learner"] if not x.get("retired")]
    if live:
        print(f"How this student learns ({len(live)} notes):")
        for x in live:
            print(f"  #{x['n']} [{x['kind']}] {x['text']}")
    if p["mocks"]:
        print("Mock exams:")
        for m in p["mocks"]:
            print(f"  {m['date']}  {m['id']}: {m['score']:g}/{m['max']:g} ({m['score'] / m['max'] * 100:.0f}%)")
    else:
        print("Mock exams: none taken yet")
    try:
        import focus
        print(focus.status_text())
    except Exception:  # noqa: BLE001  focus mode is optional
        pass
    clock_line = session_clock_line(p)
    if clock_line:
        print(clock_line)
    if p["sessions"]:
        last = p["sessions"][-1]
        print(f"Last session: {last.get('start', '?')[:16]} — {last.get('summary') or '(no summary)'}")
    print()
    weakest = [t for t in sorted(QUIZ_TOPICS, key=lambda t: stats[t]["mastery"])][:3]
    print("Weakest quiz topics (study these next): " + ", ".join(weakest) +
          ("" if r_quiz >= STRETCH_GATE else "   (stretch topics msi/sequential: later)"))


# ---------------------------------------------------------------- picking questions

def pick_questions(p, bank, n, topic=None, qtype=None, mode="mix", rng=None):
    rng = rng or random.Random()
    stats = topic_stats(p, bank)
    gate_open = readiness(stats, QUIZ_TOPICS) >= STRETCH_GATE
    explicit = topic is not None
    pool = [q for q in bank.values()
            if (topic is None or q.get("topic") == topic) and (qtype is None or q.get("type") == qtype)
            and q.get("topic") in TOPICS]
    if not explicit and not gate_open:
        pool = [q for q in pool if q.get("topic") not in STRETCH_TOPICS]
    t_iso = today().isoformat()
    due = [q for q in pool if q["id"] in p["questions"] and p["questions"][q["id"]].get("due", "9999") <= t_iso]
    due.sort(key=lambda q: (p["questions"][q["id"]].get("box", 0), p["questions"][q["id"]]["due"]))
    new = [q for q in pool if q["id"] not in p["questions"]]

    def new_priority(q):
        s = stats[q["topic"]]
        need = TOPICS[q["topic"]]["weight"] * (1.2 - s["mastery"])
        diff_pref = {2: 0, 1: 0.5, 3: 1.0}.get(q.get("difficulty", 2), 0.5)
        # gentle ramp: easy questions first while a topic is fresh
        if s["attempted"] < 3:
            diff_pref = {1: 0, 2: 0.4, 3: 1.2}.get(q.get("difficulty", 2), 0.5)
        quiz_bonus = 2.0 if str(q.get("source", "")).lower().startswith("quiz") else 0.0   # the quizzes ARE the final
        return -need + diff_pref * 4 - quiz_bonus + rng.random() * 3

    new.sort(key=new_priority)
    if not explicit:
        # 80/20: at most ~20% of the new picks from old finals / stretch topics
        cap = max(1, int(round(n * EXTRA_SHARE))) if n >= 3 else (0 if any(not is_extra(q) for q in new) else n)
        main = [q for q in new if not is_extra(q)]
        extra = [q for q in new if is_extra(q)]
        new = main[: max(0, n - min(cap, len(extra)))] + extra[:cap]
        new += [q for q in main + extra if q not in new]
    if mode == "due":
        chosen = due[:n]
    elif mode == "new":
        chosen = new[:n]
    else:
        n_due = min(len(due), max(1, n // 2)) if due else 0
        chosen = due[:n_due] + new[: n - n_due]
        if len(chosen) < n:
            chosen += [q for q in due[n_due:] if q not in chosen][: n - len(chosen)]
    return chosen


def cmd_next(args):
    p, bank = load_progress(), load_bank()
    chosen = pick_questions(p, bank, args.n, args.topic, args.type, args.mode)
    if not chosen:
        print("No matching questions (try a different filter, or `study gen list` for generated, auto-graded problems).")
        return
    for q in chosen:
        rec = p["questions"].get(q["id"])
        state = "new" if rec is None else f"review (box {rec.get('box', 0)}, last {latest_score(rec)}/4)"
        tag = " extra" if is_extra(q) else ""
        print(f"{q['id']:<18} {q['topic']:<11} {q.get('type', '?'):<10} d{q.get('difficulty', '?')} "
              f"{q.get('points', '?'):>3}pt  {q.get('source', '?'):<12} {state}{tag}")


# ---------------------------------------------------------------- showing a question (text)

def _compact(obj, limit=400):
    s = json.dumps(obj, ensure_ascii=False)
    return s if len(s) <= limit else s[:limit] + " …"


def _fig_text(fig, answer=False):
    import browser_common as bc
    try:
        return bc.figure_text(fig, answer=answer)
    except Exception:  # noqa: BLE001
        return f"({fig.get('kind')} figure)"


def _answer_text(kind, ans):
    """A model answer in the board's answer shape, as text."""
    if not isinstance(ans, dict):
        return str(ans)
    if "text" in ans and len(ans) <= 2:
        return str(ans["text"])
    if "choice" in ans:
        return str(ans["choice"])
    if kind == "bits" and "registers" in ans:
        return "  ".join(map(str, ans["registers"]))
    if kind == "truthtable" and ans.get("rows") is not None:
        return _fig_text({"kind": "truthtable", **ans})
    if kind == "kmap":
        t = _fig_text({"kind": "kmap", **ans}, answer=True)
        return t + (f"\nexpression: {ans['expr']}" if ans.get("expr") else "")
    if kind == "timing":
        return _fig_text({"kind": "timing", **ans})
    if kind == "statetable":
        return _fig_text({"kind": "table", "header": ans.get("header", []), "rows": ans.get("rows", [])})
    if kind in ("circuit", "statediagram"):
        return _fig_text({"kind": kind, **ans}) + "   (picture: study view ID --answer)"
    return _compact(ans)


def print_question(q, answer=False, header=True):
    if header:
        print(f"[{q['id']}] {q.get('topic', '')} · {q.get('type', '?')} · difficulty {q.get('difficulty', '?')} · "
              f"{q.get('points', '?')} pts · source: {q.get('source', '?')}")
        print()
    print(q.get("prompt", ""))
    figs = q.get("figures") or []
    if figs:
        print(f"\n[figures: {len(figs)} — open with `study view {q['id']}`]")
        for f in figs:
            if f.get("kind") in ("kmap", "truthtable", "timing", "register", "table"):
                print(_fig_text(f, answer=answer))
                print()
    parts = q.get("parts") or []
    for part in parts:
        pts = f" [{part['points']} pts]" if part.get("points") is not None else ""
        kind = part.get("answer_kind", "text")
        print(f"\n({part.get('id', '?')}){pts} {part.get('prompt', '')}   <answer: {kind}>")
        for f in part.get("figures") or []:
            print(_fig_text(f, answer=answer))
        if answer:
            if "answer" in part:
                print("    model answer: " + _answer_text(kind, part["answer"]).replace("\n", "\n    "))
            if part.get("check"):
                print("    auto-check: " + _compact(part["check"], 300))
            if part.get("rubric"):
                print("    rubric: " + str(part["rubric"]))
    if answer:
        print("\n---------------- MODEL ANSWER (grader only) ----------------")
        print(q.get("answer", "(none)"))
        rub = q.get("rubric") or []
        if rub:
            print("\n---------------- RUBRIC ----------------")
            for item in (rub if isinstance(rub, list) else [rub]):
                print(f"- {item}")


def cmd_show(args):
    q = find_question(args.id)
    if q is None:
        sys.exit(f"unknown question id {args.id!r}")
    print_question(q, answer=args.answer)


# ---------------------------------------------------------------- record / weak / style / topics / session

def cmd_record(args):
    p, bank = load_progress(), load_bank()
    if args.score not in SCORE_MEANING:
        sys.exit("score must be 0-4")
    now = datetime.now().isoformat(timespec="minutes")
    seconds = args.seconds
    if seconds is None:
        seconds = recent_clock_seconds(args.id)
    if seconds is None:
        seconds = answer_file_seconds(args.id)
    took = f" ({fmt_dur(seconds)})" if seconds is not None else ""
    if args.id.startswith("gen:"):
        topic = args.topic or gen_topic(args.id)
        entry = {"id": args.id, "topic": topic, "score": args.score, "date": now, "note": args.note or ""}
        if seconds is not None:
            entry["seconds"] = seconds
        p["generated"].append(entry)
        save_progress(p)
        print(f"recorded generated {args.id} [{topic}]: {args.score}/4 ({SCORE_MEANING[args.score]}){took}")
        return
    if args.id not in bank and find_question(args.id) is None:
        sys.exit(f"unknown question id {args.id!r}")
    rec = p["questions"].setdefault(args.id, {"attempts": []})
    apply_score(rec, args.score)
    attempt = {"date": now, "score": args.score, "note": args.note or ""}
    if seconds is not None:
        attempt["seconds"] = seconds
    rec["attempts"].append(attempt)
    save_progress(p)
    print(f"recorded {args.id}: {args.score}/4 ({SCORE_MEANING[args.score]}) -> box {rec['box']}, "
          f"next review {rec['due']}{took}")


def cmd_weak(args):
    p = load_progress()
    if args.action == "add":
        if not args.text:
            sys.exit("usage: weak add 'text' --topic T")
        n = max([w["n"] for w in p["weak_spots"]] or [0]) + 1
        p["weak_spots"].append({"n": n, "topic": args.topic, "text": args.text,
                                "added": today().isoformat(), "resolved": None})
        save_progress(p)
        print(f"added weak spot #{n}")
    elif args.action == "resolve":
        for w in p["weak_spots"]:
            if w["n"] == int(args.text):
                w["resolved"] = today().isoformat()
        save_progress(p)
        print(f"resolved #{args.text}")
    else:
        if not p["weak_spots"]:
            print("no weak spots recorded")
        for w in p["weak_spots"]:
            mark = "x" if w.get("resolved") else " "
            print(f"[{mark}] #{w['n']} [{w.get('topic') or '-'}] {w['text']}  (added {w['added']})")


def cmd_style(args):
    """Learner profile: how this student learns best (read at the start of every session)."""
    p = load_progress()
    if args.action == "add":
        if not args.text:
            sys.exit("usage: style add 'text' --kind works|avoid|pace|pref|other")
        n = max([x["n"] for x in p["learner"]] or [0]) + 1
        p["learner"].append({"n": n, "kind": args.kind, "text": args.text, "added": today().isoformat(),
                             "retired": None})
        save_progress(p)
        print(f"added learner note #{n} [{args.kind}]")
    elif args.action == "retire":
        for x in p["learner"]:
            if x["n"] == int(args.text):
                x["retired"] = today().isoformat()
        save_progress(p)
        print(f"retired learner note #{args.text}")
    else:
        live = [x for x in p["learner"] if not x.get("retired")]
        if not live:
            print("no learner notes yet - observe how the student learns and add some")
        for x in live:
            print(f"#{x['n']} [{x['kind']}] {x['text']}  ({x['added']})")


def cmd_topic(args):
    p = load_progress()
    if args.topic not in TOPICS:
        sys.exit(f"unknown topic; choose from {', '.join(TOPICS)}")
    t = p["topics"][args.topic]
    t["notes_studied"] = today().isoformat()
    t["learn_sessions"] = t.get("learn_sessions", 0) + 1
    save_progress(p)
    print(f"marked {args.topic} notes studied ({t['learn_sessions']} learn session(s))")


def cmd_topics(args):
    for t, info in TOPICS.items():
        print(f"{t:<11} weight {info['weight']:>2}%  {info['group']:<7} {info['title']:<62} {info['notes']}")


def cmd_session(args):
    p = load_progress()
    now = datetime.now().isoformat(timespec="minutes")
    if args.action == "start":
        sess = {"start": now, "end": None, "summary": None}
        if args.minutes:
            sess["planned_minutes"] = args.minutes
        p["sessions"].append(sess)
        print(f"session started {now}" + (f" (planned {args.minutes:g} min)" if args.minutes else ""))
    else:
        if not p["sessions"] or p["sessions"][-1].get("end"):
            p["sessions"].append({"start": now, "end": None, "summary": None})
        p["sessions"][-1]["end"] = now
        p["sessions"][-1]["summary"] = args.summary
        print(f"session ended {now}")
    save_progress(p)


# ---------------------------------------------------------------- mocks

def cmd_mock(args):
    mocks = load_mocks()
    p = load_progress()
    if args.action == "list":
        if not mocks:
            print("no mocks yet (mocks/mock-N.json)")
        taken = {}
        for m in p["mocks"]:
            taken.setdefault(m["id"], []).append(f"{m['score']:g}/{m['max']:g}")
        for mid, m in mocks.items():
            qs = m.get("questions", [])
            print(f"{mid:<8} {m.get('title', mid):<28} {len(qs)} questions, {mock_points(m)} pts, "
                  f"{m.get('minutes', '?')} min   taken: {', '.join(taken.get(mid, [])) or 'never'}")
        return
    if not args.id:
        sys.exit(f"usage: mock {args.action} ID")
    m = mocks.get(args.id) or sys.exit(f"unknown mock {args.id!r}")
    if args.action == "show":
        print(f"# {m.get('title', args.id)}  ({m.get('minutes', '?')} minutes, {mock_points(m)} points)\n")
        if m.get("instructions"):
            print(m["instructions"] + "\n")
        for i, q in enumerate(m.get("questions", []), 1):
            print(f"## Question {i}  [{q.get('points', '?')} points]   ({q['id']}, {q.get('topic', '')})\n")
            print_question(q, answer=args.answers, header=False)
            print()
    elif args.action == "record":
        scores = {}
        for part in (args.scores or "").split(","):
            if part.strip():
                k, v = part.split("=")
                scores[k.strip()] = float(v)
        valid = {q["id"]: q.get("points", 0) for q in m.get("questions", [])}
        bad = [k for k in scores if k not in valid]
        if bad:
            sys.exit(f"unknown question ids: {bad}; expected {list(valid)}")
        missing = [k for k in valid if k not in scores]
        if missing:
            sys.exit(f"missing scores for {missing}")
        total = sum(scores.values())
        mx = mock_points(m)
        p["mocks"].append({"id": args.id, "date": today().isoformat(), "score": total,
                           "max": mx, "breakdown": scores, "minutes_used": args.minutes})
        save_progress(p)
        print(f"recorded {args.id}: {total:g}/{mx} ({total / mx * 100:.0f}%)")


# ---------------------------------------------------------------- the Logic Board (board.py) + grader

def default_minutes(q):
    p = load_progress()
    per_point = (p["exam"].get("minutes") or DEFAULT_EXAM_MINUTES) / 100.0
    return max(2, round((q.get("points") or 4) * per_point))


def cmd_answer(args):
    """Open the Logic Board for one question; blocks until Submit and passes its output through."""
    q = find_question(args.id)
    if q is None:
        sys.exit(f"unknown question id {args.id!r}")
    ANSWER_DIR.mkdir(exist_ok=True)
    minutes = args.minutes if args.minutes is not None else default_minutes(q)
    argv = ["answer"] + question_ref(args.id, q) + ["--out", rel(answer_file(args.id)), "--minutes", f"{minutes:g}"]
    if args.exam:
        argv.append("--exam")
    if args.fresh:
        argv.append("--fresh")
    if args.resume:
        argv += ["--resume", args.resume]
    print(f"Logic Board open for {args.id} ({minutes:g} min) - waiting for the student to Submit...", flush=True)
    sys.exit(run_tool("board.py", argv))


def cmd_grade(args):
    qid = args.id
    path = Path(args.file) if args.file else answer_file(qid)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists():
        sys.exit(f"no answer file {rel(path)} (the student submits it from the board: study answer {qid})")
    # grade.py resolves bank ids, mock ids (a whole mock answer file), mock question ids and gen:KIND:SEED itself
    sys.exit(run_tool("grade.py", [rel(path), "--question", qid]))


def grader_has(flag):
    path = TOOLS / "grade.py"
    try:
        return flag in path.read_text(encoding="utf-8")
    except OSError:
        return False


def close_study_browser():
    """Close the study browser window (used when a full-screen exam window takes its place)."""
    import os
    import signal
    pid_file = FOCUS_DIR / "browser.pid"
    if not _browser_running():
        return
    try:
        os.kill(int(pid_file.read_text().strip()), signal.SIGTERM)
        print("closed the study browser")
    except (OSError, ValueError):
        pass


def cmd_sheet(args):
    """A full mock on the Logic Board (one question per page, every part, countdown). Blocks until Submit."""
    m = load_mocks().get(args.id) or sys.exit(f"unknown mock {args.id!r}")
    ANSWER_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    out = Path(args.resume) if args.resume else ANSWER_DIR / f"{args.id}-{stamp}.json"
    argv = ["sheet", f"mocks/{m['_file']}", "--minutes", f"{args.minutes or m.get('minutes', 75):g}"]
    if args.resume:
        argv += ["--resume", rel(out if out.is_absolute() else ROOT / out)]
    else:
        argv += ["--out", rel(out)]
    if args.exam:
        argv.append("--exam")
    print(f"answers: {rel(out if out.is_absolute() else ROOT / out)}")
    print(f"mock window open ({args.minutes or m.get('minutes', 75):g} min) - waiting for the student to Submit...",
          flush=True)
    sys.exit(run_tool("board.py", argv))


def _view_target(target):
    """Question id -> board argument (writes generated questions to scratch/)."""
    if target.startswith("gen:"):
        return rel(write_question_json(generate_question(target)))
    return target


def is_question_ref(target):
    if target.startswith("gen:"):
        return True
    if re.match(r"^[A-Za-z][\w-]*$", target or "") and not (ROOT / target).exists():
        return find_question(target) is not None
    return False


def cmd_view(args):
    target = args.target or ""
    if target and (is_question_ref(target) or (target.endswith(".json") and not target.startswith("http"))):
        argv = ["view", _view_target(target)]
        if args.answer:
            argv.append("--answer")
        if args.title:
            argv += ["--title", args.title]
        sys.exit(run_tool("board.py", argv))
    if args.section and target.endswith(".md"):
        args.find = args.find or args.section
    show_in_browser(target, find=args.find, place=args.place, terminal=args.terminal)


def cmd_snap(args):
    argv = ["snap", _view_target(args.target), args.out]
    if args.answer:
        argv.append("--answer")
    sys.exit(run_tool("board.py", argv))


def cmd_draw(args):
    argv = ["draw"]
    if args.kind:
        argv += ["--kind", args.kind]
    if args.out:
        argv += ["--out", args.out]
    if args.vars:
        argv += ["--vars", args.vars]
    if args.prompt:
        argv += ["--prompt", args.prompt]
    print("scratch board open - waiting for Submit...", flush=True)
    sys.exit(run_tool("board.py", argv))


# ---------------------------------------------------------------- generated problems

def cmd_gen(args):
    if args.kind in (None, "list"):
        cat = gen_catalog()
        missing = [m for m in ENGINES if engine(m, quiet=True) is None]
        if not cat:
            print("no generators available yet" + (f" (missing: {', '.join(m + '.py' for m in missing)})" if missing else ""))
            return
        by_topic = {}
        for kind, (mod, topic, desc) in cat.items():
            by_topic.setdefault(topic, []).append((kind, mod, desc))
        for t in TOPICS:
            if t in by_topic:
                print(f"{t}  ({TOPICS[t]['group']})")
                for kind, mod, desc in sorted(by_topic[t]):
                    print(f"  {kind:<20} {mod:<9} {desc}")
        if missing:
            print(f"(not available yet: {', '.join(m + '.py' for m in missing)})")
        for mod, kind in sorted(SHADOWED):
            print(f"(note: {mod}.py also has a kind '{kind}'; gen:{kind}:SEED means the "
                  f"{cat[kind][0]}.py one - same rule as grade.py)")
        print("\nstudy gen KIND [--seed S]  ->  id gen:KIND:SEED   (answer: study answer ID · check: study grade ID · "
              "solution: study solve ID)")
        return
    cat = gen_catalog()
    if args.kind not in cat:
        sys.exit(f"unknown kind {args.kind!r}; see `study gen list`")
    seed = args.seed if args.seed is not None else random.randrange(10 ** 5, 10 ** 6)
    gid = f"gen:{args.kind}:{seed}"
    q = generate_question(gid)
    print(f"Problem id: {gid}   [{q.get('topic')}]\n")
    print_question(q, answer=False, header=False)


def cmd_solve(args):
    try:
        kind, seed = parse_gen(args.id)
    except ValueError as e:
        sys.exit(str(e))
    hit = gen_catalog().get(kind)
    if not hit:
        sys.exit(f"unknown generated kind {kind!r} (see `study gen list`)")
    mod = engine(hit[0])
    solve = getattr(mod, "solve", None)
    if solve is None:
        print_question(generate_question(args.id), answer=True)
        return
    out = solve(args.id)
    print(out if isinstance(out, str) else json.dumps(out, indent=2, ensure_ascii=False))


# ---------------------------------------------------------------- validate

def _check_figures(where, figs, problems):
    for f in figs or []:
        if not isinstance(f, dict) or f.get("kind") not in FIGURE_KINDS:
            problems.append(f"{where}: bad figure kind {f.get('kind') if isinstance(f, dict) else f!r}")
        elif f["kind"] == "image" and not str(f.get("src", "")).startswith("material/"):
            problems.append(f"{where}: image figure src should be under material/ (private only)")


def _check_question(q, where, problems, ids):
    for k in ("id", "type", "difficulty", "source", "tags", "points", "prompt", "answer", "rubric"):
        if k not in q:
            problems.append(f"{where}: {q.get('id', '?')} missing {k}")
    qid = q.get("id", "?")
    if q.get("type") not in QTYPES:
        problems.append(f"{where}: {qid} bad type {q.get('type')!r}")
    if q.get("difficulty") not in (1, 2, 3, None):
        problems.append(f"{where}: {qid} difficulty must be 1, 2 or 3")
    if qid in ids:
        problems.append(f"{where}: duplicate id {qid}")
    ids.add(qid)
    _check_figures(f"{where}: {qid}", q.get("figures"), problems)
    parts = q.get("parts") or []
    pids = set()
    for part in parts:
        pid = part.get("id")
        w = f"{where}: {qid}({pid})"
        if not pid or pid in pids:
            problems.append(f"{w}: missing or duplicate part id")
        pids.add(pid)
        if part.get("answer_kind", "text") not in ANSWER_KINDS:
            problems.append(f"{w}: bad answer_kind {part.get('answer_kind')!r}")
        for k in (part.get("check") or {}):
            if k not in CHECK_KEYS:
                problems.append(f"{w}: unknown check key {k!r}")
        _check_figures(w, part.get("figures"), problems)
    if parts and all(p.get("points") is not None for p in parts) and q.get("points") is not None:
        s = sum(p["points"] for p in parts)
        if abs(s - q["points"]) > 1e-9:
            problems.append(f"{where}: {qid} part points {s:g} != question points {q['points']}")


def cmd_validate(args):
    problems, ids = [], set()
    for path in sorted(BANK_DIR.glob("*.json")):
        try:
            data = _read_json(path)
        except (OSError, ValueError) as e:
            problems.append(f"{path.name}: INVALID JSON: {e}")
            continue
        if data.get("topic") not in TOPICS:
            problems.append(f"{path.name}: unknown topic {data.get('topic')!r}")
        counts = {}
        for q in data.get("questions", []):
            _check_question(q, path.name, problems, ids)
            if q.get("topic", data.get("topic")) not in TOPICS:
                problems.append(f"{path.name}: {q.get('id')} unknown topic {q.get('topic')!r}")
            counts[q.get("type")] = counts.get(q.get("type"), 0) + 1
        n_extra = sum(1 for q in data.get("questions", []) if is_extra({"topic": data.get("topic"), **q}))
        print(f"{path.name:<22} {len(data.get('questions', [])):>3} questions ({n_extra} old-final/stretch)  " +
              " ".join(f"{k}:{v}" for k, v in sorted(counts.items(), key=lambda kv: str(kv[0]))))
    for path in sorted(MOCK_DIR.glob("*.json")):
        try:
            m = _read_json(path)
        except (OSError, ValueError) as e:
            problems.append(f"{path.name}: INVALID JSON: {e}")
            continue
        for k in ("id", "minutes", "questions"):
            if k not in m:
                problems.append(f"{path.name}: missing {k}")
        for q in m.get("questions", []):
            _check_question(q, path.name, problems, ids)
            if q.get("topic") not in TOPICS:
                problems.append(f"{path.name}: {q.get('id')} unknown/missing topic {q.get('topic')!r}")
        pts = sum(q.get("points", 0) for q in m.get("questions", []) if not q.get("extra_credit"))
        declared = m.get("points", m.get("total_points"))
        if declared is not None and abs(pts - declared) > 1e-9:
            problems.append(f"{path.name}: POINTS MISMATCH (questions sum to {pts:g}, declared {declared})")
        extra = sum(q.get("points", 0) for q in m.get("questions", []) if is_extra(q))
        print(f"{path.name:<22} {len(m.get('questions', [])):>3} questions  {pts:g} pts "
              f"({extra / pts * 100 if pts else 0:.0f}% old-final/stretch)")
    if not ids:
        print("(no bank/mock questions yet)")
    for pr in problems:
        print("  " + pr)
    rc = 0
    if (TOOLS / "grade.py").exists():
        if grader_has("--selfcheck"):
            dirs = [d for d in ("bank", "mocks") if list((ROOT / d).glob("*.json"))]
            print(f"grade.py --selfcheck {' '.join(dirs)} (every model answer must pass its own check):", flush=True)
            rc = run_tool("grade.py", ["--selfcheck"] + dirs) if dirs else 0
        else:
            print("(grade.py has no --selfcheck)")
    else:
        print("(grade.py not available yet - auto-check specs not verified)")
    ok = not problems and rc == 0
    print("all valid" if ok else "PROBLEMS FOUND")
    sys.exit(0 if ok else 1)


# ---------------------------------------------------------------- setup

def cmd_setup(args):
    import studysetup as su
    a = args.action
    if a == "check":
        print(su.check(load_progress()))
    elif a == "name":
        if not args.arg:
            sys.exit('usage: setup name "Your Name" [--hours H]')
        p = load_progress()
        print(su.set_name(p, " ".join(args.arg), args.hours))
        save_progress(p)
    elif a == "exam":
        p = load_progress()
        if not args.arg:
            print(exam_line(p))
            return
        try:
            print(su.set_exam(p, " ".join(args.arg), args.minutes, args.room))
        except ValueError as e:
            sys.exit(str(e))
        save_progress(p)
    elif a == "import-gradescope":
        p = load_progress()
        print(su.import_gradescope(p, " ".join(args.arg) if args.arg else None))
        save_progress(p)
    elif a == "textbook":
        if not args.arg:
            sys.exit("usage: setup textbook <path to Mano & Ciletti Digital Design 5e PDF>")
        print(su.textbook(" ".join(args.arg)))
    elif a == "material":
        if not args.arg:
            sys.exit("usage: setup material <zip | folder | pdf> [...]")
        print(su.material(args.arg, pages=not args.no_pages))
    elif a == "browser":
        print(su.browser())
    elif a == "allowlist":
        print(su.allowlist())
    elif a == "repo-info":
        print(su.repo_info())


# ---------------------------------------------------------------- showing things on screen (study browser)

FOCUS_DIR = ROOT / ".focus"
VIEWS = FOCUS_DIR / "browser" / "views"


def cmd_focus(args):
    import focus
    if args.action == "start":
        print(focus.start(args.minutes))
    elif args.action == "status":
        print(focus.status_text())
    elif args.action == "end":
        print(focus.end())
    elif args.action == "stop":
        print(focus.stop(args.reason))
    elif args.action == "config":
        print(focus.configure(args.reason or "show", args.value))


def browser_python():
    """Python for the study browser: the repo-local .venv if present (has the GUI packages), else this one."""
    import os
    venv = ROOT / ".venv" / ("Scripts/pythonw.exe" if os.name == "nt" else "bin/python")
    if venv.exists():
        return str(venv)
    if os.name == "nt":
        pyw = Path(sys.executable).with_name("pythonw.exe")
        if pyw.exists():
            return str(pyw)
    return sys.executable


def browser_script():
    """Windows: Edge WebView2 engine (pywebview). Linux/macOS: Qt WebEngine."""
    import os
    name = "studybrowser_win.py" if os.name == "nt" else "studybrowser.py"
    return TOOLS / name


def browser_ready(quiet=False):
    import os
    mod = "webview" if os.name == "nt" else "PyQt6.QtWebEngineWidgets"
    py = browser_python().replace("pythonw.exe", "python.exe")
    if subprocess.run([py, "-c", f"import {mod}, markdown"], capture_output=True).returncode == 0:
        return True
    if quiet:
        return False
    if os.name == "nt":
        print("study browser not installed. Run:  python -m pip install --user uv  then  "
              "uv venv --python 3.12 .venv  and  uv pip install --python .venv/Scripts/python.exe -r requirements-windows.txt")
    else:
        print("study browser not installed. Run:  study setup browser  (python3 -m venv .venv && "
              ".venv/bin/pip install -r requirements.txt)")
    return False


def _browser_running():
    import focus
    pid_file = FOCUS_DIR / "browser.pid"
    try:
        pid = int(pid_file.read_text().strip())
    except (OSError, ValueError):
        return False
    return focus.pid_alive(pid)


def show_in_browser(target, find=None, place="left60", terminal="right40"):
    """Open/steer the study browser to `target` (URL, repo file, or generated page) and lay out windows."""
    import os
    import winplace
    place = None if place in (None, "none") else place
    if _browser_running():
        FOCUS_DIR.mkdir(exist_ok=True)
        cmd = {"open": target, "find": find, "place": place}
        tmp = FOCUS_DIR / "browser_cmd.tmp"
        tmp.write_text(json.dumps(cmd), encoding="utf-8")
        tmp.replace(FOCUS_DIR / "browser_cmd.json")
        how = "steered the open study browser"
    else:
        if not browser_ready():
            print(f"open it yourself: {target}")
            return
        argv = [browser_python(), str(browser_script()), target]
        if place:
            argv += ["--place", place]
        if find:
            argv += ["--find", find]
        kwargs = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if os.name == "nt":
            kwargs["creationflags"] = 0x00000008 | 0x00000200
        else:
            kwargs["start_new_session"] = True
        subprocess.Popen(argv, **kwargs)
        how = "opened the study browser"
    msg = f"{how}: {target or 'idle page'}" + (f" (highlighting '{find}')" if find else "")
    if terminal and terminal != "none" and place:
        msg += "; " + winplace.arrange_terminal(terminal)
    print(msg)


def write_view(name, title, body):
    from pagestyle import page
    VIEWS.mkdir(parents=True, exist_ok=True)
    path = VIEWS / f"{name}.html"
    path.write_text(page(title, body), encoding="utf-8")
    return path


def cmd_browse(args):
    show_in_browser(args.target or "", place=None, terminal=None)


def resolve_notes(name):
    """'kmaps' (topic) | '06' | '06-kmaps' | 'notes/06-kmaps.md' | 'cheatsheet' -> Path or None."""
    if not name:
        return None
    if name in TOPICS:
        return ROOT / TOPICS[name]["notes"]
    p = Path(name)
    for cand in (p, ROOT / p, NOTES_DIR / name, NOTES_DIR / f"{name}.md"):
        if cand.is_file():
            return cand.resolve()
    hits = sorted(NOTES_DIR.glob(f"{name}*.md")) or sorted(NOTES_DIR.glob(f"*{name}*.md"))
    return hits[0] if hits else None


def cmd_notes(args):
    if not args.name:
        files = sorted(NOTES_DIR.glob("*.md"))
        if not files:
            print("no notes yet (notes/*.md)")
        for f in files:
            print(rel(f))
        print("\nstudy notes NAME [--find TEXT]   (NAME = topic id, number prefix like 06, or a file)")
        return
    path = resolve_notes(args.name)
    if path is None or not path.exists():
        sys.exit(f"no notes file for {args.name!r} (study notes lists them)")
    import browser_common as bc
    html_path = bc.render_markdown(path)
    if args.no_open:
        print(f"wrote {rel(html_path)} (from {rel(path)})")
        return
    show_in_browser(str(html_path) + (f"#{args.section}" if args.section else ""), find=args.find,
                    place=args.place, terminal="right40" if args.place != "none" else None)


def cmd_layout(args):
    import winplace
    if args.preset == "study":      # browser left, terminal right
        show_in_browser("", place="left60", terminal="right40")
    elif args.preset == "terminal":  # terminal back to full screen
        print(winplace.arrange_terminal("full"))
    elif args.preset == "board":     # terminal right; the board window takes the left
        print(winplace.arrange_terminal("right40"))


# ---------------------------------------------------------------- text to speech

def _settings():
    p = load_progress()
    return p, p.setdefault("settings", {})


def speak(text):
    """Speak text with the OS voice, without blocking. Returns False if no voice is available."""
    import os
    import shutil
    if not text.strip():
        return True
    if os.name == "nt":
        safe = text.replace("'", "''")
        ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$s.Rate = 1; $s.Speak('{safe}')")
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        return True
    for exe, extra in (("spd-say", ["-r", "10"]), ("espeak-ng", []), ("espeak", []), ("say", [])):
        if shutil.which(exe):
            subprocess.Popen([exe, *extra, text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    return False


def cmd_tts(args):
    p, st = _settings()
    if args.action in ("on", "off"):
        st["tts"] = args.action == "on"
        save_progress(p)
        print(f"text-to-speech {args.action}")
        if args.action == "on" and not speak("Voice on. I'll read out the key takeaways."):
            print("no voice found - Linux: sudo apt install speech-dispatcher (spd-say) or espeak-ng")
    else:
        print(f"text-to-speech is {'on' if st.get('tts') else 'off'}")


def cmd_say(args):
    _, st = _settings()
    if not st.get("tts") and not args.force:
        print("(tts is off - not spoken)")
        return
    print("spoken" if speak(args.text) else "no voice available")


# ---------------------------------------------------------------- CLI

# `study <cmd> ARGS...` forwarded verbatim to an engine's own CLI: cmd -> (module, argv prefix)
FORWARD = {
    "num": ("numsys", []),
    "code": ("numsys", []),
    "bool": ("boolalg", []),
    "circ": ("circuits", []),
    "seq": ("seqlogic", []),
}
FORWARD_HELP = {
    "num": "number systems -> tools/numsys.py: num conv 156.25 --from 10 --to 2 | comp 1010 --kind 2s | "
           "signed 10100001 | add 0111 1110 --bits 4 | range 32",
    "code": "codes -> tools/numsys.py: code bcd 10100001 | ascii TEXT --parity even | gray 1011 | excess3 N | "
            "register BITS | minbits K",
    "bool": "Boolean algebra -> tools/boolalg.py: bool table \"x'z+xy\" | min \"Σ(1,2,3)\" --vars x,y,z [--dc ..] [--pos] "
            "| canon EXPR | equiv E1 E2 | kmap \"Σ(..)\" --vars .. [--show]",
    "circ": "circuits -> tools/circuits.py: circ sim FILE.json | delay FILE.json --gate 5 | build \"(z(x+y)')^x\" "
            "[--show] | mux \"Σ(1,3,4)\" --vars A,B,C --size 4",
    "seq": "sequential logic -> tools/seqlogic.py: seq run diagram.json --input 010110 --start 00",
}


def build_parser():
    ap = argparse.ArgumentParser(prog="study", description="CSCI 160 Final Exam study tracker + tools "
                                 "(docs/ARCHITECTURE.md has the full contract)")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="COMMAND")

    sub.add_parser("status", help="progress dashboard (readiness, 80/20 quiz-vs-stretch split)").set_defaults(func=cmd_status)
    sub.add_parser("topics", help="list topics with weights").set_defaults(func=cmd_topics)
    sub.add_parser("validate", help="schema-check bank/ and mocks/ (+ grade.py --selfcheck)").set_defaults(func=cmd_validate)

    s = sub.add_parser("next", help="pick the next questions (spaced repetition, weakest topics, 80/20)")
    s.add_argument("--n", type=int, default=5)
    s.add_argument("--topic", choices=list(TOPICS))
    s.add_argument("--type", choices=QTYPES)
    s.add_argument("--mode", choices=("mix", "due", "new"), default="mix")
    s.set_defaults(func=cmd_next)

    s = sub.add_parser("show", help="print a question: prompt + parts (add --answer for the grader view)")
    s.add_argument("id", help="bank/mock id or gen:KIND:SEED")
    s.add_argument("--answer", action="store_true")
    s.set_defaults(func=cmd_show)

    s = sub.add_parser("record", help="record a graded attempt: score 0-4")
    s.add_argument("id")
    s.add_argument("score", type=int)
    s.add_argument("--note", help="what went wrong / right")
    s.add_argument("--topic", choices=list(TOPICS), help="topic for generated (gen:...) ids (default: inferred)")
    s.add_argument("--seconds", type=int, help="time taken (default: last `clock stop` for this id, or the board's time)")
    s.set_defaults(func=cmd_record)

    s = sub.add_parser("answer", help="open the Logic Board for a question; BLOCKS until Submit (run in background)")
    s.add_argument("id", help="bank/mock id or gen:KIND:SEED")
    s.add_argument("--minutes", type=float, help="countdown (default: points x exam-minutes/100)")
    s.add_argument("--exam", action="store_true", help="exam mode (no live simulation / helpers)")
    s.add_argument("--fresh", action="store_true", help="start over instead of restoring a previous answer")
    s.add_argument("--resume", help="continue a paused answer (the file the board printed)")
    s.set_defaults(func=cmd_answer)

    s = sub.add_parser("grade", help="auto-check answers/<ID>.json with tools/grade.py (per-part PASS/FAIL/MANUAL)")
    s.add_argument("id")
    s.add_argument("--file", help="answer file (default answers/<ID>.json)")
    s.set_defaults(func=cmd_grade)

    s = sub.add_parser("sheet", help="take a mock on the Logic Board (one question per page); BLOCKS until Submit")
    s.add_argument("id", help="mock id, e.g. mock-1")
    s.add_argument("--resume", help="answers/<mock>-<time>.json of a paused mock to continue")
    s.add_argument("--minutes", type=float, help="override the mock's time limit")
    s.add_argument("--exam", action="store_true", help="exam mode (no live simulation / checks, like paper)")
    s.set_defaults(func=cmd_sheet)

    s = sub.add_parser("view", help="show a question/figure as pictures (Logic Board view), or a URL/notes/material "
                                    "file in the study browser")
    s.add_argument("target", nargs="?", help="question id | gen id | FIGURE.json | URL | notes/06-kmaps.md | "
                                             "material/quizzes/quiz5_160.pdf#page=1")
    s.add_argument("--answer", action="store_true", help="question: show the model answers drawn")
    s.add_argument("--title")
    s.add_argument("--find", help="browser: highlight this text on the page")
    s.add_argument("--section", help="notes: jump to/highlight this heading text")
    s.add_argument("--place", default="left60", help="browser region: left60, left, full, center, ... or none")
    s.add_argument("--terminal", default="right40", help="terminal region (Windows only), or none")
    s.set_defaults(func=cmd_view)

    s = sub.add_parser("snap", help="render a question/figure to PNG (headless) so Claude can Read it")
    s.add_argument("target")
    s.add_argument("out")
    s.add_argument("--answer", action="store_true")
    s.set_defaults(func=cmd_snap)

    s = sub.add_parser("draw", help="blank scratch Logic Board (circuit, kmap, timing, ...); BLOCKS until Submit")
    s.add_argument("--kind", help="circuit (default) | kmap | truthtable | timing | statediagram | statetable | bits | text")
    s.add_argument("--out", help="where to save (default: the board's choice)")
    s.add_argument("--vars", help="variables / inputs, e.g. x,y,z")
    s.add_argument("--prompt", help="a task line shown on top of the board")
    s.set_defaults(func=cmd_draw)

    s = sub.add_parser("gen", help="generated problem: gen KIND [--seed S] | gen list")
    s.add_argument("kind", nargs="?", default="list")
    s.add_argument("--seed", type=int)
    s.set_defaults(func=cmd_gen)

    s = sub.add_parser("solve", help="worked solution of a generated problem: solve gen:KIND:SEED")
    s.add_argument("id")
    s.set_defaults(func=cmd_solve)

    for name, text in FORWARD_HELP.items():
        s = sub.add_parser(name, help=text, add_help=False)
        s.add_argument("rest", nargs=argparse.REMAINDER)

    s = sub.add_parser("notes", help="open a notes file in the study browser with its figures drawn")
    s.add_argument("name", nargs="?", help="topic id (kmaps), number (06), name (cheatsheet) or file")
    s.add_argument("--find")
    s.add_argument("--section", help="heading anchor to jump to")
    s.add_argument("--place", default="left60")
    s.add_argument("--no-open", action="store_true", help="only render the HTML and print its path")
    s.set_defaults(func=cmd_notes)

    s = sub.add_parser("mock", help="mock list | mock show ID [--answers] | mock record ID --scores q1=8,... --minutes M")
    s.add_argument("action", choices=("list", "show", "record"))
    s.add_argument("id", nargs="?")
    s.add_argument("--answers", action="store_true")
    s.add_argument("--scores")
    s.add_argument("--minutes", type=int)
    s.set_defaults(func=cmd_mock)

    s = sub.add_parser("weak", help="track misconceptions: weak add 'text' --topic t | weak resolve N | weak list")
    s.add_argument("action", choices=("add", "resolve", "list"))
    s.add_argument("text", nargs="?", default="")
    s.add_argument("--topic")
    s.set_defaults(func=cmd_weak)

    s = sub.add_parser("style", help="learner profile: style add 'text' --kind works|avoid|pace|pref | retire N | list")
    s.add_argument("action", choices=("add", "retire", "list"))
    s.add_argument("text", nargs="?", default="")
    s.add_argument("--kind", choices=("works", "avoid", "pace", "pref", "other"), default="other")
    s.set_defaults(func=cmd_style)

    s = sub.add_parser("studied", help="mark a topic's notes as studied")
    s.add_argument("topic")
    s.set_defaults(func=cmd_topic)

    s = sub.add_parser("session", help="session start [--minutes N] | session end --summary '...'")
    s.add_argument("action", choices=("start", "end"))
    s.add_argument("--summary")
    s.add_argument("--minutes", type=float, help="planned session length (with start)")
    s.set_defaults(func=cmd_session)

    s = sub.add_parser("clock", help="question timer + session clock: clock start LABEL [--target MIN] | stop | (none)")
    s.add_argument("action", nargs="?", choices=("start", "stop"))
    s.add_argument("label", nargs="?")
    s.add_argument("--target", type=float, help="target minutes for this question")
    s.set_defaults(func=cmd_clock)

    s = sub.add_parser("focus", help="focus mode: focus start --minutes N | status | stop 'reason' | end | "
                                     "config [show|categories a,b|add APP|remove APP|allow APP|unallow APP|on|off]")
    s.add_argument("action", choices=("start", "status", "stop", "end", "config"))
    s.add_argument("reason", nargs="?", default="")
    s.add_argument("value", nargs="?")
    s.add_argument("--minutes", type=int, default=75)
    s.set_defaults(func=cmd_focus)

    s = sub.add_parser("browse", help="open the locked-down study browser (optionally a URL or repo file)")
    s.add_argument("target", nargs="?")
    s.set_defaults(func=cmd_browse)

    s = sub.add_parser("layout", help="arrange windows: layout study | board | terminal")
    s.add_argument("preset", choices=("study", "board", "terminal"))
    s.set_defaults(func=cmd_layout)

    s = sub.add_parser("tts", help="text-to-speech for key takeaways: tts on | off | status")
    s.add_argument("action", choices=("on", "off", "status"))
    s.set_defaults(func=cmd_tts)

    s = sub.add_parser("say", help="speak a short takeaway aloud (only if tts is on)")
    s.add_argument("text")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_say)

    s = sub.add_parser("setup", help="first-time setup: check | name 'NAME' [--hours H] | exam 'YYYY-MM-DD HH:MM' "
                                     "[--minutes M] [--room R] | material ZIP/DIR/PDF... | textbook PDF | browser | "
                                     "allowlist | repo-info | import-gradescope [mistakes.json]")
    s.add_argument("action", choices=("check", "name", "exam", "textbook", "material", "browser", "allowlist",
                                      "repo-info", "import-gradescope"))
    s.add_argument("arg", nargs="*")
    s.add_argument("--hours", type=float, help="name: hours per day available to study")
    s.add_argument("--minutes", type=float, help="exam: length in minutes")
    s.add_argument("--room", help="exam: room")
    s.add_argument("--no-pages", action="store_true", help="material: skip rendering page PNGs")
    s.set_defaults(func=cmd_setup)
    return ap


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in FORWARD:
        mod, prefix = FORWARD[argv[0]]
        rc = forward(mod, prefix + argv[1:])
        if rc:
            sys.exit(rc)
        return
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
