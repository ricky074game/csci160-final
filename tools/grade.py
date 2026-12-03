#!/usr/bin/env python3
"""Auto-checker: a student's answers/<ID>.json against the question's per-part "check" specs
(docs/ARCHITECTURE.md "Auto-check specs"). Verdicts are evidence for Claude's 0-4 score, not the grade.

Normalisation is forgiving the way a human grader is:
  * expressions: any notation the parser accepts (x' x′ ~x, ⊕/^, spaces, term order, F = ...), Σ/Π shorthand
    counts as the canonical form; equality is by truth table (don't-cares ignored);
  * bits: spaces, (1100)2, 1100₂, 0b1100 are the same; when the check gives "width" and the student dropped
    leading 0's of a value that starts with 0, it PASSes with a note (write all n bits);
  * numbers: +/−/-, commas, (161)10, 161₁₀ are the same; base answers compare by value in that base;
  * ranges: "0 to 2^64 − 1", "0 - 18,446,744,073,709,551,615", "[−2^31, 2^31−1]" compare by the two endpoints;
  * choice: case-insensitive, Y/N accepted; waves: '.' repeats the previous slot.

Extra check keys beyond the contract (documented here, produced by numsys/boolalg generators):
  text_any normalize: "number" | "base" (with "base": r) | "range" | "keywords" (any keyword contained) |
  "groups" (lists of minterm numbers, order-free) ; "width": n for bits ; kmap "target": "zeros" (POS map).
"""

CLI_HELP = """grade.py: auto-check answers against a question's check specs
  grade.py answers/ID.json --question ID | bank/file.json#ID | gen:KIND:SEED
  grade.py answers/ID.json                      (question id taken from the answer file)
  grade.py --selfcheck bank/ [--gen-seeds N]    every model answer must PASS its own check
"""

import argparse
import ast as pyast
import glob
import importlib
import json
import os
import re
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import boolalg  # noqa: E402
import numsys  # noqa: E402

PASS, FAIL, MANUAL = "PASS", "FAIL", "MANUAL"


def _lazy(name):
    try:
        return importlib.import_module(name)
    except Exception:
        return None


# ---------------------------------------------------------------- question lookup

def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _questions_in(data):
    if isinstance(data, dict):
        return data.get("questions", []) or []
    if isinstance(data, list):
        return data
    return []


def gen_modules():
    """Modules with GEN_KINDS/generate: numsys, boolalg, and (if present) circuits, seqlogic."""
    mods = [numsys, boolalg]
    for name in ("circuits", "seqlogic"):
        m = _lazy(name)
        if m is not None and hasattr(m, "GEN_KINDS") and hasattr(m, "generate"):
            mods.append(m)
    return mods


def generate_any(gen_id):
    parts = gen_id.split(":")
    if len(parts) != 3 or parts[0] != "gen":
        raise ValueError(f"bad generated id '{gen_id}' (want gen:KIND:SEED)")
    kind, seed = parts[1], int(parts[2])
    for m in gen_modules():
        if kind in m.GEN_KINDS:
            return m.generate(kind, seed)
    raise ValueError(f"no engine generates kind '{kind}'")


def find_question(ref):
    """'gen:kind:seed' | 'bank/x.json#ID' | 'ID' (searched in bank/*.json and mocks/*.json; a mock id returns
    the whole mock)."""
    if ref.startswith("gen:"):
        return generate_any(ref)
    if "#" in ref:
        path, qid = ref.split("#", 1)
        if not os.path.isabs(path):
            path = os.path.join(ROOT, path) if not os.path.exists(path) else path
        for q in _questions_in(_load_json(path)):
            if q.get("id") == qid:
                return q
        raise KeyError(f"{qid} not found in {path}")
    for pat in ("bank/*.json", "mocks/*.json"):
        for path in sorted(glob.glob(os.path.join(ROOT, pat))):
            try:
                data = _load_json(path)
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and data.get("id") == ref:
                return data
            for q in _questions_in(data):
                if q.get("id") == ref:
                    return q
    raise KeyError(f"question '{ref}' not found in bank/ or mocks/")


# ---------------------------------------------------------------- text normalisation

