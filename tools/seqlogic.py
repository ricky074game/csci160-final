"""Sequential-logic engine for CSCI 160 (Mano & Ciletti, Digital Design 5e, Chapter 5; stretch topic).

CLI_HELP (python3 tools/seqlogic.py ... ; study.py wraps it as "study seq ..."):
  run DIAGRAM.json --input 010110 [--start 00]   sequence an input string through a state diagram
  table DIAGRAM.json                               state diagram -> state table (present, input, next, output)
  char D|JK|T|SR [--full]                          characteristic table + characteristic equation (Table 5.1)
  excite D|JK|T|SR                                 excitation table (Table 5.12)
  latch nor|nand|d                                 latch function tables (Fig 5.3, 5.4, 5.6)
  analyze --ff "A:D=Ax+Bx" --ff "B:D=A'x" [--out "y=(A+B)x'"] [--inputs x]   state table from input equations
          (JK: --ff "A:J=B,K=Bx'"; T: --ff "A:T=Bx")
  ffcount K                                        flip-flops needed for K states/codes = ceil(log2 K)
  facts                                            short answers (combinational vs sequential, latch vs FF, ...)
  gen list | gen KIND [--seed S] [--json] | solve GEN_ID      kinds: fsm, ffchar, excitation, seqanalyze

Conventions (Mano 5e book pages; PDF page = book page + 18):
  * State diagram figures use the ARCHITECTURE "statediagram" spec. Mealy labels "input/output" ("1/0",
    p.208); several inputs on one arc are comma separated ("00, 11", Fig 5.17). Moore: states carry
    "output" (or ids like "00/0", Fig 5.20b) and arcs carry only the input.
  * run(): the output listed for each step is the output DURING the present state with that input (Mealy,
    p.208); for a Moore machine it is the present state's output.
  * Characteristic equations (p.203): D: Q(t+1) = D; JK: Q(t+1) = JQ' + K'Q; T: Q(t+1) = T ⊕ Q = TQ' + T'Q.
  * SR NOR latch (Fig 5.3, p.193): S = R = 1 is forbidden (Q = Q' = 0); NAND S'R' latch (Fig 5.4): S = R = 0 forbidden.
  * Flip-flops for k states = ceil(log2 k) (26 letters -> 5).
"""

import argparse
import itertools
import json
import os
import random
import sys

CLI_HELP = __doc__
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import circuits  # noqa: E402  (same folder; provides the Boolean expression parser + minimizer)

FF_TYPES = ("D", "JK", "T", "SR")

# ------------------------------------------------------------ flip-flops (Mano 5.4)

CHAR_TABLES = {   # Table 5.1 (p.202) + clocked SR
    "D": {"header": ["D", "Q(t+1)", ""], "rows": [["0", "0", "Reset"], ["1", "1", "Set"]]},
    "JK": {"header": ["J", "K", "Q(t+1)", ""], "rows": [["0", "0", "Q(t)", "No change"], ["0", "1", "0", "Reset"],
                                                         ["1", "0", "1", "Set"], ["1", "1", "Q'(t)", "Complement"]]},
    "T": {"header": ["T", "Q(t+1)", ""], "rows": [["0", "Q(t)", "No change"], ["1", "Q'(t)", "Complement"]]},
    "SR": {"header": ["S", "R", "Q(t+1)", ""], "rows": [["0", "0", "Q(t)", "No change"], ["0", "1", "0", "Reset"],
                                                         ["1", "0", "1", "Set"], ["1", "1", "?", "Forbidden (indeterminate)"]]},
}
CHAR_EQ = {"D": "Q(t+1) = D", "JK": "Q(t+1) = JQ' + K'Q", "T": "Q(t+1) = T ⊕ Q = TQ' + T'Q",
           "SR": "Q(t+1) = S + R'Q   (with SR = 0)"}
CHAR_EXPR = {"D": "D", "JK": "JQ' + K'Q", "T": "TQ' + T'Q", "SR": "S + R'Q"}
FF_INPUTS = {"D": ["D"], "JK": ["J", "K"], "T": ["T"], "SR": ["S", "R"]}