_SUBS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def _basic(s):
    s = str(s if s is not None else "")
    for a, b in (("−", "-"), ("–", "-"), ("—", "-"), ("′", "'"), ("’", "'"), (" ", " ")):
        s = s.replace(a, b)
    return s.strip()


def norm_bits(s):
    t = _basic(s).replace(" ", "").replace("_", "")
    m = re.fullmatch(r"\(([01.]+)\)(?:2|₂|base2)?", t)
    if m:
        t = m.group(1)
    t = re.sub(r"(₂|_?2|b)$", "", t) if re.fullmatch(r"[01.]+(₂|_2|b)", t) else t
    if t.lower().startswith("0b"):
        t = t[2:]
    return t.upper()


def _superscripts(s):
    def rep(m):
        return "^" + m.group(0).translate(_SUP)
    return re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", rep, s)


def _safe_eval(expr):
    """Evaluate + - * ^ ** ( ) integers/decimals only."""
    e = expr.replace("^", "**").replace("×", "*").replace("·", "*")
    tree = pyast.parse(e, mode="eval")

    def ev(n):
        if isinstance(n, pyast.Expression):
            return ev(n.body)
        if isinstance(n, pyast.Constant) and isinstance(n.value, (int, float)):
            return Fraction(str(n.value))
        if isinstance(n, pyast.UnaryOp) and isinstance(n.op, (pyast.UAdd, pyast.USub)):
            v = ev(n.operand)
            return -v if isinstance(n.op, pyast.USub) else v
        if isinstance(n, pyast.BinOp) and isinstance(n.op, (pyast.Add, pyast.Sub, pyast.Mult, pyast.Pow)):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, pyast.Add):
                return a + b
            if isinstance(n.op, pyast.Sub):
                return a - b
            if isinstance(n.op, pyast.Mult):
                return a * b
            if b.denominator != 1 or abs(b) > 4096:
                raise ValueError("bad exponent")
            return a ** int(b)
        raise ValueError("not arithmetic")

    return ev(tree)


def parse_value(s):
    """'−95', '+161', '(161)10', '161₁₀', '1,024', '2^31 - 1' -> Fraction, or None."""
    t = _superscripts(_basic(s)).translate(_SUBS)
    t = re.sub(r"\s+", " ", t).strip().rstrip(".")
    m = re.fullmatch(r"\((.*)\)\s*(10|ten|base ?10|d)?", t)
    if m and m.group(2):
        t = m.group(1)
    t = re.sub(r"(?<=\d)\s*(10|d)$", "", t) if re.fullmatch(r"[+-]?[\d,]+(\.\d+)?\s*(10|d)", t) and "₁₀" in str(s) else t
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = re.sub(r"(?i)\b(decimal|base\s*10|bits?)\b", "", t).strip()
    if not t:
        return None
    try:
        return _safe_eval(t)
    except (ValueError, SyntaxError, ZeroDivisionError, TypeError):
        return None


def parse_range(s):
    """Two endpoints of a range answer -> (lo, hi) or None."""
    t = _superscripts(_basic(s)).translate(_SUBS)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    t = t.strip().strip("[]{}")
    t = re.sub(r"(?i)^(from|range:?)\s*", "", t)
    pieces = None
    for sep in (r"(?i)\s+(?:to|through|thru|until)\s+", r"\s*(?:\.\.\.|…|\.\.|~)\s*", r"\s*[,;]\s*",
                r"\s+-\s+", r"\s*<=?\s*[a-zA-Z]\s*<=?\s*"):
        ps = re.split(sep, t)
        if len(ps) == 2 and all(p.strip() for p in ps):
            pieces = ps
            break
    if not pieces:
        return None
    lo, hi = parse_value(pieces[0]), parse_value(pieces[1])
    if lo is None or hi is None:
        return None
    return lo, hi


def parse_groups(s):
    """'(0,2,8,10); (5,7)' / '0 2 8 10 | 5 7' / 'm0,m2...' -> set of frozensets."""
    t = _basic(s).replace("m", " ")
    chunks = re.split(r"\)\s*[,;]?\s*\(|[;|\n]|\)\s*\(", t)
    out = set()
    for c in chunks:
        nums = [int(x) for x in re.findall(r"\d+", c)]
        if nums:
            out.add(frozenset(nums))
    return out


def _text_matches(given, accept, how, check):
    """(ok, note) for one accepted text."""
    if how == "bits":
        g, a = norm_bits(given), norm_bits(accept)
        if g == a:
            return True, None
        w = check.get("width")
        if w and len(g) < len(a) == w and a.lstrip("0") and g.lstrip("0") == a.lstrip("0") and g and a[0] == "0":
            return True, f"note: write all {w} bits ({a})"
        return False, None
    if how == "number":
        gv, av = parse_value(given), parse_value(accept)
        if gv is not None and av is not None:
            return gv == av, None
        return _basic(given).replace(" ", "").lower() == _basic(accept).replace(" ", "").lower(), None
    if how == "base":
        base = int(check.get("base", 10))
        a = _basic(accept).replace(" ", "")
        g = _basic(given).replace(" ", "")
        trunc = a.endswith("…") or a.endswith("...")
        if trunc:
            a2 = a.rstrip(".…").upper()
            g2 = g.rstrip(".…").upper()
            g2 = re.sub(r"^\((.*)\)\d*$", r"\1", g2)
            return g2.lstrip("0") == a2.lstrip("0") or g2 == a2, None
        try:
            return numsys.parse_number(g, base) == numsys.parse_number(a, base), None
        except ValueError:
            return False, None
    if how == "range":
        ar = parse_range(accept)
        segs = [parse_range(x) for x in _basic(given).split("=")]
        segs = [x for x in segs if x is not None]
        return bool(segs) and all(x == ar for x in segs), None
    if how == "keywords":
        return accept.lower() in _basic(given).lower(), None
    if how == "groups":
        return parse_groups(given) == parse_groups(accept) and bool(parse_groups(given)), None
    g, a = _basic(given), _basic(accept)
    if how == "case":
        return re.sub(r"\s+", "", g).lower() == re.sub(r"\s+", "", a).lower(), None
    if how == "spaces":
        return re.sub(r"\s+", "", g) == re.sub(r"\s+", "", a), None
    return re.sub(r"\s+", " ", g).lower() == re.sub(r"\s+", " ", a).lower(), None


# ---------------------------------------------------------------- answer extraction

def answer_text(answer):
    if answer is None:
        return None
    if isinstance(answer, str):
        return answer
    if isinstance(answer, (int, float)):
        return str(answer)
    for k in ("text", "expr", "choice", "value"):
        if isinstance(answer.get(k), (str, int, float)):
            return str(answer[k])
    return None


def _vars_for(check, part, question):
    vs = check.get("vars") or (check.get("function") or {}).get("vars") or part.get("config", {}).get("vars") \
        or part.get("config", {}).get("inputs") or (check.get("kmap") or {}).get("vars")
    if vs:
        return boolalg._vars(vs)
    return None


def _function_of(check, part, question):
    """(vars, ones, dontcare) for an 'equiv' or 'function' check."""
    dc = list(check.get("dontcare") or [])
    vs = _vars_for(check, part, question)
    if "function" in check:
        f = check["function"]
        vs = boolalg._vars(f.get("vars")) if f.get("vars") else vs
        return vs, sorted(f.get("minterms", [])), sorted(set(f.get("dontcare", [])) | set(dc))
    exp = check["equiv"]
    f = boolalg.parse_function(exp, vs, dc)
    return f["vars"], f["minterms"], f["dontcare"]


# ---------------------------------------------------------------- circuit helpers

def _tt_outputs(tt, names):
    """Normalise a truth_table result to {output name: [values per row]}."""
    ins, outs, rows = tt.get("inputs", []), tt.get("outputs", []), tt.get("rows", [])
    res = {o: [] for o in outs}
    for r in rows:
        vals = list(r)
        if len(vals) == len(ins) + len(outs):
            vals = vals[len(ins):]
        for o, v in zip(outs, vals):
            res[o].append(str(v))
    return res