EXCITATION = {    # Table 5.12 (p.241) + D and SR
    "JK": {"header": ["Q(t)", "Q(t+1)", "J", "K"], "rows": [["0", "0", "0", "X"], ["0", "1", "1", "X"],
                                                             ["1", "0", "X", "1"], ["1", "1", "X", "0"]]},
    "T": {"header": ["Q(t)", "Q(t+1)", "T"], "rows": [["0", "0", "0"], ["0", "1", "1"], ["1", "0", "1"], ["1", "1", "0"]]},
    "D": {"header": ["Q(t)", "Q(t+1)", "D"], "rows": [["0", "0", "0"], ["0", "1", "1"], ["1", "0", "0"], ["1", "1", "1"]]},
    "SR": {"header": ["Q(t)", "Q(t+1)", "S", "R"], "rows": [["0", "0", "0", "X"], ["0", "1", "1", "0"],
                                                             ["1", "0", "0", "1"], ["1", "1", "X", "0"]]},
}

LATCH_TABLES = {
    "nor": {"caption": "SR latch with NOR gates (Mano Fig 5.3b)", "header": ["S", "R", "Q", "Q'", ""],
            "rows": [["1", "0", "1", "0", ""], ["0", "0", "1", "0", "(after S = 1, R = 0)"], ["0", "1", "0", "1", ""],
                     ["0", "0", "0", "1", "(after S = 0, R = 1)"], ["1", "1", "0", "0", "(forbidden)"]]},
    "nand": {"caption": "S'R' latch with NAND gates (Mano Fig 5.4b)", "header": ["S", "R", "Q", "Q'", ""],
             "rows": [["1", "0", "0", "1", ""], ["1", "1", "0", "1", "(after S = 1, R = 0)"], ["0", "1", "1", "0", ""],
                      ["1", "1", "1", "0", "(after S = 0, R = 1)"], ["0", "0", "1", "1", "(forbidden)"]]},
    "d": {"caption": "D latch (Mano Fig 5.6b)", "header": ["En", "D", "Next state of Q"],
          "rows": [["0", "X", "No change"], ["1", "0", "Q = 0; reset state"], ["1", "1", "Q = 1; set state"]]},
}


def next_state(ff, q, **inp):
    """Next state of a flip-flop: next_state('JK', 0, J=1, K=0) -> 1. SR with S=R=1 raises ValueError."""
    ff = ff.upper()
    q = int(q)
    g = {k.upper(): int(v) for k, v in inp.items()}
    if ff == "D":
        return g["D"]
    if ff == "T":
        return q ^ g["T"]
    if ff == "JK":
        j, k = g["J"], g["K"]
        return (j & (1 - q)) | ((1 - k) & q)
    if ff == "SR":
        s, r = g["S"], g["R"]
        if s and r:
            raise ValueError("S = R = 1 is not allowed")
        return 1 if s else (0 if r else q)
    raise ValueError("flip-flop type must be one of %s" % ", ".join(FF_TYPES))


def characteristic_table(ff, full=False):
    """Table 5.1 form, or full=True: every input + Q(t) combination -> Q(t+1) (truth-table form)."""
    ff = ff.upper()
    if not full:
        t = CHAR_TABLES[ff]
        return {"header": list(t["header"]), "rows": [list(r) for r in t["rows"]], "equation": CHAR_EQ[ff]}
    ins = FF_INPUTS[ff] + ["Q"]
    rows = []
    for bits in itertools.product((0, 1), repeat=len(ins)):
        env = dict(zip(ins, bits))
        try:
            nq = str(next_state(ff, env["Q"], **{k: env[k] for k in FF_INPUTS[ff]}))
        except ValueError:
            nq = "X"
        rows.append([str(b) for b in bits] + [nq])
    return {"header": ins + ["Q(t+1)"], "rows": rows, "equation": CHAR_EQ[ff]}


def excitation_table(ff):
    t = EXCITATION[ff.upper()]
    return {"header": list(t["header"]), "rows": [list(r) for r in t["rows"]]}


def sr_latch(s, r, q, style="nor"):
    """One settle of an SR latch: returns (Q, Q'). style 'nor' (Fig 5.3) or 'nand' (S'R', Fig 5.4)."""
    s, r, q = int(s), int(r), int(q)
    if style == "nand":
        if s == 0 and r == 0:
            return 1, 1
        if s == 0:
            return 1, 0
        if r == 0:
            return 0, 1
        return q, 1 - q
    if s and r:
        return 0, 0
    if s:
        return 1, 0
    if r:
        return 0, 1
    return q, 1 - q


def d_latch(en, d, q):
    return int(d) if int(en) else int(q)


def ff_count(k):
    """Flip-flops (bits) needed to give k distinct states/codes: ceil(log2 k)."""
    k = int(k)
    if k < 1:
        raise ValueError("need at least one state")
    return (k - 1).bit_length()


FACTS = {
    "combinational_vs_sequential": (
        "A combinational circuit's outputs depend only on the CURRENT inputs (gates, no memory, no feedback). "
        "A sequential circuit has storage elements, so its outputs depend on the current inputs AND the present "
        "state, i.e. on the past sequence of inputs (Mano 5.1-5.2, p.190)."),
    "latch_vs_flipflop": (
        "A latch is level-sensitive: it changes while its enable/control is at the active level (transparent). "
        "A flip-flop is edge-triggered: it changes state only at a clock transition (positive or negative edge) "
        "(Mano 5.3, p.193; 5.4, p.198)."),
    "clock_edges": (
        "Positive edge = the 0 -> 1 (rising) transition of the clock pulse; negative edge = the 1 -> 0 (falling) "
        "transition (Mano Fig 5.10, p.199)."),
    "three_state": (
        "A three-state buffer has logic 0, logic 1 and high impedance (Z): when its control input is disabled the "
        "output is disconnected (behaves like an open circuit), so several outputs can share one line "
        "(Mano 4.11, p.162)."),
    "ff_count": "n flip-flops store n bits = 2^n states; k states need ceil(log2 k) flip-flops (26 letters -> 5).",
    "mealy_vs_moore": (
        "Mealy: outputs depend on the present state AND the inputs (arcs labeled input/output). Moore: outputs "
        "depend only on the present state (output written in the state circle) (Mano 5.5, p.215)."),
    "truth_table_size": "n inputs and m outputs -> 2^n rows and n + m columns (7 inputs, 5 outputs: 128 rows, 12 columns).",
}


# ------------------------------------------------------------ state diagrams / tables

def _parse_state(s):
    """Moore state ids like '00/0' -> ('00', '0')."""
    sid = str(s.get("id"))
    out = s.get("output")
    if out is None and "/" in sid:
        sid, out = sid.split("/", 1)
    return sid.strip(), (None if out is None else str(out).strip())


def parse_label(label):
    """'1/0' -> [('1','0')]; '00, 11' -> [('00',None),('11',None)]; '0,1/1' -> [('0','1'),('1','1')]."""
    res, pending = [], []
    for part in str(label).replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if "/" in part:
            i, o = (x.strip() for x in part.split("/", 1))
            res.extend((p, o) for p in pending)       # '0,1/1': earlier inputs share this output
            pending = []
            res.append((i, o))
        else:
            pending.append(part)
    res.extend((p, None) for p in pending)
    return res


def _expand_input(i):
    """'1X' -> ['10', '11'] (don't-care input bits)."""
    if "X" not in i.upper() and "-" not in i:
        return [i]
    res = [""]
    for ch in i:
        res = [r + c for r in res for c in ("01" if ch in "Xx-" else ch)]
    return res


def transitions(diagram):
    """Transition function {(state, input): (next, output)} from a statediagram figure (raises on conflicts)."""
    states = {}
    for s in diagram.get("states", []):
        sid, out = _parse_state(s)
        states[sid] = out
    tf = {}
    for t in diagram.get("transitions", []):
        frm, to = str(t["from"]).split("/")[0].strip(), str(t["to"]).split("/")[0].strip()
        for inp, out in parse_label(t.get("label", "")):
            if out is None and states.get(frm) is not None:
                out = states[frm]
            for i in _expand_input(inp):
                key = (frm, i)
                if key in tf and tf[key] != (to, out):
                    raise ValueError("state %s has two different arcs for input %s" % (frm, i))
                tf[key] = (to, out)
    return tf


def _state_order(diagram):
    ids = [_parse_state(s)[0] for s in diagram.get("states", [])]
    return sorted(ids) if all(set(i) <= {"0", "1"} for i in ids) else ids


def diagram_to_table(diagram):
    """State table rows [present, input, next, output] sorted like Table 5.2 (present state, then input)."""
    tf = transitions(diagram)
    order = _state_order(diagram)
    rows = []
    for st in order:
        ins = sorted(i for (s, i) in tf if s == st)
        for i in ins:
            nxt, out = tf[(st, i)]
            rows.append([st, i, nxt, "" if out is None else out])
    moore = any(_parse_state(s)[1] is not None for s in diagram.get("states", []))
    return {"header": ["Present state", "Input", "Next state", "Output"], "rows": rows,
            "model": "moore" if moore else ("mealy" if any(r[3] for r in rows) else "none")}