def _match_outputs(want, have):
    """Map expected output names to the student's output names (exact, case-insensitive, or the only one)."""
    m = {}
    low = {h.lower(): h for h in have}
    for w in want:
        if w in have:
            m[w] = w
        elif w.lower() in low:
            m[w] = low[w.lower()]
    if len(want) == 1 and len(have) == 1 and not m:
        m[want[0]] = have[0]
    return m


def _constraint_problems(netlist, spec):
    probs = []
    comps = [c for c in netlist.get("components", []) if c.get("type") not in ("IN", "OUT", "CONST")]
    allowed = spec.get("allowed")
    if allowed:
        bad = sorted({c["type"] for c in comps if c["type"] not in allowed})
        if bad:
            probs.append(f"uses {', '.join(bad)}; only {', '.join(allowed)} allowed")
    only = spec.get("only")
    if only:
        bad = sorted({c["type"] for c in comps if c["type"] not in only})
        if bad:
            probs.append(f"uses {', '.join(bad)}; only {', '.join(only)} allowed")
    mx = spec.get("max_gate_inputs")
    if mx:
        wide = [c["id"] for c in comps if int(c.get("n", 2) or 2) > mx and c["type"] in
                ("AND", "OR", "NAND", "NOR", "XOR", "XNOR")]
        if wide:
            probs.append(f"gate(s) {', '.join(wide)} have more than {mx} inputs")
    for t, k in (spec.get("require") or {}).items():
        have = sum(1 for c in comps if c["type"] == t)
        if have != k:
            probs.append(f"needs {k} {t} (found {have})")
    return probs


def simulate_netlist(netlist, inputs):
    """-> ({output: [values]}, problems, used_engine) using circuits.py, else boolalg's basic simulator."""
    circuits = _lazy("circuits")
    if circuits is not None and hasattr(circuits, "truth_table"):
        try:
            tt = circuits.truth_table(netlist, inputs)
            return _tt_outputs(tt, None), [], "circuits"
        except Exception as ex:  # report like a grader would
            return None, [f"circuit cannot be simulated: {ex}"], "circuits"
    try:
        tt = boolalg.simulate(netlist, inputs)
    except NotImplementedError:
        return None, None, None
    except Exception as ex:
        return None, [f"circuit cannot be simulated: {ex}"], "boolalg"
    return _tt_outputs(tt, None), [], "boolalg"


def _expected_vals(exp, inputs):
    """Expected output column (list of '0'/'1'/'X') for an output spec: expression, Σ/Π text,
    {"minterms":[..], "dontcare":[..], "vars":[..]} or a list of values."""
    n = len(inputs)
    if isinstance(exp, list):
        return [str(x).upper() for x in exp]
    if isinstance(exp, dict):
        vs = boolalg._vars(exp.get("vars") or inputs)
        ones, dc = set(exp.get("minterms", [])), set(exp.get("dontcare", []))
    else:
        f = boolalg.parse_function(exp, inputs)
        vs, ones, dc = f["vars"], set(f["minterms"]), set(f["dontcare"])
    if list(vs) != list(inputs):
        # reorder to the question's input order
        idx = [vs.index(v) for v in inputs] if set(vs) == set(inputs) else None
        if idx is None:
            raise ValueError(f"expected function uses {vs}, inputs are {inputs}")
        out = []
        for m in range(1 << n):
            bits = [(m >> (n - 1 - i)) & 1 for i in range(n)]
            mm = 0
            for v in vs:
                mm = mm * 2 + bits[inputs.index(v)]
            out.append("X" if mm in dc else ("1" if mm in ones else "0"))
        return out
    return ["X" if m in dc else ("1" if m in ones else "0") for m in range(1 << n)]