def table_to_diagram(rows, initial=None, positions=None):
    """[present, input, next, output] rows -> statediagram figure (arcs between the same states merged)."""
    states = []
    arcs = {}
    for p, i, n, o in rows:
        for s in (p, n):
            if s not in states:
                states.append(s)
        arcs.setdefault((p, n), []).append("%s/%s" % (i, o) if o not in (None, "") else str(i))
    pos = positions or {}
    default = [(100, 80), (340, 80), (100, 320), (340, 320), (220, 200), (460, 200), (580, 80), (580, 320)]
    fig = {"kind": "statediagram",
           "states": [dict({"id": s}, **({"x": pos[s][0], "y": pos[s][1]} if s in pos else
                                          ({"x": default[k][0], "y": default[k][1]} if k < len(default) else {})))
                      for k, s in enumerate(states)],
           "transitions": [{"from": p, "to": n, "label": ", ".join(lbls)} for (p, n), lbls in arcs.items()]}
    if initial is not None:
        fig["initial"] = initial
    return fig


def run(diagram, inputs, start=None):
    """Apply an input sequence from a start state. inputs: string ('0101', one symbol per bit, or with spaces/commas
    for multi-bit inputs) or list. Returns {"steps":[{"state","input","next","output"}], "states":[visited...],
    "outputs": "concatenated outputs", "final", "lines":[text]}."""
    tf = transitions(diagram)
    width = max((len(i) for (_, i) in tf), default=1)
    if isinstance(inputs, str):
        txt = inputs.replace(",", " ").split()
        if len(txt) == 1 and width > 0 and len(txt[0]) != width:
            s = txt[0]
            txt = [s[k:k + width] for k in range(0, len(s), width)]
        inputs = txt
    state = str(start if start is not None else diagram.get("initial", _state_order(diagram)[0]))
    steps, states, outs = [], [state], []
    lines = ["Start in state %s." % state]
    for k, i in enumerate(inputs):
        if (state, i) not in tf:
            raise ValueError("state %s has no arc for input %s" % (state, i))
        nxt, out = tf[(state, i)]
        steps.append({"state": state, "input": i, "next": nxt, "output": out})
        outs.append(out if out is not None else "")
        lines.append("%2d. state %s, input %s -> output %s, next state %s" % (k + 1, state, i,
                                                                             out if out is not None else "-", nxt))
        state = nxt
        states.append(state)
    output = "".join(outs)
    lines.append("State sequence: %s" % " -> ".join(states))
    lines.append("Output sequence: %s" % output)
    return {"steps": steps, "states": states, "outputs": output, "final": state, "lines": lines}


# ------------------------------------------------------------ analysis of clocked sequential circuits (Mano 5.5)

def parse_ff_spec(text):
    """'A:D=Ax+Bx' | 'A:J=B,K=Bx'' | 'A:T=Bx' -> {"name":"A","type":"D","D":"Ax+Bx"}."""
    name, rest = text.split(":", 1)
    spec = {"name": name.strip()}
    parts = [p for p in rest.split(",") if p.strip()]
    keys = []
    for p in parts:
        k, v = p.split("=", 1)
        k = k.strip().upper()
        spec[k] = v.strip()
        keys.append(k)
    ks = set(keys)
    spec["type"] = "JK" if ks == {"J", "K"} else ("SR" if ks == {"S", "R"} else keys[0])
    return spec