def check_circuit(netlist, spec, inputs):
    """Problems for a circuit answer vs {"outputs": {name: spec}, constraints...}; None = cannot check.
    Uses circuits.check when circuits.py is importable, else boolalg's basic-gate simulator."""
    if not isinstance(netlist, dict) or not netlist.get("components"):
        return ["no circuit drawn"]
    circuits = _lazy("circuits")
    if circuits is not None and hasattr(circuits, "check"):
        spec2 = dict(spec)
        if inputs and not spec2.get("vars"):
            spec2["vars"] = list(inputs)
        try:
            return list(dict.fromkeys(circuits.check(netlist, spec2) or []))
        except Exception as ex:  # noqa: BLE001 - report, do not crash
            return [f"circuit cannot be checked: {ex}"]
    names_in = [c.get("name", c.get("id")) for c in netlist["components"] if c.get("type") == "IN"]
    if inputs:
        low = {n.lower(): n for n in names_in}
        missing = [v for v in inputs if v not in names_in and v.lower() not in low]
        if missing:
            return [f"input(s) {', '.join(missing)} missing (label the inputs {', '.join(inputs)})"]
        sim_inputs = [v if v in names_in else low[v.lower()] for v in inputs]
    else:
        inputs = sim_inputs = names_in
    outs, probs, _engine = simulate_netlist(netlist, sim_inputs)
    if outs is None and probs is None:
        return None
    probs = list(probs or []) + _constraint_problems(netlist, spec)
    if outs is None:
        return probs
    want = spec.get("outputs") or {}
    mp = _match_outputs(list(want), list(outs))
    for name, exp in want.items():
        if name not in mp:
            probs.append(f"output {name} missing (label the output {name})")
            continue
        try:
            exp_vals = _expected_vals(exp, list(inputs))
        except ValueError as ex:
            probs.append(f"bad expected function for {name}: {str(ex).splitlines()[0]}")
            continue
        got = outs[mp[name]]
        bad = [m for m, (a, b) in enumerate(zip(exp_vals, got)) if a != "X" and a != b]
        if bad:
            probs.append(f"output {name} is wrong for input(s) " +
                         ", ".join(format(m, f"0{len(inputs)}b") for m in bad[:8]) + (" ..." if len(bad) > 8 else ""))
    return list(dict.fromkeys(probs))


# ---------------------------------------------------------------- waves

def expand_wave(w):
    out = []
    for c in str(w or ""):
        if c == ".":
            out.append(out[-1] if out else "x")
        elif c in " |":
            continue
        else:
            out.append(c.lower() if c in "XxZz" else c)
    return "".join(out)


# ---------------------------------------------------------------- per-part grading