def analyze(spec):
    """State table of a clocked sequential circuit from its flip-flop input equations.
    spec = {"inputs":["x"], "flipflops":[{"name":"A","type":"JK","J":"B","K":"Bx'"}, ...], "outputs":{"y":"AB"}}
    (flip-flops may also be given as 'A:J=B,K=Bx'' strings). Returns rows (Table 5.2/5.4 layout), state equations,
    a statediagram figure and text steps."""
    ffs = [parse_ff_spec(f) if isinstance(f, str) else dict(f) for f in spec["flipflops"]]
    for f in ffs:
        f["type"] = f["type"].upper()
        if f["type"] not in FF_TYPES:
            raise ValueError("flip-flop %s: type must be one of %s" % (f["name"], ", ".join(FF_TYPES)))
    names = [f["name"] for f in ffs]
    inputs = list(spec.get("inputs") or [])
    outputs = dict(spec.get("outputs") or {})
    asts = {}
    for f in ffs:
        for k in FF_INPUTS[f["type"]]:
            asts[(f["name"], k)] = circuits.parse_expr(f[k])
    out_asts = {o: circuits.parse_expr(e) for o, e in outputs.items()}
    if not inputs:
        seen = []
        for a in list(asts.values()) + list(out_asts.values()):
            for v in circuits.expr_vars(a):
                if v not in names and v not in seen:
                    seen.append(v)
        inputs = seen
    allv = names + inputs
    rows, next_min = [], {n: [] for n in names}
    for idx, bits in enumerate(itertools.product((0, 1), repeat=len(allv))):
        env = dict(zip(allv, bits))
        ffin, nxt = {}, []
        for f in ffs:
            vals = {k: circuits.eval_expr(asts[(f["name"], k)], env) for k in FF_INPUTS[f["type"]]}
            for k, v in vals.items():
                ffin[k + f["name"]] = str(v)
            try:
                nq = next_state(f["type"], env[f["name"]], **vals)
            except ValueError:
                nq = "X"
            nxt.append(str(nq))
            if nq == 1:
                next_min[f["name"]].append(idx)
        outv = {o: str(circuits.eval_expr(a, env)) for o, a in out_asts.items()}
        rows.append({"present": "".join(str(env[n]) for n in names),
                     "input": "".join(str(env[i]) for i in inputs),
                     "next": "".join(nxt), "outputs": outv, "ff_inputs": ffin})
    eqs, steps = {}, []
    steps.append("Flip-flop input equations:")
    for f in ffs:
        steps.append("  " + ", ".join("%s%s = %s" % (k, f["name"], circuits.fmt_expr(asts[(f["name"], k)]))
                                      for k in FF_INPUTS[f["type"]]))
    for o, a in out_asts.items():
        steps.append("  output %s = %s" % (o, circuits.fmt_expr(a)))
    steps.append("State equations (substitute into the characteristic equation, p.213):")
    for f in ffs:
        n, t = f["name"], f["type"]
        fx = {k: circuits.fmt_expr(asts[(n, k)]) for k in FF_INPUTS[t]}
        par = {k: (v if len(v) == 1 or v.endswith("'") and len(v) == 2 else "(" + v + ")") for k, v in fx.items()}
        if t == "D":
            sub = fx["D"]
        elif t == "T":
            sub = "%s ⊕ %s" % (par["T"], n)
        elif t == "JK":
            sub = "%s%s' + %s'%s" % (par["J"], n, par["K"], n)
        else:
            sub = "%s + %s'%s" % (par["S"], par["R"], n)
        minimal = circuits.minimize(allv, next_min[n])
        eqs[n] = "%s(t+1) = %s = %s" % (n, sub, minimal) if sub != minimal else "%s(t+1) = %s" % (n, sub)
        steps.append("  " + eqs[n])
    header = ["Present " + "".join(names)] + (["Input " + "".join(inputs)] if inputs else []) + \
        ["Next " + "".join(names)] + (["Output " + "".join(outputs)] if outputs else [])
    table_rows = []
    for r in rows:
        tr = [r["present"]] + ([r["input"]] if inputs else []) + [r["next"]]
        if outputs:
            tr.append("".join(r["outputs"][o] for o in outputs))
        table_rows.append(tr)
    ff_cols = [k + f["name"] for f in ffs for k in FF_INPUTS[f["type"]]]
    diagram = table_to_diagram([[r[0], r[1] if inputs else "", r[2] if inputs else r[1],
                                 (r[3] if inputs else r[2]) if outputs else ""] for r in table_rows],
                               initial="0" * len(names))
    steps.append("State table (%d rows = 2^(m+n), m = %d flip-flops, n = %d inputs):" % (len(rows), len(names), len(inputs)))
    steps.append("  " + " | ".join(header) + (" | " + " ".join(ff_cols) if any(f["type"] != "D" for f in ffs) else ""))
    for r, tr in zip(rows, table_rows):
        extra = (" | " + " ".join(r["ff_inputs"][c].rjust(len(c)) for c in ff_cols)) \
            if any(f["type"] != "D" for f in ffs) else ""
        steps.append("  " + " | ".join(tr) + extra)
    return {"state_vars": names, "inputs": inputs, "outputs": list(outputs), "rows": rows, "header": header,
            "table_rows": table_rows, "ff_columns": ff_cols, "state_equations": eqs, "diagram": diagram,
            "steps": steps}


# ------------------------------------------------------------ checks used by grade.py

def _norm_cell(c):
    s = str(c).strip().replace(" ", "").replace("’", "'").replace("′", "'")
    return "X" if s in ("x", "X", "-", "d") else s


def check_statetable(answer, spec):
    """answer {"header":[...], "rows":[[...]]} vs spec {"statetable": {"rows":[[...]], "key_cols": 2}} (or the inner
    dict). Rows are matched by their first key_cols cells (order does not matter). Returns problems (empty = PASS)."""
    spec = spec.get("statetable", spec)
    k = int(spec.get("key_cols", 2))
    want = {}
    for r in spec["rows"]:
        r = [_norm_cell(c) for c in r]
        want[tuple(r[:k])] = r[k:]
    got = {}
    problems = []
    for r in answer.get("rows", []):
        r = [_norm_cell(c) for c in r]
        if not any(r):
            continue
        key = tuple(r[:k])
        if key in got:
            problems.append("row %s appears twice" % " ".join(key))
        got[key] = r[k:]
    for key, rest in want.items():
        if key not in got:
            problems.append("missing row for %s" % " ".join(key))
        elif got[key][:len(rest)] != rest:
            problems.append("row %s: expected %s, got %s" % (" ".join(key), " ".join(rest),
                                                             " ".join(got[key][:len(rest)]) or "(blank)"))
    for key in got:
        if key not in want:
            problems.append("unexpected row %s" % " ".join(key))
    return problems


def check_statediagram(answer, spec):
    """Compare transition functions (state, input) -> (next, output). spec: {"statediagram": figure} or a figure."""
    spec = spec.get("statediagram", spec)
    problems = []
    try:
        want = transitions(spec)
    except ValueError as e:
        return ["model answer problem: %s" % e]
    try:
        got = transitions(answer)
    except ValueError as e:
        return [str(e)]
    for key, (nxt, out) in sorted(want.items()):
        if key not in got:
            problems.append("state %s has no arc for input %s (expected -> %s%s)" % (
                key[0], key[1], nxt, "" if out is None else " with output %s" % out))
            continue
        gn, go = got[key]
        if gn != nxt:
            problems.append("from %s on input %s the next state should be %s, not %s" % (key[0], key[1], nxt, gn))
        if out is not None and go != out:
            problems.append("from %s on input %s the output should be %s, not %s" % (key[0], key[1], out, go))
    for key in got:
        if key not in want:
            problems.append("extra arc: state %s on input %s" % key)
    return problems


# ------------------------------------------------------------ generators

GEN_KINDS = ["fsm", "ffchar", "excitation", "seqanalyze"]      # "analyze" belongs to circuits.py
TOPIC_OF = {k: "sequential" for k in GEN_KINDS}


def _q(kind, seed, prompt, parts, answer, difficulty=3, figures=None):
    return {"id": "gen:%s:%s" % (kind, seed), "topic": "sequential", "type": "sequential",
            "points": sum(p.get("points", 1) for p in parts), "difficulty": difficulty, "source": "generated",
            "tags": [kind, "stretch"], "prompt": prompt, "figures": figures or [], "parts": parts, "answer": answer,
            "rubric": ["full credit: all parts correct", "partial: method right, one wrong transition"]}


def random_diagram(rng, nstates=4):
    ids = [format(i, "02b") for i in range(nstates)]
    while True:
        rows = []
        for s in ids:
            for i in "01":
                rows.append([s, i, rng.choice(ids), rng.choice("01")])
        # every state reachable from 00, and both outputs occur
        reach, frontier = {"00"}, ["00"]
        while frontier:
            s = frontier.pop()
            for r in rows:
                if r[0] == s and r[2] not in reach:
                    reach.add(r[2])
                    frontier.append(r[2])
        if len(reach) == nstates and len({r[3] for r in rows}) == 2:
            return table_to_diagram(rows, initial="00")


def _gen_fsm(rng, seed):
    d = random_diagram(rng)
    inp = "".join(rng.choice("01") for _ in range(rng.randint(8, 14)))
    r = run(d, inp, "00")
    tbl = diagram_to_table(d)
    parts = [
        {"id": "a", "prompt": "List the sequence of states visited (start state first).", "points": 2,
         "answer_kind": "text", "config": {"lines": 2}, "answer": {"text": " ".join(r["states"])},
         "check": {"text_any": ["".join(r["states"])], "normalize": "bits"}},
        {"id": "b", "prompt": "Give the output sequence.", "points": 2, "answer_kind": "text",
         "config": {"lines": 1}, "answer": {"text": r["outputs"]},
         "check": {"text_any": [r["outputs"]], "normalize": "bits"}},
        {"id": "c", "prompt": "Write the state table of the diagram.", "points": 2, "answer_kind": "statetable",
         "config": {"header": tbl["header"], "rows": len(tbl["rows"])}, "answer": {"header": tbl["header"], "rows": tbl["rows"]},
         "check": {"statetable": {"rows": tbl["rows"], "key_cols": 2}}},
    ]
    prompt = ("Determine the state transitions and output sequence that will be generated when an input sequence of "
              "%s is applied to the circuit and it is initially in the state 00. (Final s25 extra credit, Mano Fig 5.16.)"
              % inp)
    return _q("fsm", seed, prompt, parts, "\n".join(r["lines"]), figures=[d])