def grade_part(part, answer, question=None):
    """-> (verdict, [reasons/notes])."""
    check = part.get("check")
    if not check:
        return MANUAL, ["no check"]
    if answer is None or answer == {} or answer == "":
        return FAIL, ["no answer"]
    kind = part.get("answer_kind", "text")
    probs, notes, manual = [], [], []

    if "kmap" in check:
        k = check["kmap"]
        vs = boolalg._vars(k.get("vars") or part.get("config", {}).get("vars") or _vars_for(check, part, question))
        ans = answer if isinstance(answer, dict) else {"expr": str(answer)}
        probs += boolalg.check_kmap(ans, k.get("minterms", []), k.get("dontcare", []), vs,
                                    minimal=k.get("minimal", True), target=k.get("target", "ones"),
                                    check_cells=part.get("config", {}).get("fill", "student") != "given")

    if "equiv" in check or ("function" in check and kind != "circuit"):
        vs, ones, dc = _function_of(check, part, question)
        if kind == "circuit":
            out = check.get("output") or "F"
            r = check_circuit(answer, {"outputs": {out: {"minterms": ones, "dontcare": dc, "vars": vs}}}, vs)
            if r is None:
                manual.append("circuit uses blocks that need circuits.py")
            else:
                probs += r
        elif kind == "truthtable":
            out = check.get("output")
            probs += _check_rows(answer, {out or "": ["1" if m in ones else ("X" if m in dc else "0")
                                                     for m in range(1 << len(vs))]}, part)
        elif kind == "kmap" and "kmap" in check:
            pass  # check_kmap already graded the expression
        else:
            txt = answer.get("expr") if (kind == "kmap" and isinstance(answer, dict)) else answer_text(answer)
            if not txt or not str(txt).strip():
                probs.append("no expression")
            else:
                probs += boolalg.check_expr(str(txt), vs, ones, dc, form=check.get("form"),
                                            literals_max=check.get("literals_max"), terms_max=check.get("terms_max"))
    elif "form" in check or "literals_max" in check or "terms_max" in check:
        txt = answer_text(answer)
        vs = _vars_for(check, part, question)
        if txt:
            try:
                f = boolalg.parse_function(txt, vs)
                probs += boolalg.check_expr(txt, f["vars"], f["minterms"], [], form=check.get("form"),
                                            literals_max=check.get("literals_max"), terms_max=check.get("terms_max"))
            except ValueError as ex:
                probs.append(f"cannot read the expression: {str(ex).splitlines()[0]}")

    if "function" in check and kind == "circuit":
        vs, ones, dc = _function_of(check, part, question)
        out = check.get("output") or "F"
        r = check_circuit(answer, {"outputs": {out: {"minterms": ones, "dontcare": dc, "vars": vs}}}, vs)
        if r is None:
            manual.append("circuit uses blocks that need circuits.py")
        else:
            probs += r

    if "text_any" in check:
        txt = answer_text(answer)
        if txt is None or not str(txt).strip():
            probs.append("no answer")
        else:
            how = check.get("normalize", "")
            ok = False
            for acc in check["text_any"]:
                good, note = _text_matches(str(txt), str(acc), how, check)
                if good:
                    ok = True
                    if note:
                        notes.append(note)
                    break
            if not ok:
                if how == "keywords":
                    probs.append(f"'{txt}' — expected an answer saying it is invalid / not representable")
                else:
                    probs.append(f"'{txt}' is not {check['text_any'][0]}")

    if "choice" in check:
        got = answer.get("choice") if isinstance(answer, dict) else answer
        g = _basic(got).lower()
        w = _basic(check["choice"]).lower()
        if not (g == w or (len(g) >= 1 and w.startswith(g) and g in ("y", "n", "ye")) or
                {"true": "yes", "false": "no"}.get(g) == w):
            probs.append(f"chose '{got}', expected '{check['choice']}'")

    if "registers" in check:
        got = answer.get("registers") if isinstance(answer, dict) else answer
        want = check["registers"]
        if not isinstance(got, list):
            probs.append("no register contents")
        else:
            labels = [r.get("label", "") for r in part.get("config", {}).get("registers", [])]
            for i, w in enumerate(want):
                g = norm_bits(got[i]) if i < len(got) and got[i] is not None else ""
                lab = labels[i] if i < len(labels) and labels[i] else f"register {i + 1}"
                if g != norm_bits(w):
                    probs.append(f"{lab}: {g or 'blank'} should be {w}")

    if "rows" in check:
        probs += _check_rows(answer, check["rows"], part)

    if "circuit" in check:
        spec = check["circuit"]
        inputs = part.get("config", {}).get("inputs") or spec.get("inputs")
        if not inputs and spec.get("vars"):
            inputs = list(spec["vars"])
        if not inputs and spec.get("outputs"):
            allv = set()
            for e in spec["outputs"].values():
                if isinstance(e, dict) and e.get("vars"):
                    inputs = list(e["vars"])
                    break
                if isinstance(e, str):
                    allv |= set(boolalg.parse_function(e)["vars"])
            inputs = inputs or sorted(allv, key=boolalg._natkey)
        r = check_circuit(answer, spec, inputs)
        if r is None:
            manual.append("circuit uses blocks that need circuits.py")
        else:
            probs += r

    if "timing" in check:
        sigs = answer.get("signals", []) if isinstance(answer, dict) else []
        have = {str(s.get("name", "")).strip(): expand_wave(s.get("wave", "")) for s in sigs}
        low = {k.lower(): v for k, v in have.items()}
        for name, want in check["timing"].get("signals", {}).items():
            w = expand_wave(want)
            g = have.get(name, low.get(name.lower()))
            if g is None:
                probs.append(f"signal {name} missing")
                continue
            if len(g) != len(w):
                probs.append(f"signal {name}: {len(g)} slots drawn, {len(w)} expected")
                continue
            bad = [i + 1 for i, (a, b) in enumerate(zip(w, g)) if a not in "x" and a != b]
            if bad:
                probs.append(f"signal {name} wrong in slot(s) {', '.join(map(str, bad))} (expected {w}, got {g})")

    for key in ("statetable", "statediagram"):
        if key in check:
            seq = _lazy("seqlogic")
            fn = None
            if seq is not None:
                fn = getattr(seq, "check_" + key, None) or getattr(seq, "check", None)
            if fn is None:
                manual.append(f"{key} check needs seqlogic.py")
            else:
                try:
                    r = fn(answer, check[key]) if fn.__name__ != "check" else fn(key, answer, check[key])
                    probs += list(r or [])
                except Exception as ex:
                    manual.append(f"{key} check failed: {ex}")

    if probs:
        return FAIL, list(dict.fromkeys(probs))
    if manual:
        return MANUAL, manual
    return PASS, notes


def _check_rows(answer, want_rows, part):
    probs = []
    if not isinstance(answer, dict) or "rows" not in answer:
        return ["no truth table"]
    outs = answer.get("outputs") or part.get("config", {}).get("outputs") or []
    ins = answer.get("inputs") or part.get("config", {}).get("inputs") or []
    rows = answer["rows"]
    for name, want in want_rows.items():
        if name in outs:
            j = outs.index(name)
        elif name.lower() in [o.lower() for o in outs]:
            j = [o.lower() for o in outs].index(name.lower())
        elif len(outs) <= 1 or not name:
            j = 0
        else:
            probs.append(f"column {name} missing")
            continue
        w = [str(x).upper() for x in want]
        if len(rows) != len(w):
            probs.append(f"{len(rows)} rows; expected {len(w)} (all input combinations in ascending order)")
            continue
        bad = []
        for m, (r, ww) in enumerate(zip(rows, w)):
            vals = list(r)
            if len(vals) == len(ins) + len(outs) and len(ins):
                vals = vals[len(ins):]
            g = str(vals[j] if j < len(vals) else "").strip().upper()
            if ww == "X":
                continue
            if g != ww:
                bad.append(m)
        if bad:
            n = max(1, (len(w) - 1).bit_length())
            probs.append(f"column {name or outs[j] if outs else ''} wrong in row(s) "
                         + ", ".join(format(m, f"0{n}b") for m in bad))
    return probs


# ---------------------------------------------------------------- whole answer files

def _parts_of(q):
    parts = q.get("parts")
    if parts:
        return parts
    return [{"id": "a", "answer_kind": "text", "check": q.get("check"), "answer": q.get("answer")}]


def _answer_for(ans_parts, pid, nparts):
    if not isinstance(ans_parts, dict):
        return None
    if pid in ans_parts:
        return ans_parts[pid]
    if nparts == 1 and len(ans_parts) == 1:
        return next(iter(ans_parts.values()))
    return None


def grade_question(q, ans):
    """-> list of (part id, verdict, reasons)."""
    parts = _parts_of(q)
    ap = ans.get("parts", {}) if isinstance(ans, dict) else {}
    out = []
    for p in parts:
        a = _answer_for(ap, p["id"], len(parts))
        v, r = grade_part(p, a, q)
        out.append((p["id"], v, r))
    return out


def grade_file(ans_path, qref=None):
    ans = _load_json(ans_path)
    qref = qref or ans.get("id") or ans.get("question")
    if not qref:
        raise ValueError("no --question given and the answer file has no id")
    q = find_question(qref)
    results = {}
    if q.get("questions") and not q.get("parts"):
        # a whole mock: answers {"questions": {qid: {"parts": ...}}} or {"parts": {qid: {pid: ...}}}
        per = ans.get("questions") or ans.get("answers") or ans.get("parts") or {}
        for sq in q["questions"]:
            a = per.get(sq["id"], {})
            if "parts" not in a:
                a = {"parts": a}
            for pid, v, r in grade_question(sq, a):
                results[f"{sq['id']}.{pid}"] = (v, r)
    else:
        for pid, v, r in grade_question(q, ans):
            results[pid] = (v, r)
    return q.get("id", qref), results