def _gen_ffchar(rng, seed):
    ff = rng.choice(["D", "JK", "T", "JK"])
    full = characteristic_table(ff, full=True)
    ins = full["header"][:-1]
    col = [int(r[-1]) for r in full["rows"]]
    parts = [
        {"id": "a", "prompt": "Complete the characteristic table of a %s flip-flop (next state Q(t+1) for every input "
         "combination and present state Q)." % ff, "points": 2, "answer_kind": "truthtable",
         "config": {"inputs": ins, "outputs": ["Q(t+1)"], "editable_headers": False},
         "answer": {"inputs": ins, "outputs": ["Q(t+1)"], "rows": [[r[-1]] for r in full["rows"]]},
         "check": {"rows": {"Q(t+1)": col}}},
        {"id": "b", "prompt": "Write the characteristic equation Q(t+1) = ...", "points": 1, "answer_kind": "expr",
         "config": {"vars": ins, "label": "Q(t+1) ="}, "answer": {"text": CHAR_EXPR[ff]},
         "check": {"equiv": CHAR_EXPR[ff], "vars": ins}},
    ]
    t = CHAR_TABLES[ff]
    ans = "Mano Table 5.1 (p.202):\n" + " ".join(t["header"]) + "\n" + "\n".join(" ".join(r) for r in t["rows"]) + \
        "\nCharacteristic equation (p.203): " + CHAR_EQ[ff]
    return _q("ffchar", seed, "**%s flip-flop** characteristic table and equation (Mano 5.4)." % ff, parts, ans)


def _gen_excitation(rng, seed):
    ff = rng.choice(["JK", "T", "D", "JK"])
    t = excitation_table(ff)
    parts = [{"id": "a", "prompt": "Complete the excitation table of a %s flip-flop (use X for don't care)." % ff,
              "points": 2, "answer_kind": "statetable", "config": {"header": t["header"], "rows": 4},
              "answer": t, "check": {"statetable": {"rows": t["rows"], "key_cols": 2}}}]
    ans = "Mano Table 5.12 (p.241):\n" + " ".join(t["header"]) + "\n" + "\n".join(" ".join(r) for r in t["rows"])
    if ff == "JK":
        ans += "\n0->1 needs J = 1 (K = X: set or toggle both work); 1->0 needs K = 1 (J = X)."
    return _q("excitation", seed, "**Excitation table** of a %s flip-flop (Mano 5.8)." % ff, parts, ans)


def _rand_expr(rng, vars_, lits=(1, 2)):
    terms = []
    for _ in range(rng.randint(1, 2)):
        vs = rng.sample(vars_, rng.randint(*lits))
        terms.append("".join(v + ("'" if rng.random() < 0.35 else "") for v in vs))
    return " + ".join(dict.fromkeys(terms))


def _gen_analyze(rng, seed):
    ftype = rng.choice(["D", "JK", "T"])
    vars_ = ["A", "B", "x"]
    ffs = []
    for n in ("A", "B"):
        f = {"name": n, "type": ftype}
        for k in FF_INPUTS[ftype]:
            f[k] = _rand_expr(rng, vars_)
        ffs.append(f)
    out = {"y": _rand_expr(rng, vars_)} if rng.random() < 0.7 else {}
    a = analyze({"inputs": ["x"], "flipflops": ffs, "outputs": out})
    eqtext = "; ".join(", ".join("%s%s = %s" % (k, f["name"], f[k]) for k in FF_INPUTS[ftype]) for f in ffs)
    if out:
        eqtext += "; y = %s" % out["y"]
    parts = [{"id": "a", "prompt": "Derive the state table.", "points": 3, "answer_kind": "statetable",
              "config": {"header": a["header"], "rows": len(a["table_rows"])},
              "answer": {"header": a["header"], "rows": a["table_rows"]},
              "check": {"statetable": {"rows": a["table_rows"], "key_cols": 2}}},
             {"id": "b", "prompt": "Draw the state diagram.", "points": 2, "answer_kind": "statediagram",
              "config": {"states": ["00", "01", "10", "11"]}, "answer": a["diagram"],
              "check": {"statediagram": a["diagram"]}}]
    return _q("seqanalyze", seed, "A clocked sequential circuit has two %s flip-flops A and B, input x%s and the input "
              "equations %s. (Mano 5.5.)" % (ftype, " and output y" if out else "", eqtext), parts,
              "\n".join(a["steps"]))