def format_results(qid, results):
    lines = []
    for pid, (v, r) in results.items():
        if v == PASS:
            lines.append(f"{pid}: PASS" + (f" ({'; '.join(r)})" if r else ""))
        elif v == FAIL:
            lines.append(f"{pid}: FAIL: " + "; ".join(r))
        else:
            lines.append(f"{pid}: MANUAL ({'; '.join(r)})")
    summary = {"id": qid, "parts": {pid: {"verdict": v, "reasons": r} for pid, (v, r) in results.items()},
               "pass": sum(1 for v, _ in results.values() if v == PASS),
               "fail": sum(1 for v, _ in results.values() if v == FAIL),
               "manual": sum(1 for v, _ in results.values() if v == MANUAL)}
    lines.append(json.dumps(summary, ensure_ascii=False))
    return "\n".join(lines)


# ---------------------------------------------------------------- selfcheck

def selfcheck_question(q, where=""):
    """Each part's model answer must PASS its own check. Returns list of failure strings."""
    fails = []
    for p in _parts_of(q):
        if not p.get("check"):
            continue
        if "answer" not in p:
            fails.append(f"{where}{q.get('id')}.{p.get('id')}: has a check but no model answer")
            continue
        try:
            v, r = grade_part(p, p["answer"], q)
        except Exception as ex:  # a broken spec must be reported, not crash the run
            fails.append(f"{where}{q.get('id')}.{p.get('id')}: ERROR {type(ex).__name__}: {ex}")
            continue
        if v == FAIL:
            fails.append(f"{where}{q.get('id')}.{p.get('id')}: model answer FAILS its check: " + "; ".join(r))
    return fails


def selfcheck(dirs, gen_seeds=0, include_mocks=True):
    """Model answers vs their own checks for every question in dirs (+ mocks/), and for gen_seeds seeds of every
    generator kind. Missing directories are skipped (the bank may still be empty). -> (n bank, n gen, failures)."""
    fails, nq = [], 0
    files = []
    for d in dirs:
        d = d if os.path.isabs(d) else os.path.join(ROOT, d) if not os.path.exists(d) else d
        if os.path.isdir(d):
            files += sorted(glob.glob(os.path.join(d, "*.json")))
        elif os.path.isfile(d):
            files.append(d)
    mocks = os.path.join(ROOT, "mocks")
    for f in sorted(glob.glob(os.path.join(mocks, "*.json"))) if include_mocks else []:
        if f not in files:
            files.append(f)
    for f in files:
        try:
            data = _load_json(f)
        except (OSError, ValueError) as ex:
            fails.append(f"{os.path.relpath(f, ROOT)}: cannot load ({ex})")
            continue
        for q in _questions_in(data):
            nq += 1
            fails += selfcheck_question(q, os.path.relpath(f, ROOT) + ": ")
    ng = 0
    for m in gen_modules() if gen_seeds else []:
        for kind in m.GEN_KINDS:
            for s in range(1, gen_seeds + 1):
                ng += 1
                try:
                    q = m.generate(kind, s)
                except Exception as ex:
                    fails.append(f"gen:{kind}:{s}: generate failed: {ex}")
                    continue
                fails += selfcheck_question(q)
    return nq, ng, fails


def main(argv=None):
    ap = argparse.ArgumentParser(prog="grade.py", description=CLI_HELP,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("answers", nargs="?")
    ap.add_argument("--question")
    ap.add_argument("--selfcheck", nargs="*")
    ap.add_argument("--gen-seeds", type=int, default=0)
    a = ap.parse_args(argv)
    if a.selfcheck is not None:
        dirs = a.selfcheck or ["bank"]
        nq, ng, fails = selfcheck(dirs, a.gen_seeds)
        for f in fails:
            print("FAIL " + f)
        print(f"selfcheck: {nq} bank/mock questions, {ng} generated questions, {len(fails)} problem(s)")
        print(json.dumps({"questions": nq, "generated": ng, "failures": len(fails)}))
        return 1 if fails else 0
    if not a.answers:
        ap.print_help()
        return 2
    try:
        qid, res = grade_file(a.answers, a.question)
    except (KeyError, ValueError, OSError) as ex:
        print(f"error: {ex}", file=sys.stderr)
        return 2
    print(format_results(qid, res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