_GENS = {"fsm": _gen_fsm, "ffchar": _gen_ffchar, "excitation": _gen_excitation, "seqanalyze": _gen_analyze}


def generate(kind, seed=None):
    if kind not in _GENS:
        raise ValueError("unknown kind %r (kinds: %s)" % (kind, ", ".join(GEN_KINDS)))
    if seed is None:
        seed = random.randint(1, 99999)
    return _GENS[kind](random.Random("seq:%s:%s" % (kind, seed)), seed)


def solve(gen_id):
    parts = gen_id.split(":")
    if len(parts) != 3 or parts[0] != "gen":
        raise ValueError("expected gen:KIND:SEED, got %r" % gen_id)
    q = generate(parts[1], parts[2])
    lines = [q["answer"], ""]
    for p in q["parts"]:
        a = p["answer"]
        if "text" in a:
            lines.append("(%s) %s" % (p["id"], a["text"]))
        elif "rows" in a and "header" in a:
            lines.append("(%s) %s" % (p["id"], " | ".join(a["header"])))
            lines.extend("    " + " | ".join(r) for r in a["rows"])
        elif "rows" in a:
            lines.append("(%s) Q(t+1) column: %s" % (p["id"], " ".join(r[0] for r in a["rows"])))
        else:
            lines.append("(%s) see diagram (%d arcs)" % (p["id"], len(a.get("transitions", []))))
    return "\n".join(lines)


# ------------------------------------------------------------ CLI

def _table(t):
    return "\n".join([" | ".join(t["header"])] + [" | ".join(r) for r in t["rows"]])


def main(argv=None):
    ap = argparse.ArgumentParser(prog="seqlogic.py", description="Sequential logic (Mano ch. 5). See CLI_HELP.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("run")
    p.add_argument("file")
    p.add_argument("--input", required=True)
    p.add_argument("--start")
    p = sub.add_parser("table")
    p.add_argument("file")
    p = sub.add_parser("char")
    p.add_argument("ff")
    p.add_argument("--full", action="store_true")
    p = sub.add_parser("excite")
    p.add_argument("ff")
    p = sub.add_parser("latch")
    p.add_argument("kind", choices=["nor", "nand", "d"])
    p = sub.add_parser("analyze")
    p.add_argument("--ff", action="append", required=True)
    p.add_argument("--out", action="append", default=[])
    p.add_argument("--inputs")
    p = sub.add_parser("ffcount")
    p.add_argument("k", type=int)
    sub.add_parser("facts")
    p = sub.add_parser("gen")
    p.add_argument("kind")
    p.add_argument("--seed")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("solve")
    p.add_argument("gen_id")
    a = ap.parse_args(argv)
    c = a.cmd
    if c is None:
        print(CLI_HELP)
    elif c in ("run", "table"):
        path = a.file
        if not os.path.exists(path):
            path = os.path.join(os.path.dirname(HERE), "figures", path if path.endswith(".json") else path + ".json")
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if c == "run":
            print("\n".join(run(d, a.input, a.start)["lines"]))
        else:
            print(_table(diagram_to_table(d)))
    elif c == "char":
        t = characteristic_table(a.ff, a.full)
        print(_table(t))
        print(t["equation"])
    elif c == "excite":
        print(_table(excitation_table(a.ff)))
    elif c == "latch":
        t = LATCH_TABLES[a.kind]
        print(t["caption"])
        print(_table(t))
    elif c == "analyze":
        spec = {"flipflops": a.ff, "outputs": dict(o.split("=", 1) for o in a.out)}
        if a.inputs:
            spec["inputs"] = a.inputs.split(",")
        print("\n".join(analyze(spec)["steps"]))
    elif c == "ffcount":
        print("%d states need %d flip-flops (2^%d = %d >= %d)" % (a.k, ff_count(a.k), ff_count(a.k),
                                                                 2 ** ff_count(a.k), a.k))
    elif c == "facts":
        for k, v in FACTS.items():
            print("%s:\n  %s\n" % (k, v))
    elif c == "gen":
        if a.kind == "list":
            print("\n".join(GEN_KINDS))
            return 0
        q = generate(a.kind, a.seed)
        if a.json:
            print(json.dumps(q, indent=1, ensure_ascii=False))
        else:
            print(q["id"])
            print(q["prompt"])
            for p in q["parts"]:
                print("(%s) %s" % (p["id"], p["prompt"]))
    elif c == "solve":
        print(solve(a.gen_id))
    return 0


if __name__ == "__main__":
    sys.exit(main())
