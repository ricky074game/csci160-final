#!/usr/bin/env python3
"""Boolean algebra engine following Mano & Ciletti, *Digital Design* 5th ed., Chapters 2-3
(printed page numbers; PDF page = printed page + 18).

Conventions (and where they come from):
  * Notation (ARCHITECTURE.md): prime x' (also x′ ~x !x ¬x x̄), AND by juxtaposition (xy, x·y, x*y, x&y),
    OR + or |, XOR ⊕ or ^, XNOR ⊙, parentheses, constants 0 1. Variables are ONE letter plus optional digits
    (A0, x1); "xyz" is x·y·z. Precedence (Mano 2.4 "parentheses, NOT, AND, OR"; XOR placed between AND and
    OR): NOT > AND > XOR/XNOR > OR. A leading "F =" or "F(x,y,z) =" is ignored.
  * Minterm numbering (2.6, Table 2.3): the FIRST variable is the MSB. Minterm m_j: a variable is primed when
    its bit is 0 (m1 = x'y'z). Maxterm M_j: a variable is primed when its bit is 1 (M1 = x + y + z').
    Truth tables list input combinations in ascending order.
  * Canonical forms (2.6): F = Σ(minterms) = Π(maxterms that are 0); F' has the complementary lists.
  * Complement (2.5, Example 2.2): DeMorgan / "take the dual and complement each literal". Dual: swap AND/OR
    and 0/1 (2.3). The dual of XOR is XNOR.
  * K-maps (3.2-3.3, Figs 3.3, 3.8): 2-var rows x / cols y; 3-var rows x, cols yz in Gray order 00 01 11 10;
    4-var rows wx and cols yz, both Gray order. A group is a 2^k rectangle on the torus (wraparound, four
    corners) of 1 / X cells; a prime implicant is a group that cannot be doubled (3.3 "Prime Implicants").
  * Minimal SOP = fewest product terms, then fewest literals (3.3: all minterms covered, number of terms
    minimised, no redundant terms). All tied minimal solutions are listed (Fig 3.11 gives four).
    Minimal POS (3.4, Example 3.7): group the 0's to get F' in SOP, complement -> F in POS.
    Don't-cares (3.5, Example 3.8) may be used in groups but never need to be covered.
  * NAND/NOR (3.6-3.7): two-level NAND from the minimal SOP (procedure after Example 3.9: a NAND per product
    term of >= 2 literals; a single uncomplemented literal needs an inverter = NAND with tied inputs; a
    complemented single literal goes straight to the output NAND). NOR-NOR from the minimal POS (dual).
    The netlist schema has no 1-input NAND, so an inverter is a 2-input NAND (or NOR) with both inputs tied.
    Complemented inputs are NOT assumed available: x' is produced by an inverter.
"""

CLI_HELP = """boolalg.py: Mano Ch 2-3 engine (study bool ...)
  table "x'z + xy" [--vars x,y,z]                  truth table, minterms, maxterms
  canon "x'z + xy" | canon "Σ(1,3,5)" --vars x,y,z    Σ / Π shorthand and expanded canonical forms
  min "Σ(1,2,3)" --vars x,y,z [--dc 0,4] [--pos]     minimal SOP (all solutions) / POS with K-map steps
  kmap "Σ(0,2,8,10)" --vars w,x,y,z [--dc ...] [--groups "0,2,8,10;5,7"] [--show]
  read --vars A,B,C,D --groups "0,2,8,10;1,3" [--dc 1]   expression from given groups (Quiz 6 Q1)
  equiv "E1" "E2" [--vars ...] [--dc ...]          same function?
  comp "EXPR" | dual "EXPR"                         complement (DeMorgan) / dual
  net "(z(x+y)')^x" [--style direct|and-or-not|sop|pos|nand|nor] [--max-inputs 2]   netlist JSON
  timing "x + y'" [--vars x,y] [--name A]           timing waves, inputs in ascending order
  gen KIND [--seed S] | gen list | solve gen:KIND:SEED
"""

import argparse
import itertools
import json
import random
import re
import sys

PRIME_U = "′"


class BoolSyntaxError(ValueError):
    """Parse error with a caret line pointing at the problem."""


# ---------------------------------------------------------------- tokenizer / parser

_NOT_PRE = set("~!¬")
_PRIMES = set("'′’`´")
_OVERLINES = {"̄", "̅"}
_AND = set("·*&⋅∧.•")
_OR = set("+|∨")
_XOR = set("⊕^")
_XNOR = set("⊙")
_LP = set("([{")
_RP = set(")]}")


def _strip_lhs(s):
    s = s.strip()
    m = re.match(r"^\s*[A-Za-z][A-Za-z0-9]*\s*(\([^()]*\))?\s*=(?!=)", s)
    if m:
        return s[m.end():], m.end()
    return s, 0


def tokenize(s):
    toks = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c.isspace():
            i += 1
            continue
        if c.isalpha() and c.isascii():
            j = i + 1
            while j < n and s[j].isdigit():
                j += 1
            toks.append(("VAR", s[i:j], i))
            i = j
            continue
        if c in "01":
            j = i + 1
            if j < n and s[j].isdigit():
                raise BoolSyntaxError(_caret(s, i, f"'{s[i:j + 1]}' is not a constant (only 0 and 1)"))
            toks.append(("CONST", int(c), i))
            i += 1
            continue
        if c in _OVERLINES:
            toks.append(("PRIME", c, i))
        elif c in _PRIMES:
            toks.append(("PRIME", c, i))
        elif c in _NOT_PRE:
            toks.append(("NOT", c, i))
        elif c in _AND:
            toks.append(("AND", c, i))
        elif c in _OR:
            toks.append(("OR", c, i))
        elif c in _XOR:
            toks.append(("XOR", c, i))
        elif c in _XNOR:
            toks.append(("XNOR", c, i))
        elif c in _LP:
            toks.append(("LP", c, i))
        elif c in _RP:
            toks.append(("RP", c, i))
        else:
            raise BoolSyntaxError(_caret(s, i, f"unexpected character '{c}'"
                                         + (" (variables are single letters, optionally with digits)" if c.isalpha() else "")))
        i += 1
    return toks


def _caret(s, pos, msg):
    return f"{msg}\n  {s}\n  {' ' * pos}^"


class _Parser:
    def __init__(self, s):
        self.s = s
        self.toks = tokenize(s)
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else ("END", None, len(self.s))

    def take(self):
        t = self.peek()
        self.i += 1
        return t

    def error(self, msg, pos=None):
        if pos is None:
            pos = self.peek()[2]
        raise BoolSyntaxError(_caret(self.s, pos, msg))

    def parse(self):
        if not self.toks:
            self.error("empty expression", 0)
        e = self.expr()
        t = self.peek()
        if t[0] != "END":
            if t[0] == "RP":
                self.error("unmatched ')'")
            self.error(f"unexpected '{t[1]}'")
        return e

    def expr(self):
        items = [self.xorterm()]
        while self.peek()[0] == "OR":
            self.take()
            items.append(self.xorterm())
        return _mk("or", items)

    def xorterm(self):
        left = self.term()
        while self.peek()[0] in ("XOR", "XNOR"):
            op = self.take()[0]
            right = self.term()
            if op == "XOR":
                left = _mk("xor", [left, right])
            else:
                left = ("xnor", (left, right))
        return left

    def _starts_factor(self, t):
        return t[0] in ("VAR", "CONST", "NOT", "LP")

    def term(self):
        items = [self.factor()]
        while True:
            t = self.peek()
            if t[0] == "AND":
                self.take()
                if not self._starts_factor(self.peek()):
                    self.error("missing operand after AND")
                items.append(self.factor())
            elif self._starts_factor(t):
                items.append(self.factor())
            else:
                break
        return _mk("and", items)

    def factor(self):
        t = self.peek()
        if t[0] == "NOT":
            self.take()
            return _neg(self.factor())
        e = self.primary()
        while self.peek()[0] == "PRIME":
            self.take()
            e = _neg(e)
        return e

    def primary(self):
        t = self.take()
        if t[0] == "VAR":
            return ("var", t[1])
        if t[0] == "CONST":
            return ("const", t[1])
        if t[0] == "LP":
            if self.peek()[0] == "RP":
                self.error("empty parentheses")
            e = self.expr()
            if self.peek()[0] != "RP":
                self.error("missing ')'" if self.peek()[0] == "END" else f"expected ')' but found '{self.peek()[1]}'")
            self.take()
            return e
        if t[0] == "END":
            self.error("expression ends too early (missing operand)", t[2])
        if t[0] == "PRIME":
            self.error("a prime must follow a variable or ')'", t[2])
        self.error(f"unexpected '{t[1]}' (missing operand?)", t[2])


def _neg(e):
    return ("not", e)


def _mk(op, items):
    if len(items) == 1:
        return items[0]
    flat = []
    for it in items:
        if it[0] == op:
            flat.extend(it[1])
        else:
            flat.append(it)
    return (op, tuple(flat))


def parse(s):
    """Expression text -> AST. AST nodes: ('var', name) ('const', 0|1) ('not', e) ('and', (..)) ('or', (..))
    ('xor', (..)) ('xnor', (a, b)). Raises BoolSyntaxError with a caret message."""
    if isinstance(s, tuple):
        return s
    body, _ = _strip_lhs(str(s))
    # x̄ written with a combining overline right after the letter is a prime
    return _Parser(body).parse()


# ---------------------------------------------------------------- printing

_PREC = {"or": 1, "xor": 2, "xnor": 2, "and": 3, "not": 4, "var": 5, "const": 5}


def to_str(e, uni=False, spaces=True):
    """AST -> Mano notation. uni=True uses ′ for primes. XOR prints as ⊕, XNOR as ⊙."""
    e = parse(e)
    pr = PRIME_U if uni else "'"
    plus = " + " if spaces else "+"

    def f(n, parent=0):
        k = n[0]
        if k == "var":
            return n[1]
        if k == "const":
            return str(n[1])
        if k == "not":
            c = n[1]
            if c[0] in ("var", "const", "not"):
                return f(c, 4) + pr
            return "(" + f(c) + ")" + pr
        if k == "and":
            parts = [f(c, 3) for c in n[1]]
            sep = "·" if any(c[0] == "const" for c in n[1]) else ""
            out = sep.join(parts)
            return out
        if k == "or":
            out = plus.join(f(c, 1) for c in n[1])
            return "(" + out + ")" if parent > 1 else out
        if k in ("xor", "xnor"):
            sym = " ⊕ " if k == "xor" else " ⊙ "
            parts = []
            for c in n[1]:
                s = f(c, 2.5)
                if c[0] == "and":
                    s = "(" + s + ")"       # (z(x + y)′) ⊕ x: clearer, as on Quiz 5
                parts.append(s)
            out = sym.join(parts)
            return "(" + out + ")" if parent > 2 else out
        raise ValueError(n)

    return f(e)


def pretty(s, uni=True):
    return to_str(parse(s), uni=uni)


# ---------------------------------------------------------------- evaluation, tables

def _natkey(v):
    m = re.match(r"([A-Za-z])(\d*)", v)
    return (m.group(1).lower(), m.group(1), int(m.group(2)) if m.group(2) else -1)


def variables(e):
    """Variables of an expression, natural alphabetical order (x before y; A0 before A1)."""
    out = set()

    def walk(n):
        if n[0] == "var":
            out.add(n[1])
        elif n[0] == "not":
            walk(n[1])
        elif n[0] in ("and", "or", "xor", "xnor"):
            for c in n[1]:
                walk(c)

    walk(parse(e))
    return sorted(out, key=_natkey)


def evaluate(e, env):
    """Value (0/1) of an expression for env {var: 0/1}."""
    k = e[0]
    if k == "var":
        if e[1] not in env:
            raise ValueError(f"variable '{e[1]}' is not in the variable list {list(env)}")
        return 1 if env[e[1]] else 0
    if k == "const":
        return e[1]
    if k == "not":
        return 1 - evaluate(e[1], env)
    if k == "and":
        return int(all(evaluate(c, env) for c in e[1]))
    if k == "or":
        return int(any(evaluate(c, env) for c in e[1]))
    if k == "xor":
        return sum(evaluate(c, env) for c in e[1]) % 2
    if k == "xnor":
        return 1 - (evaluate(e[1][0], env) ^ evaluate(e[1][1], env))
    raise ValueError(e)


def _vars(vars_, e=None):
    if vars_ is None:
        return variables(e)
    if isinstance(vars_, str):
        vs = [v.strip() for v in re.split(r"[,\s]+", vars_) if v.strip()]
        if len(vs) == 1 and len(vs[0]) > 1 and not re.fullmatch(r"[A-Za-z]\d+", vs[0]):
            vs = re.findall(r"[A-Za-z]\d*", vs[0])
        return vs
    return list(vars_)


def env_of(m, vars_):
    n = len(vars_)
    return {v: (m >> (n - 1 - i)) & 1 for i, v in enumerate(vars_)}


def minterms(e, vars_=None):
    """Minterm numbers where the expression is 1 (first variable = MSB)."""
    e = parse(e)
    vs = _vars(vars_, e)
    extra = set(variables(e)) - set(vs)
    if extra:
        raise ValueError(f"expression uses {sorted(extra)} which are not in the variables {vs}")
    return [m for m in range(1 << len(vs)) if evaluate(e, env_of(m, vs))]


def maxterms(e, vars_=None):
    e = parse(e)
    vs = _vars(vars_, e)
    ones = set(minterms(e, vs))
    return [m for m in range(1 << len(vs)) if m not in ones]


def truth_table(exprs, vars_=None):
    """{"inputs":[...], "outputs":[...], "rows":[[out values as "0"/"1"], ...]} (figure/answer shape).
    exprs: one expression (output 'F') or a dict name -> expression."""
    if not isinstance(exprs, dict):
        exprs = {"F": exprs}
    asts = {k: parse(v) for k, v in exprs.items()}
    if vars_ is None:
        allv = set()
        for a in asts.values():
            allv |= set(variables(a))
        vs = sorted(allv, key=_natkey)
    else:
        vs = _vars(vars_)
    rows = []
    for m in range(1 << len(vs)):
        env = env_of(m, vs)
        rows.append([str(evaluate(a, env)) for a in asts.values()])
    return {"inputs": vs, "outputs": list(asts), "rows": rows}


def truth_table_text(exprs, vars_=None, dontcare=()):
    tt = truth_table(exprs, vars_)
    vs = tt["inputs"]
    dc = set(dontcare)
    head = " ".join(vs) + " | " + " ".join(tt["outputs"])
    lines = [head, "-" * len(head)]
    for m, r in enumerate(tt["rows"]):
        bits = format(m, f"0{len(vs)}b") if vs else ""
        cells = " ".join(b.rjust(len(v)) for b, v in zip(bits, vs))
        outs = " ".join(("X" if m in dc else x).rjust(len(o)) for x, o in zip(r, tt["outputs"]))
        lines.append(f"{cells} | {outs}    m{m}")
    return "\n".join(lines)


# ---------------------------------------------------------------- canonical forms

def minterm_str(m, vars_, uni=False):
    pr = PRIME_U if uni else "'"
    n = len(vars_)
    return "".join(v + ("" if (m >> (n - 1 - i)) & 1 else pr) for i, v in enumerate(vars_))


def maxterm_str(m, vars_, uni=False, spaces=True):
    pr = PRIME_U if uni else "'"
    n = len(vars_)
    sep = " + " if spaces else "+"
    return "(" + sep.join(v + (pr if (m >> (n - 1 - i)) & 1 else "") for i, v in enumerate(vars_)) + ")"


def canonical_sop(ms, vars_, uni=False):
    ms = sorted(set(ms))
    if not ms:
        return "0"
    return " + ".join(minterm_str(m, vars_, uni) for m in ms)


def canonical_pos(Ms, vars_, uni=False):
    Ms = sorted(set(Ms))
    if not Ms:
        return "1"
    return "".join(maxterm_str(m, vars_, uni) for m in Ms)


def sigma(ms, dc=(), name=None, vars_=None):
    """'F(x, y, z) = Σ(1, 2, 3) + d(0)' style text."""
    s = "Σ(" + ", ".join(str(m) for m in sorted(set(ms))) + ")"
    if dc:
        s += " + d(" + ", ".join(str(m) for m in sorted(set(dc))) + ")"
    if name:
        s = f"{name}({', '.join(vars_)}) = " + s if vars_ else f"{name} = " + s
    return s


def pi(Ms, dc=(), name=None, vars_=None):
    s = "Π(" + ", ".join(str(m) for m in sorted(set(Ms))) + ")"
    if dc:
        s += " · d(" + ", ".join(str(m) for m in sorted(set(dc))) + ")"
    if name:
        s = f"{name}({', '.join(vars_)}) = " + s if vars_ else f"{name} = " + s
    return s


_SPEC_RE = re.compile(r"^\s*(Σm?|∑m?|⌺m?|sum|sigma|m|ΠM?|∏M?|⌸M?|prod|pi|M)\s*\(([\d,\s]*)\)\s*"
                      r"(?:[+,·*]?\s*(?:d|dc|dontcare|don't care)\s*\(([\d,\s]*)\))?\s*$", re.I)


def _nums(s):
    s = s.strip()
    if not s:
        return []
    out = []
    for p in re.split(r"[,\s]+", s):
        if not p:
            continue
        if not p.isdigit():
            raise ValueError(f"'{p}' is not a minterm number")
        out.append(int(p))
    return out


def default_vars(n):
    """Mano's default names: 2 -> x,y; 3 -> x,y,z; 4 -> w,x,y,z; more -> A,B,C,..."""
    if n <= 3:
        return ["x", "y", "z"][3 - n:] if n else []
    if n == 4:
        return ["w", "x", "y", "z"]
    return [chr(ord("A") + i) for i in range(n)]


def is_spec(s):
    body, _ = _strip_lhs(str(s))
    return bool(_SPEC_RE.match(body))


def parse_function(spec, vars_=None, dontcare=()):
    """'Σ(1,2,3)', 'Σm(1,3)+d(0,2)', 'ΠM(0,4)', 'prod(0,4)', 'F(x,y,z) = Σ(...)' or any expression ->
    {"vars": [...], "minterms": [...], "dontcare": [...], "kind": "sigma"|"pi"|"expr"}."""
    s = str(spec).strip()
    head_vars = None
    m = re.match(r"^\s*[A-Za-z][A-Za-z0-9]*\s*\(([^()]*)\)\s*=", s)
    if m:
        head_vars = _vars(m.group(1))
    body, _ = _strip_lhs(s)
    vs = _vars(vars_) if vars_ is not None else head_vars
    dc = sorted(set(dontcare))
    mm = _SPEC_RE.match(body)
    if mm:
        word = mm.group(1).lower()
        nums = _nums(mm.group(2))
        dcs = _nums(mm.group(3)) if mm.group(3) else []
        dc = sorted(set(dc) | set(dcs))
        top = max(nums + dc + [0])
        if vs is None:
            n = max(2, top.bit_length())
            vs = default_vars(n)
        if top >= (1 << len(vs)):
            raise ValueError(f"term {top} is too large for {len(vs)} variables {vs}")
        is_pi = word.startswith(("π", "∏", "⌸", "prod", "pi")) or mm.group(1) == "M" or mm.group(1).upper().startswith("ΠM")
        if is_pi:
            ms = [k for k in range(1 << len(vs)) if k not in nums and k not in dc]
            return {"vars": vs, "minterms": ms, "dontcare": dc, "kind": "pi"}
        return {"vars": vs, "minterms": sorted(set(nums) - set(dc)), "dontcare": dc, "kind": "sigma"}
    e = parse(body)
    vs = vs or variables(e)
    return {"vars": vs, "minterms": [k for k in minterms(e, vs) if k not in dc], "dontcare": dc, "kind": "expr"}


def canonical(spec, vars_=None, dontcare=(), name="F", uni=True):
    """Text with Σ, Π and expanded canonical forms (Mano 2.6) for an expression or Σ/Π spec."""
    f = parse_function(spec, vars_, dontcare)
    vs, ms, dc = f["vars"], f["minterms"], f["dontcare"]
    Ms = [k for k in range(1 << len(vs)) if k not in ms and k not in dc]
    lines = [truth_table_text({name: canonical_sop(ms, vs) if ms else "0"}, vs, dc)]
    lines.append(f"{name} = 1 for minterms {ms} -> sum of minterms:")
    lines.append(f"   {name}({', '.join(vs)}) = {sigma(ms, dc)}")
    lines.append(f"   {name} = {canonical_sop(ms, vs, uni)}")
    lines.append(f"{name} = 0 for {Ms} -> product of maxterms:")
    lines.append(f"   {name}({', '.join(vs)}) = {pi(Ms, dc)}")
    lines.append(f"   {name} = {canonical_pos(Ms, vs, uni)}")
    lines.append(f"Complement: {name}' = {sigma(Ms, dc)} = {pi(ms, dc)}")
    return {"vars": vs, "minterms": ms, "maxterms": Ms, "dontcare": dc,
            "sop": canonical_sop(ms, vs), "pos": canonical_pos(Ms, vs),
            "sigma": sigma(ms, dc), "pi": pi(Ms, dc), "text": "\n".join(lines)}


# ---------------------------------------------------------------- complement, dual, equivalence

def complement(e):
    """DeMorgan complement as an AST (Mano 2.5): swap AND/OR and complement every literal."""
    e = parse(e)
    k = e[0]
    if k == "var":
        return ("not", e)
    if k == "const":
        return ("const", 1 - e[1])
    if k == "not":
        return e[1]
    if k == "and":
        return _mk("or", [complement(c) for c in e[1]])
    if k == "or":
        return _mk("and", [complement(c) for c in e[1]])
    if k == "xor":
        a = e[1][0]
        rest = e[1][1:]
        b = rest[0] if len(rest) == 1 else ("xor", rest)
        return ("xnor", (a, b))
    if k == "xnor":
        return ("xor", e[1])
    raise ValueError(e)


def dual(e):
    """Dual (Mano 2.3): interchange AND and OR, 0 and 1; literals unchanged. dual(XOR) = XNOR."""
    e = parse(e)
    k = e[0]
    if k in ("var",):
        return e
    if k == "const":
        return ("const", 1 - e[1])
    if k == "not":
        return ("not", dual(e[1]))
    if k == "and":
        return _mk("or", [dual(c) for c in e[1]])
    if k == "or":
        return _mk("and", [dual(c) for c in e[1]])
    if k == "xor":
        a = dual(e[1][0])
        rest = [dual(c) for c in e[1][1:]]
        b = rest[0] if len(rest) == 1 else ("xor", tuple(rest))
        return ("xnor", (a, b))
    if k == "xnor":
        return ("xor", tuple(dual(c) for c in e[1]))
    raise ValueError(e)


def equivalent(e1, e2, vars_=None, dontcare=()):
    """(same?, [minterms where they differ]) ignoring don't-care minterms. e1/e2 may be Σ/Π specs."""
    if vars_ is None:
        vs = set()
        for e in (e1, e2):
            if is_spec(e):
                f = parse_function(e)
                vs |= set(f["vars"])
            else:
                vs |= set(variables(parse(e)))
        vs = sorted(vs, key=_natkey)
    else:
        vs = _vars(vars_)
    f1 = set(parse_function(e1, vs)["minterms"])
    f2 = set(parse_function(e2, vs)["minterms"])
    dc = set(dontcare)
    diff = sorted((f1 ^ f2) - dc)
    return not diff, diff


# ---------------------------------------------------------------- implicants, Quine-McCluskey

def _popcount(x):
    return bin(x).count("1")


def cube_minterms(cube, n):
    """All minterms of a cube (value, mask); mask bits = eliminated variables."""
    value, mask = cube
    free = [b for b in range(n) if mask >> b & 1]
    base = value & ~mask
    out = []
    for k in range(1 << len(free)):
        m = base
        for j, b in enumerate(free):
            if k >> j & 1:
                m |= 1 << b
        out.append(m)
    return sorted(out)


def cube_literals(cube, n):
    return n - _popcount(cube[1])


def cube_term(cube, vars_, uni=False):
    """Product term of a cube: '1' when every variable is eliminated."""
    value, mask = cube
    n = len(vars_)
    pr = PRIME_U if uni else "'"
    s = ""
    for i, v in enumerate(vars_):
        b = n - 1 - i
        if mask >> b & 1:
            continue
        s += v + ("" if value >> b & 1 else pr)
    return s or "1"


def cube_clause(cube, vars_, uni=False):
    """Sum clause for a cube of F' (POS, Mano 3.4): complement every literal."""
    value, mask = cube
    n = len(vars_)
    pr = PRIME_U if uni else "'"
    lits = []
    for i, v in enumerate(vars_):
        b = n - 1 - i
        if mask >> b & 1:
            continue
        lits.append(v + (pr if value >> b & 1 else ""))
    if not lits:
        return "0"
    return lits[0] if len(lits) == 1 else "(" + " + ".join(lits) + ")"


def cube_of_group(group, n):
    """Minterm list -> cube (value, mask) if it is a subcube (a valid K-map group), else None."""
    g = sorted(set(group))
    if not g or len(g) != len(group):
        return None
    m0 = g[0]
    mask = 0
    for m in g:
        mask |= m ^ m0
    if (1 << _popcount(mask)) != len(g):
        return None
    if set(cube_minterms((m0, mask), n)) != set(g):
        return None
    return (m0 & ~mask, mask)


def prime_implicants(ones, dc, n):
    """Quine-McCluskey: all prime implicants of ones ∪ dc, as cubes (value, mask)."""
    current = {(m, 0) for m in set(ones) | set(dc)}
    primes = set()
    while current:
        nxt = set()
        used = set()
        cl = sorted(current)
        bymask = {}
        for c in cl:
            bymask.setdefault(c[1], []).append(c)
        for mask, cs in bymask.items():
            vals = {c[0] for c in cs}
            for v in vals:
                for b in range(n):
                    if mask >> b & 1 or v >> b & 1:
                        continue
                    w = v | (1 << b)
                    if w in vals:
                        nxt.add((v, mask | (1 << b)))
                        used.add((v, mask))
                        used.add((w, mask))
        primes |= current - used
        current = nxt
    return sorted(primes, key=lambda c: (-_popcount(c[1]), c[0]))


def _order_terms(cubes, ones, n):
    ones = set(ones)
    return sorted(cubes, key=lambda c: (cube_literals(c, n),
                                        -len(set(cube_minterms(c, n)) & ones), cube_minterms(c, n)))


def minimal_covers(ones, dc, n, limit=200000):
    """All minimal covers (fewest terms, then fewest literals) as lists of cubes, plus primes and essentials."""
    ones = sorted(set(ones) - set(dc))
    if not ones:
        return {"solutions": [[]], "primes": [], "essential": []}
    if len(ones) + len(set(dc)) == (1 << n):
        return {"solutions": [[(0, (1 << n) - 1)]], "primes": [(0, (1 << n) - 1)], "essential": [(0, (1 << n) - 1)]}
    primes = prime_implicants(ones, dc, n)
    cover = {p: set(cube_minterms(p, n)) & set(ones) for p in primes}
    primes = [p for p in primes if cover[p]]
    essential = []
    for m in ones:
        cs = [p for p in primes if m in cover[p]]
        if len(cs) == 1 and cs[0] not in essential:
            essential.append(cs[0])
    covered = set()
    for p in essential:
        covered |= cover[p]
    rest = [m for m in ones if m not in covered]
    cand = [p for p in primes if p not in essential and cover[p] & set(rest)]
    sols = []
    if not rest:
        sols = [list(essential)]
    else:
        tried = 0
        for k in range(1, len(cand) + 1):
            for combo in itertools.combinations(cand, k):
                tried += 1
                s = set()
                for p in combo:
                    s |= cover[p]
                if set(rest) <= s:
                    sols.append(list(essential) + list(combo))
                if tried > limit:
                    break
            if sols or tried > limit:
                break
    best = min(sum(cube_literals(c, n) for c in s) for s in sols)
    sols = [_order_terms(s, ones, n) for s in sols if sum(cube_literals(c, n) for c in s) == best]
    return {"solutions": sols, "primes": primes, "essential": essential}


def sop_str(cubes, vars_, uni=False):
    if not cubes:
        return "0"
    return " + ".join(cube_term(c, vars_, uni) for c in cubes)


def pos_str(cubes, vars_, uni=False):
    """F' cubes -> F as a product of sums."""
    if not cubes:
        return "1"
    n = len(vars_)
    cs = sorted(cubes, key=lambda c: (cube_literals(c, n), [b for b in range(n) if not c[1] >> (n - 1 - b) & 1]))
    return "".join(cube_clause(c, vars_, uni) for c in cs)


def minimize(spec, vars_=None, dontcare=(), form="sop"):
    """Minimal SOP (form='sop') or POS (form='pos') of an expression or Σ/Π spec. Returns dict with
    expr (first solution), all (every tied minimal solution), cubes, primes, essential, steps, text."""
    f = parse_function(spec, vars_, dontcare)
    vs, ms, dc = f["vars"], f["minterms"], f["dontcare"]
    n = len(vs)
    target = ms if form == "sop" else [k for k in range(1 << n) if k not in ms and k not in dc]
    res = minimal_covers(target, dc, n)
    if form == "sop":
        alls = [sop_str(s, vs) for s in res["solutions"]]
    else:
        alls = [pos_str(s, vs) for s in res["solutions"]]
    steps = []
    what = "1" if form == "sop" else "0"
    steps.append(f"{'F' if form == 'sop' else 'F′'}: the {what}-cells are {target}" + (f", don't-cares {dc}" if dc else ""))
    steps.append("Prime implicants (largest possible groups of " + ("1/X" if form == "sop" else "0/X") + " cells):")
    for p in res["primes"]:
        mark = "  (essential)" if p in res["essential"] else ""
        steps.append(f"   {cube_term(p, vs, True):<8} = m{cube_minterms(p, n)}{mark}")
    if form == "sop":
        steps.append(f"Minimal sum of products: F = {to_str(alls[0], True)}")
    else:
        steps.append(f"Group the 0's: F′ = {sop_str(res['solutions'][0], vs, True)}")
        steps.append(f"Complement (DeMorgan) -> minimal product of sums: F = {to_str(alls[0], True)}")
    if len(alls) > 1:
        steps.append("Other equally minimal answers: " + "; ".join(to_str(a, True) for a in alls[1:]))
    return {"vars": vs, "minterms": ms, "dontcare": dc, "expr": alls[0], "all": alls,
            "cubes": res["solutions"][0], "solutions": res["solutions"], "primes": res["primes"],
            "essential": res["essential"], "terms": len(res["solutions"][0]),
            "literals": sum(cube_literals(c, n) for c in res["solutions"][0]),
            "steps": steps, "text": "\n".join(steps)}


# ---------------------------------------------------------------- expression shape (used by grade.py)

def _is_literal(n):
    return n[0] == "var" or (n[0] == "not" and n[1][0] == "var")


def sop_terms(e):
    """If e is a sum of products of literals, return list of terms (each a list of literal nodes); else None."""
    e = parse(e)
    terms = e[1] if e[0] == "or" else (e,)
    out = []
    for t in terms:
        if _is_literal(t):
            out.append([t])
        elif t[0] == "and" and all(_is_literal(c) for c in t[1]):
            out.append(list(t[1]))
        elif t[0] == "const":
            out.append([t])
        else:
            return None
    return out


def pos_clauses(e):
    """If e is a product of sums of literals, return list of clauses; else None."""
    e = parse(e)
    clauses = e[1] if e[0] == "and" else (e,)
    out = []
    for c in clauses:
        if _is_literal(c):
            out.append([c])
        elif c[0] == "or" and all(_is_literal(x) for x in c[1]):
            out.append(list(c[1]))
        elif c[0] == "const":
            out.append([c])
        else:
            return None
    return out


def count_literals(e):
    e = parse(e)
    if e[0] == "var":
        return 1
    if e[0] == "const":
        return 0
    if e[0] == "not":
        return count_literals(e[1]) if e[1][0] != "var" else 1
    return sum(count_literals(c) for c in e[1])


# ---------------------------------------------------------------- K-maps

GRAY2 = [0, 1, 3, 2]


def kmap_shape(n):
    return {2: (2, 2), 3: (2, 4), 4: (4, 4)}[n]


def kmap_minterm(r, c, n):
    """Cell (row, col) -> minterm for Mano's 2/3/4-variable maps."""
    if n == 2:
        return 2 * r + c
    if n == 3:
        return 4 * r + GRAY2[c]
    if n == 4:
        return 4 * GRAY2[r] + GRAY2[c]
    raise ValueError("K-maps are for 2, 3 or 4 variables")


def kmap_cell(m, n):
    rows, cols = kmap_shape(n)
    for r in range(rows):
        for c in range(cols):
            if kmap_minterm(r, c, n) == m:
                return r, c
    raise ValueError(f"m{m} is not on a {n}-variable map")


def kmap_labels(vars_):
    n = len(vars_)
    if n == 2:
        return vars_[0], vars_[1], ["0", "1"], ["0", "1"]
    if n == 3:
        return vars_[0], vars_[1] + vars_[2], ["0", "1"], ["00", "01", "11", "10"]
    return vars_[0] + vars_[1], vars_[2] + vars_[3], ["00", "01", "11", "10"], ["00", "01", "11", "10"]


def cells_of(ms, dc=(), n=3, zeros=False):
    """Figure/answer 'cells' dict: minterm -> '1' / 'X' (and '0' if zeros)."""
    cells = {}
    for m in range(1 << n):
        if m in set(dc):
            cells[str(m)] = "X"
        elif m in set(ms):
            cells[str(m)] = "1"
        elif zeros:
            cells[str(m)] = "0"
    return cells


def group_info(group, vars_, ones=None, dc=(), target="ones"):
    """Check one group. Returns {"valid": bool, "problems": [...], "cube": cube|None, "term": str|None,
    "prime": bool|None}. ones/dc (when given) are used to check that the group holds only 1/X cells
    (target='zeros': only 0/X cells) and whether it is a prime implicant."""
    n = len(vars_)
    probs = []
    try:
        g = [int(x) for x in group]
    except (TypeError, ValueError):
        return {"valid": False, "problems": [f"group {group} is not a list of minterm numbers"], "cube": None,
                "term": None, "prime": None}
    bad = [m for m in g if not 0 <= m < (1 << n)]
    if bad:
        probs.append(f"group {g}: {bad} not on a {n}-variable map")
        return {"valid": False, "problems": probs, "cube": None, "term": None, "prime": None}
    if len(set(g)) != len(g):
        probs.append(f"group {g} lists a cell twice")
    size = len(set(g))
    cube = cube_of_group(sorted(set(g)), n)
    if size & (size - 1):
        probs.append(f"group {sorted(set(g))} has {size} cells; a group must have 1, 2, 4, 8 or 16 cells")
    elif cube is None:
        probs.append(f"group {sorted(set(g))} is not a rectangle of adjacent cells (remember the map wraps around)")
    prime = None
    if ones is not None and cube is not None:
        ones_s = set(ones)
        dc_s = set(dc)
        allowed = (ones_s | dc_s) if target == "ones" else (set(range(1 << n)) - ones_s)
        wrong = [m for m in sorted(set(g)) if m not in allowed]
        if wrong:
            kind = "0" if target == "ones" else "1"
            probs.append(f"group {sorted(set(g))} ({cube_term(cube, vars_)}) contains {kind}-cell(s) "
                         + ", ".join(f"m{m}" for m in wrong))
        else:
            prime = True
            for b in range(n):
                if cube[1] >> b & 1:
                    continue
                big = (cube[0] & ~(1 << b), cube[1] | (1 << b))
                if set(cube_minterms(big, n)) <= allowed:
                    prime = False
                    break
    term = cube_term(cube, vars_) if cube is not None else None
    return {"valid": not probs, "problems": probs, "cube": cube, "term": term, "prime": prime}


def read_groups(groups, vars_, target="ones", uni=False):
    """Quiz 6 Q1: the term each group stands for and the resulting expression (SOP, or POS for 0-groups)."""
    vs = _vars(vars_)
    out = []
    for g in groups:
        gi = group_info(g, vs)
        if target == "zeros" and gi["cube"] is not None:
            gi["clause"] = cube_clause(gi["cube"], vs, uni)
        out.append(gi)
    cubes = [g["cube"] for g in out if g["cube"] is not None]
    if target == "ones":
        expr = " + ".join(cube_term(c, vs, uni) for c in cubes) or "0"
    else:
        expr = "".join(cube_clause(c, vs, uni) for c in cubes) or "1"
    return {"groups": out, "expr": expr,
            "problems": [p for g in out for p in g["problems"]]}


def check_kmap(answer, ones, dc, vars_, minimal=True, target="ones", check_cells=True):
    """Grade a K-map answer {"cells":{...}, "groups":[[...]], "expr":"..."}; returns a list of problems
    (empty = correct). target='zeros' grades a POS answer (groups of 0's)."""
    vs = _vars(vars_)
    n = len(vs)
    ones, dc = sorted(set(ones)), sorted(set(dc))
    zeros = [m for m in range(1 << n) if m not in ones and m not in dc]
    probs = []
    cells = answer.get("cells") or {}
    if check_cells and cells:
        for m in range(1 << n):
            want = "1" if m in ones else ("X" if m in dc else "0")
            got = str(cells.get(str(m), cells.get(m, "")) or "").strip().upper()
            got = {"": "0", "D": "X", "-": "X"}.get(got, got)
            if got != want and not (want == "0" and got == ""):
                probs.append(f"cell m{m} should be {want}, not {got or 'blank'}")
    groups = answer.get("groups") or []
    tgt = ones if target == "ones" else zeros
    infos = [group_info(g, vs, ones, dc, target) for g in groups]
    for gi in infos:
        probs.extend(gi["problems"])
    cubes = [gi["cube"] for gi in infos if gi["valid"]]
    covered = set()
    for g in groups:
        try:
            covered |= {int(x) for x in g}
        except (TypeError, ValueError):
            pass
    missing = [m for m in tgt if m not in covered]
    if groups and missing:
        probs.append(f"not covered by any group: " + ", ".join(f"m{m}" for m in missing))
    if not groups and tgt and not answer.get("expr"):
        probs.append("no groups drawn")
    if minimal and groups and not missing and all(gi["valid"] for gi in infos):
        best = minimal_covers(tgt, dc, n)
        bs = best["solutions"][0]
        for gi in infos:
            if gi["prime"] is False:
                probs.append(f"group {cube_minterms(gi['cube'], n)} ({gi['term']}) is not a prime implicant: "
                             "it can be made larger")
        tset = set(tgt)
        for i, c in enumerate(cubes):
            mine = set(cube_minterms(c, n)) & tset
            if not mine:
                probs.append(f"group {cube_minterms(c, n)} covers only don't-cares (redundant)")
                continue
            others = set()
            for j, d in enumerate(cubes):
                if j != i:
                    others |= set(cube_minterms(d, n))
            if mine <= others:
                probs.append(f"group {cube_minterms(c, n)} is redundant (its cells are covered by other groups)")
        if len(cubes) > len(bs):
            probs.append(f"{len(cubes)} groups; the minimum is {len(bs)}")
        elif sum(cube_literals(c, n) for c in cubes) > sum(cube_literals(c, n) for c in bs):
            probs.append("groups are not as large as possible (more literals than the minimal answer)")
    expr = (answer.get("expr") or "").strip()
    if expr:
        probs.extend(check_expr(expr, vs, ones, dc, form=("minimal-sop" if target == "ones" else "minimal-pos")
                                if minimal else None))
    return list(dict.fromkeys(probs))


def check_expr(text, vars_, ones, dc=(), form=None, literals_max=None, terms_max=None):
    """Problems with an expression answer vs a function (ones + don't-cares); [] = correct."""
    vs = _vars(vars_)
    n = len(vs)
    probs = []
    try:
        if is_spec(text):
            f = parse_function(text, vs)
            got = set(f["minterms"])
            ast = None
            kind = f["kind"]
        else:
            ast = parse(text)
            extra = set(variables(ast)) - set(vs)
            if extra:
                return [f"uses variable(s) {sorted(extra)} that are not inputs ({', '.join(vs)})"]
            got = set(minterms(ast, vs))
            kind = "expr"
    except ValueError as ex:
        return [f"cannot read the expression: {str(ex).splitlines()[0]}"]
    dcs = set(dc)
    diff = sorted((got ^ set(ones)) - dcs)
    if diff:
        wrong1 = [m for m in diff if m in got]
        wrong0 = [m for m in diff if m not in got]
        bits = []
        if wrong1:
            bits.append("it is 1 for " + ", ".join(f"m{m}" for m in wrong1) + " (should be 0)")
        if wrong0:
            bits.append("it is 0 for " + ", ".join(f"m{m}" for m in wrong0) + " (should be 1)")
        probs.append("wrong function: " + "; ".join(bits))
        if form and form.startswith("minimal"):
            form = form.split("-", 1)[1]          # minimality is moot for a wrong function
    if form:
        probs.extend(_check_form(text, ast, kind, vs, ones, dc, form))
    if ast is not None:
        if literals_max is not None and count_literals(ast) > literals_max:
            probs.append(f"{count_literals(ast)} literals; at most {literals_max} expected")
        if terms_max is not None:
            t = sop_terms(ast)
            k = len(t) if t is not None else len(ast[1]) if ast[0] == "or" else 1
            if k > terms_max:
                probs.append(f"{k} terms; at most {terms_max} expected")
    return probs


def _check_form(text, ast, kind, vs, ones, dc, form):
    n = len(vs)
    probs = []
    if kind == "sigma":
        if form in ("sop", "canonical-sop"):
            return []
        return [f"written as Σ(...); the question asks for a {form.replace('-', ' ')} expression"] \
            if form.startswith("minimal") or form == "pos" or form == "canonical-pos" else []
    if kind == "pi":
        if form in ("pos", "canonical-pos"):
            return []
        return [f"written as Π(...); the question asks for a {form.replace('-', ' ')} expression"]
    if form in ("sop", "minimal-sop", "canonical-sop"):
        terms = sop_terms(ast)
        if terms is None:
            return ["not a sum of products (expand the parentheses / no XOR)"]
        if form == "canonical-sop":
            for t in terms:
                names = [l[1] if l[0] == "var" else l[1][1] for l in t if l[0] != "const"]
                if sorted(names) != sorted(vs):
                    probs.append(f"term {to_str(_mk('and', t))} is not a minterm (each term needs every variable once)")
                    break
        if form == "minimal-sop":
            best = minimal_covers(ones, dc, n)
            bs = best["solutions"][0]
            lits = sum(1 for t in terms for l in t if l[0] != "const")
            if len(terms) > len(bs):
                probs.append(f"not minimal: {len(terms)} terms, the minimum is {len(bs)} "
                             f"(e.g. {sop_str(bs, vs)})")
            elif lits > sum(cube_literals(c, n) for c in bs):
                probs.append(f"not minimal: {lits} literals, the minimum is {sum(cube_literals(c, n) for c in bs)} "
                             f"(e.g. {sop_str(bs, vs)})")
    elif form in ("pos", "minimal-pos", "canonical-pos"):
        clauses = pos_clauses(ast)
        if clauses is None:
            return ["not a product of sums"]
        if form == "canonical-pos":
            for c in clauses:
                names = [l[1] if l[0] == "var" else l[1][1] for l in c if l[0] != "const"]
                if sorted(names) != sorted(vs):
                    probs.append(f"clause ({to_str(_mk('or', c))}) is not a maxterm (each needs every variable once)")
                    break
        if form == "minimal-pos":
            zeros = [m for m in range(1 << n) if m not in set(ones) and m not in set(dc)]
            bs = minimal_covers(zeros, dc, n)["solutions"][0]
            lits = sum(1 for c in clauses for l in c if l[0] != "const")
            if len(clauses) > len(bs):
                probs.append(f"not minimal: {len(clauses)} factors, the minimum is {len(bs)} (e.g. {pos_str(bs, vs)})")
            elif lits > sum(cube_literals(c, n) for c in bs):
                probs.append(f"not minimal: {lits} literals, the minimum is {sum(cube_literals(c, n) for c in bs)} "
                             f"(e.g. {pos_str(bs, vs)})")
    return probs


def kmap_figure(vars_, ones=(), dc=(), groups=None, zeros=False, blank=False, show_numbers=True,
                caption=None, cell_terms=False):
    """'kmap' FIGURE dict (ARCHITECTURE)."""
    vs = _vars(vars_)
    fig = {"kind": "kmap", "vars": vs, "cells": {} if blank else cells_of(ones, dc, len(vs), zeros),
           "groups": [sorted(g) for g in (groups or [])], "show_minterm_numbers": show_numbers,
           "show_cell_terms": cell_terms, "blank": blank}
    if caption:
        fig["caption"] = caption
    return fig


def kmap_text(vars_, ones=(), dc=(), groups=None, zeros=True, target="ones"):
    """ASCII K-map with m-numbers (Mano layout); group letters a, b, c... marked in the cells."""
    vs = _vars(vars_)
    n = len(vs)
    rows, cols = kmap_shape(n)
    rl, cl, rlabs, clabs = kmap_labels(vs)
    groups = groups or []
    ones, dc = set(ones), set(dc)
    letters = "abcdefghijklmnop"
    w = 9
    lines = [" " * (len(rl) + 2) + cl, rl.rjust(len(rl)) + "  " + " " * 1 + "".join(c.center(w + 1) for c in clabs)]
    sep = " " * (len(rl) + 3) + ("+" + "-" * w) * cols + "+"
    lines.append(sep)
    for r in range(rows):
        cells = []
        for c in range(cols):
            m = kmap_minterm(r, c, n)
            v = "X" if m in dc else ("1" if m in ones else ("0" if zeros else " "))
            gl = "".join(letters[i] for i, g in enumerate(groups) if m in set(int(x) for x in g))
            cells.append(f"{('m' + str(m)):<4}{v}{gl:>4}"[:w].ljust(w))
        lines.append(rlabs[r].rjust(len(rl) + 2) + " |" + "|".join(cells) + "|")
        lines.append(sep)
    for i, g in enumerate(groups):
        gi = group_info(g, vs, sorted(ones), sorted(dc), target)
        if gi["valid"] and target == "zeros":
            desc = f"{gi['term']} in F′  ->  factor {cube_clause(gi['cube'], vs)} of F"
        else:
            desc = gi["term"] if gi["valid"] else "; ".join(gi["problems"])
        lines.append(f"  group {letters[i]}: m{sorted(int(x) for x in g)} -> {desc}")
    return "\n".join(lines)


def kmap_solution_text(spec, vars_=None, dontcare=(), form="sop"):
    """Map + groups + minimal expression, as a model answer."""
    r = minimize(spec, vars_, dontcare, form)
    vs = r["vars"]
    n = len(vs)
    groups = [cube_minterms(c, n) for c in r["cubes"]]
    txt = [kmap_text(vs, r["minterms"], r["dontcare"], groups, target="ones" if form == "sop" else "zeros")]
    txt += r["steps"]
    return {"text": "\n".join(txt), "groups": groups, "expr": r["expr"], "all": r["all"], "min": r}


# ---------------------------------------------------------------- netlists

class _Builder:
    def __init__(self, inputs):
        self.components = []
        self.wires = []
        self.cache = {}
        self.k = 0
        self.inputs = list(inputs)
        for v in self.inputs:
            self.components.append({"id": v, "type": "IN", "name": v})

    def src(self, v):
        if v not in self.inputs:
            raise ValueError(f"'{v}' is not an input")
        return f"{v}.out"

    def const(self, val):
        key = ("CONST", val)
        if key not in self.cache:
            cid = f"c{val}"
            self.components.append({"id": cid, "type": "CONST", "value": val})
            self.cache[key] = f"{cid}.out"
        return self.cache[key]

    def gate(self, typ, ins):
        ins = list(ins)
        key = (typ, tuple(ins) if typ not in ("AND", "OR", "XOR", "NAND", "NOR") else tuple(sorted(ins)))
        if key in self.cache:
            return self.cache[key]
        self.k += 1
        gid = f"g{self.k}"
        comp = {"id": gid, "type": typ}
        if typ in ("NOT", "BUF"):
            if len(ins) != 1:
                raise ValueError("NOT takes one input")
            self.wires.append({"from": ins[0], "to": f"{gid}.in"})
        else:
            comp["n"] = len(ins)
            for i, s in enumerate(ins):
                self.wires.append({"from": s, "to": f"{gid}.in{i}"})
        self.components.append(comp)
        self.cache[key] = f"{gid}.out"
        return f"{gid}.out"

    def output(self, name, src):
        self.components.append({"id": name if name not in self.inputs else f"out_{name}", "type": "OUT", "name": name})
        self.wires.append({"from": src, "to": f"{self.components[-1]['id']}.in"})

    def netlist(self):
        return {"kind": "circuit", "components": self.components, "wires": self.wires}


def _expand_xor(e):
    """Rewrite XOR/XNOR with AND/OR/NOT (x⊕y = xy' + x'y, x⊙y = xy + x'y')."""
    k = e[0]
    if k in ("var", "const"):
        return e
    if k == "not":
        return ("not", _expand_xor(e[1]))
    if k in ("and", "or"):
        return (k, tuple(_expand_xor(c) for c in e[1]))
    if k == "xor":
        acc = _expand_xor(e[1][0])
        for c in e[1][1:]:
            b = _expand_xor(c)
            acc = ("or", (_mk("and", [acc, ("not", b)]), _mk("and", [("not", acc), b])))
        return acc
    if k == "xnor":
        a, b = _expand_xor(e[1][0]), _expand_xor(e[1][1])
        return ("or", (_mk("and", [a, b]), _mk("and", [("not", a), ("not", b)])))
    raise ValueError(e)


def _wide(b, typ, ins, max_inputs):
    """Gate with fan-in limit: AND/OR/XOR become trees; NAND/NOR keep the outer gate and build AND/OR
    sub-trees from double NAND/NOR (stays single-type)."""
    ins = list(ins)
    if not max_inputs or len(ins) <= max_inputs:
        return b.gate(typ, ins)
    mi = max(2, max_inputs)
    if typ in ("AND", "OR", "XOR"):
        while len(ins) > mi:
            ins = [b.gate(typ, ins[i:i + mi]) if len(ins[i:i + mi]) > 1 else ins[i]
                   for i in range(0, len(ins), mi)]
        return b.gate(typ, ins)
    if typ in ("NAND", "NOR"):
        # NAND(a..z) = NAND(AND(chunk1), AND(chunk2), ...) with AND(chunk) = NAND(NAND(chunk), NAND(chunk))
        chunks = [ins[i:i + mi] for i in range(0, len(ins), mi)]
        inner = []
        for ch in chunks:
            if len(ch) == 1:
                inner.append(ch[0])
            else:
                t = _wide(b, typ, ch, mi)
                inner.append(b.gate(typ, [t, t]))
        return _wide(b, typ, inner, mi)
    return b.gate(typ, ins)


def _build_direct(b, e, max_inputs=None):
    k = e[0]
    if k == "var":
        return b.src(e[1])
    if k == "const":
        return b.const(e[1])
    if k == "not":
        return b.gate("NOT", [_build_direct(b, e[1], max_inputs)])
    if k in ("and", "or", "xor"):
        ins = [_build_direct(b, c, max_inputs) for c in e[1]]
        return _wide(b, k.upper(), ins, max_inputs)
    if k == "xnor":
        return b.gate("XNOR", [_build_direct(b, c, max_inputs) for c in e[1]])
    raise ValueError(e)


def _lit_src(b, lit, inv="NOT"):
    """Source for a literal node; complemented literal through an inverter (NOT, or tied NAND/NOR)."""
    if lit[0] == "var":
        return b.src(lit[1])
    if lit[0] == "const":
        return b.const(lit[1])
    s = b.src(lit[1][1])
    if inv == "NOT":
        return b.gate("NOT", [s])
    return b.gate(inv, [s, s])


def _build_two_level(b, kind, cubes, vs, max_inputs=None):
    """kind: 'sop' AND-OR, 'pos' OR-AND (cubes are F' cubes), 'nand' NAND-NAND, 'nor' NOR-NOR."""
    n = len(vs)
    if kind in ("sop", "nand"):
        if not cubes:
            return b.const(0)
        if any(c[1] == (1 << n) - 1 for c in cubes):
            return b.const(1)
        terms = [parse(cube_term(c, vs)) for c in cubes]
    else:
        if not cubes:
            return b.const(1)
        if any(c[1] == (1 << n) - 1 for c in cubes):
            return b.const(0)
        terms = [parse(cube_clause(c, vs)) for c in cubes]
    lits_of = [list(t[1]) if t[0] in ("and", "or") else [t] for t in terms]
    if kind in ("sop", "pos"):
        g1, g2 = ("AND", "OR") if kind == "sop" else ("OR", "AND")
        firsts = [(_wide(b, g1, [_lit_src(b, l) for l in ls], max_inputs) if len(ls) > 1 else _lit_src(b, ls[0]))
                  for ls in lits_of]
        return firsts[0] if len(firsts) == 1 else _wide(b, g2, firsts, max_inputs)
    g = "NAND" if kind == "nand" else "NOR"
    firsts = []
    for ls in lits_of:
        if len(ls) > 1:
            firsts.append(_wide(b, g, [_lit_src(b, l, g) for l in ls], max_inputs))
        else:
            l = ls[0]
            # single literal: the output gate needs its complement (Mano 3.6 step 4)
            if l[0] == "not":
                firsts.append(b.src(l[1][1]))
            else:
                s = _lit_src(b, l, g)
                firsts.append(b.gate(g, [s, s]))
    if len(firsts) == 1:
        # F = single term: NAND(term) then invert
        t = firsts[0]
        return b.gate(g, [t, t])
    return _wide(b, g, firsts, max_inputs)


STYLES = ("direct", "and-or-not", "sop", "pos", "nand", "nor")


def exprs_to_netlist(outputs, vars_=None, style="direct", max_inputs=None, dontcare=()):
    """{name: expression or Σ-spec} -> NETLIST (no positions; the board auto-lays it out).
    style: direct (follows the expression tree, Quiz 5), and-or-not (XOR expanded; Quiz 4 'only AND, OR, NOT'),
    sop / pos (minimal two-level), nand / nor (Mano 3.6-3.7 two-level NAND-NAND / NOR-NOR)."""
    if style not in STYLES:
        raise ValueError(f"style must be one of {STYLES}")
    if vars_ is None:
        allv = set()
        for e in outputs.values():
            allv |= set(parse_function(e)["vars"]) if is_spec(e) else set(variables(parse(e)))
        vs = sorted(allv, key=_natkey)
    else:
        vs = _vars(vars_)
    b = _Builder(vs)
    for name, e in outputs.items():
        if style in ("direct", "and-or-not"):
            ast = parse(parse_function(e, vs)["minterms"] and canonical_sop(parse_function(e, vs)["minterms"], vs)
                        or "0") if is_spec(e) else parse(e)
            if style == "and-or-not":
                ast = _expand_xor(ast)
            src = _build_direct(b, ast, max_inputs)
        else:
            form = "sop" if style in ("sop", "nand") else "pos"
            r = minimize(e, vs, dontcare, form)
            src = _build_two_level(b, style, r["cubes"], vs, max_inputs)
        b.output(name, src)
    return b.netlist()


def expr_to_netlist(expr, vars_=None, style="direct", max_inputs=None, out="F", dontcare=()):
    """One expression -> NETLIST dict (see exprs_to_netlist)."""
    return exprs_to_netlist({out: expr}, vars_, style, max_inputs, dontcare)


_BASIC = {"IN", "OUT", "CONST", "AND", "OR", "NAND", "NOR", "XOR", "XNOR", "NOT", "BUF"}


def simulate(netlist, inputs=None):
    """Tiny simulator for basic-gate netlists (fallback when circuits.py is unavailable).
    Returns {"inputs":[...], "outputs":[...], "rows":[[output values], ...]} in ascending input order.
    Raises ValueError for floating inputs / loops and NotImplementedError for non-basic components."""
    comps = {c["id"]: c for c in netlist.get("components", [])}
    for c in comps.values():
        if c["type"] not in _BASIC:
            raise NotImplementedError(f"component type {c['type']} needs circuits.py")
    drv = {}
    for w in netlist.get("wires", []):
        drv[w["to"]] = w["from"]
    ins = inputs or [c.get("name", c["id"]) for c in comps.values() if c["type"] == "IN"]
    byname = {c.get("name", c["id"]): c["id"] for c in comps.values() if c["type"] == "IN"}
    outs = [c for c in comps.values() if c["type"] == "OUT"]
    rows = []
    for m in range(1 << len(ins)):
        env = env_of(m, ins)
        memo = {}

        def val(pin, stack=()):
            cid = pin.split(".")[0]
            if cid in stack:
                raise ValueError("combinational loop")
            if cid in memo:
                return memo[cid]
            c = comps.get(cid)
            if c is None:
                raise ValueError(f"wire from unknown component {cid}")
            t = c["type"]
            if t == "IN":
                nm = c.get("name", cid)
                if nm not in env:
                    raise ValueError(f"input {nm} not in the input list")
                r = env[nm]
            elif t == "CONST":
                r = int(c.get("value", 0))
            else:
                if t in ("NOT", "BUF"):
                    pins = [f"{cid}.in"]
                else:
                    pins = [f"{cid}.in{i}" for i in range(int(c.get("n", 2)))]
                vals = []
                for p in pins:
                    if p not in drv:
                        raise ValueError(f"floating input {p}")
                    vals.append(val(drv[p], stack + (cid,)))
                r = {"AND": int(all(vals)), "OR": int(any(vals)), "NAND": 1 - int(all(vals)),
                     "NOR": 1 - int(any(vals)), "XOR": sum(vals) % 2, "XNOR": 1 - sum(vals) % 2,
                     "NOT": 1 - vals[0] if vals else 0, "BUF": vals[0] if vals else 0}[t]
            memo[cid] = r
            return r

        row = []
        for o in outs:
            p = f"{o['id']}.in"
            if p not in drv:
                raise ValueError(f"output {o.get('name')} is not connected")
            row.append(str(val(drv[p])))
        rows.append(row)
    _ = byname
    return {"inputs": ins, "outputs": [o.get("name", o["id"]) for o in outs], "rows": rows}


# ---------------------------------------------------------------- timing diagrams

def timing(exprs, vars_=None):
    """Timing figure for all input combinations in ascending order (Quiz 3 Q6): one slot per combination.
    Returns {"figure": timing figure dict, "waves": {name: wave}, "labels": [...]}."""
    if not isinstance(exprs, dict):
        exprs = {"F": exprs}
    tt = truth_table(exprs, vars_)
    vs = tt["inputs"]
    n = len(vs)
    labels = [format(m, f"0{n}b") for m in range(1 << n)]
    sigs = []
    waves = {}
    for i, v in enumerate(vs):
        w = "".join(l[i] for l in labels)
        sigs.append({"name": v, "wave": w})
        waves[v] = w
    for j, o in enumerate(tt["outputs"]):
        w = "".join(r[j] for r in tt["rows"])
        sigs.append({"name": o, "wave": w})
        waves[o] = w
    fig = {"kind": "timing", "signals": sigs, "labels": labels}
    return {"figure": fig, "waves": waves, "labels": labels, "inputs": vs, "outputs": tt["outputs"]}


def timing_text(exprs, vars_=None):
    t = timing(exprs, vars_)
    lines = ["time slot " + " ".join(f"t{i + 1}".rjust(3) for i in range(len(t["labels"])))]
    for name, w in t["waves"].items():
        lines.append(f"{name:<9} " + " ".join(c.rjust(3) for c in w))
    lines.append("")
    for name, w in t["waves"].items():
        hi = "".join("‾‾" if c == "1" else "  " for c in w)
        lo = "".join("__" if c == "0" else "  " for c in w)
        lines.append(f"{name:<4} {hi}")
        lines.append(f"{'':<4} {lo}")
    return "\n".join(lines)


# ---------------------------------------------------------------- random expressions

def random_expr(rng, vs, depth=2, xor=True, tries=200):
    """Random quiz-sized expression over vs that uses every variable and is not constant."""
    def gen(d):
        if d == 0 or rng.random() < 0.25:
            v = ("var", rng.choice(vs))
            return ("not", v) if rng.random() < 0.3 else v
        op = rng.choice(["and", "or", "and", "or"] + (["xor"] if xor else []))
        e = _mk(op, [gen(d - 1), gen(d - 1)])
        if rng.random() < 0.25 and e[0] != "not":
            e = ("not", e)
        return e

    for _ in range(tries):
        e = gen(depth)
        if set(variables(e)) != set(vs):
            continue
        ms = minterms(e, vs)
        if 0 < len(ms) < (1 << len(vs)) and count_literals(e) <= 6 and _no_dupe_lits(e):
            return e
    return parse("+".join(vs))


def _no_dupe_lits(e):
    if e[0] in ("and", "or", "xor"):
        strs = [to_str(c) for c in e[1]]
        if len(set(strs)) != len(strs):
            return False
        names = [c[1] if c[0] == "var" else c[1][1] for c in e[1] if _is_literal(c)]
        if len(set(names)) != len(names):
            return False
        return all(_no_dupe_lits(c) for c in e[1])
    if e[0] == "not":
        return e[1][0] != "not" and _no_dupe_lits(e[1])
    return True


def random_function(rng, n, lo=None, hi=None, dc=0):
    """Random minterm list (not trivial) with optional don't-cares."""
    lo = lo or max(2, (1 << n) // 4)
    hi = hi or (1 << n) * 5 // 8
    while True:
        k = rng.randint(lo, hi)
        ms = sorted(rng.sample(range(1 << n), k))
        rest = [m for m in range(1 << n) if m not in ms]
        d = sorted(rng.sample(rest, min(dc, len(rest) - 1))) if dc else []
        r = minimal_covers(ms, d, n)
        cub = r["solutions"][0]
        if 2 <= len(cub) <= (3 if n == 3 else 4) and all(c[1] for c in cub) and len(ms) >= 2:
            return ms, d


# ---------------------------------------------------------------- generated questions

GEN_KINDS = {
    "kmap3": "3-variable K-map -> minimal SOP (Quiz 6 Q2)",
    "kmap4": "4-variable K-map -> minimal SOP (Mano 3.3)",
    "kmapdc": "4-variable K-map with don't-cares (Mano 3.5)",
    "kmapread": "given grouped K-map, write the expression / list the grouped minterms (Quiz 6 Q1, Quiz 5 EC)",
    "kmappos": "minimal product of sums from a K-map (Mano 3.4)",
    "canon": "truth table -> sum of minterms / product of maxterms (Quiz 5 Q2-5)",
    "table": "truth table + AND/OR/NOT logic diagram for a function (Quiz 4 Q5)",
    "circuit": "draw the logic circuit for an expression (Quiz 5 Q1)",
    "timing": "timing diagram for a small gate circuit, inputs ascending (Quiz 3 Q6)",
    "simplify": "algebraic simplification to minimum literals (Mano 2.4)",
    "equiv": "are two expressions equal? (truth table / algebra)",
    "nand": "NAND-only two-level implementation (Mano 3.6, Example 3.9)",
}

TOPIC_OF = {"kmap3": "kmaps", "kmap4": "kmaps", "kmapdc": "kmaps", "kmapread": "kmaps", "kmappos": "kmaps",
            "canon": "canonical", "table": "boolean", "circuit": "boolean", "timing": "boolean",
            "simplify": "boolean", "equiv": "boolean", "nand": "kmaps"}
TYPE_OF = {"kmap3": "kmap", "kmap4": "kmap", "kmapdc": "kmap", "kmapread": "kmap", "kmappos": "kmap",
           "canon": "truthtable", "table": "truthtable", "circuit": "circuit", "timing": "timing",
           "simplify": "expr", "equiv": "expr", "nand": "circuit"}


def _part(pid, prompt, kind, answer, check=None, config=None, points=1, rubric=None):
    p = {"id": pid, "prompt": prompt, "points": points, "answer_kind": kind, "config": config or {},
         "answer": answer}
    if check:
        p["check"] = check
    if rubric:
        p["rubric"] = rubric
    return p


def _question(kind, seed, prompt, parts, answer_md, figures=None, difficulty=1, tags=None):
    return {"id": f"gen:{kind}:{seed}", "topic": TOPIC_OF[kind], "type": TYPE_OF[kind],
            "points": sum(p.get("points", 1) for p in parts), "difficulty": difficulty, "source": "generated",
            "tags": tags or [kind], "prompt": prompt, "figures": figures or [], "parts": parts,
            "answer": answer_md,
            "rubric": ["full credit: correct and in the requested form", "partial: right method, one slip"]}


def generate(kind, seed=None):
    """Generated question dict (ARCHITECTURE schema), id gen:<kind>:<seed>."""
    if kind not in GEN_KINDS:
        raise ValueError(f"unknown kind '{kind}'; kinds: {', '.join(GEN_KINDS)}")
    if seed is None:
        seed = random.randrange(10000, 99999)
    seed = int(seed)
    rng = random.Random(f"{kind}:{seed}")
    return globals()["_gen_" + kind](rng, seed)


def solve(gen_id):
    """Model answer text for 'gen:<kind>:<seed>'."""
    parts = gen_id.split(":")
    if len(parts) != 3 or parts[0] != "gen":
        raise ValueError(f"not a generated id: {gen_id}")
    q = generate(parts[1], int(parts[2]))
    return f"{q['id']}\n{q['prompt']}\n\n{q['answer']}"


def _kmap_part(pid, vs, ones, dc, sol, prompt, target="ones", points=3):
    n = len(vs)
    cfg = {"vars": vs, "fill": "student", "expr": True}
    ans = {"vars": vs, "cells": cells_of(ones, dc, n, zeros=(target == "zeros")), "groups": sol["groups"],
           "expr": sol["expr"]}
    chk = {"kmap": {"minterms": ones, "dontcare": dc, "minimal": True}}
    if target == "zeros":
        chk["kmap"]["target"] = "zeros"
    return _part(pid, prompt, "kmap", ans, chk, cfg, points,
                 rubric=f"{points} = correct map, valid prime groups, minimal expression; "
                        f"{points - 1} = correct but not minimal; 0 = wrong function")


def _kmap_q(kind, seed, vs, ones, dc, form="sop", difficulty=1):
    n = len(vs)
    f = f"F({', '.join(vs)}) = {sigma(ones, dc)}"
    sol = kmap_solution_text(sigma(ones, dc), vs, dc, form)
    if form == "sop":
        prompt = f"Use a {n}-variable K-map to reduce the following function to a minimal sum of products:\n\n{f}"
    else:
        prompt = (f"Use a {n}-variable K-map to simplify the following function into a minimal **product of sums** "
                  f"(group the 0's to get F′, then apply DeMorgan):\n\n{f}")
    target = "ones" if form == "sop" else "zeros"
    parts = [_kmap_part("a", vs, ones, dc, sol, "K-map with groups and the simplified expression", target)]
    if form == "pos":
        parts.append(_part("b", "F = (minimal product of sums)", "expr", {"text": sol["expr"]},
                           {"equiv": sol["expr"], "vars": vs, "dontcare": dc, "form": "minimal-pos"},
                           {"vars": vs, "label": "F ="}, 1))
    others = ""
    if len(sol["all"]) > 1:
        others = "\n\nEqually minimal: " + "; ".join(to_str(a, True) for a in sol["all"][1:])
    md = f"```\n{sol['text']}\n```\n\n**F = {to_str(sol['expr'], True)}**{others}"
    return _question(kind, seed, prompt, parts, md, difficulty=difficulty,
                     tags=[f"{n}var"] + (["dontcare"] if dc else []) + ([form] if form == "pos" else []))


def _gen_kmap3(rng, seed):
    ones, _ = random_function(rng, 3, 2, 5)
    return _kmap_q("kmap3", seed, ["x", "y", "z"], ones, [])


def _gen_kmap4(rng, seed):
    vs = rng.choice([["w", "x", "y", "z"], ["A", "B", "C", "D"]])
    ones, _ = random_function(rng, 4, 5, 10)
    return _kmap_q("kmap4", seed, vs, ones, [])


def _gen_kmapdc(rng, seed):
    vs = rng.choice([["w", "x", "y", "z"], ["A", "B", "C", "D"]])
    ones, dc = random_function(rng, 4, 4, 8, dc=rng.randint(2, 4))
    return _kmap_q("kmapdc", seed, vs, ones, dc, difficulty=2)


def _gen_kmappos(rng, seed):
    n = rng.choice([3, 4, 4])
    vs = ["x", "y", "z"] if n == 3 else rng.choice([["w", "x", "y", "z"], ["A", "B", "C", "D"]])
    ones, _ = random_function(rng, n, (1 << n) // 2 - 1, (1 << n) * 3 // 4)
    return _kmap_q("kmappos", seed, vs, ones, [], form="pos", difficulty=2)


def _gen_kmapread(rng, seed):
    vs = rng.choice([["A", "B", "C", "D"], ["w", "x", "y", "z"]])
    n = 4
    dcn = rng.randint(2, 5)
    ones, dc = random_function(rng, n, 4, 8, dc=dcn)
    sol = minimal_covers(ones, dc, n)["solutions"][0]
    groups = [cube_minterms(c, n) for c in sol]
    rd = read_groups(groups, vs)
    fig = kmap_figure(vs, ones, dc, groups, zeros=True)
    prompt = "Given the following K-map, write the correct simplified expression based on the groups."
    parts = [_part("a", "Expression for the grouped map", "expr", {"text": rd["expr"]},
                   {"equiv": rd["expr"], "vars": vs, "form": "sop", "terms_max": len(groups)},
                   {"vars": vs, "label": "F ="}, 2),
             _part("b", "Extra credit: for each group, write the minterms that have been grouped.", "text",
                   {"text": "; ".join("(" + ", ".join(map(str, g)) + ")" for g in groups)},
                   {"text_any": ["; ".join(",".join(map(str, g)) for g in groups)], "normalize": "groups"},
                   {"lines": len(groups)}, 1)]
    lines = [kmap_text(vs, ones, dc, groups)]
    for g, gi in zip(groups, rd["groups"]):
        lines.append(f"m{g}: the variables that stay constant over the group give {gi['term']}")
    md = "```\n" + "\n".join(lines) + "\n```\n\n**F = " + to_str(rd["expr"], True) + "**"
    return _question("kmapread", seed, prompt, parts, md, figures=[fig], tags=["4var", "dontcare", "read"])


def _canon_part(pid, name, vs, ms, form):
    Ms = [m for m in range(1 << len(vs)) if m not in ms]
    if form == "pos":
        text = canonical_pos(Ms, vs)
        shown = f"{pi(Ms)} = {canonical_pos(Ms, vs, True)}"
        chk = {"equiv": text, "vars": vs, "form": "canonical-pos"}
        prompt = f"Express the function {name} as a product of maxterms."
    else:
        text = canonical_sop(ms, vs)
        shown = f"{sigma(ms)} = {canonical_sop(ms, vs, True)}"
        chk = {"equiv": text, "vars": vs, "form": "canonical-sop"}
        prompt = f"Express the function {name} as a sum of minterms."
    return _part(pid, prompt, "expr", {"text": text}, chk, {"vars": vs, "label": f"{name} ="}, 1), shown


def _gen_canon(rng, seed):
    vs = ["x", "y", "z"]
    if rng.random() < 0.4:
        funcs = {"C": minterms("xy + xz + yz", vs), "S": minterms("x ^ y ^ z", vs)}
        tag = "fulladder"
    else:
        names = rng.choice([("F", "G"), ("A", "B"), ("C", "S"), ("F1", "F2")])
        funcs = {}
        for nm in names:
            ms, _ = random_function(rng, 3, 2, 6)
            funcs[nm] = ms
        tag = "random"
    rows = [[("1" if m in funcs[k] else "0") for k in funcs] for m in range(8)]
    fig = {"kind": "truthtable", "inputs": vs, "outputs": list(funcs), "rows": rows}
    parts, md = [], []
    i = 0
    for nm, ms in funcs.items():
        for form in ("pos", "sop"):
            p, shown = _canon_part("abcdefgh"[i], nm, vs, ms, form)
            i += 1
            parts.append(p)
            md.append(f"{nm} = {shown}")
    md_text = ("Read the rows where the output is 1 (minterms) and where it is 0 (maxterms); "
               "x is the MSB.\n\n```\n" + "\n".join(md) + "\n```")
    return _question("canon", seed, "Use the truth table below.", parts, md_text, figures=[fig], tags=[tag])


def _gen_table(rng, seed):
    vs = ["x", "y", "z"]
    name = rng.choice(["A", "F", "G"])
    e = random_expr(rng, vs, 2, xor=False)
    es = to_str(e, True)
    tt = truth_table({name: e}, vs)
    nl = exprs_to_netlist({name: e}, vs, "and-or-not")
    tm = timing({name: e}, vs)
    prompt = (f"Provide truth table and logic diagram for the following function: {name}(x, y, z) = {es}\n"
              "Your diagram should consist only of AND, OR, and NOT gates. Write all input combinations for your "
              "truth table in ascending order. Extra Credit: draw a timing diagram based on your truth table.")
    rowsv = [int(r[0]) for r in tt["rows"]]
    parts = [_part("a", "Truth table", "truthtable", tt, {"rows": {name: rowsv}},
                   {"inputs": vs, "outputs": [name], "editable_headers": False}, 2),
             _part("b", "Logic diagram (AND, OR, NOT only)", "circuit", nl,
                   {"circuit": {"outputs": {name: to_str(e)}, "allowed": ["AND", "OR", "NOT"]}},
                   {"inputs": vs, "outputs": [name], "palette": ["AND", "OR", "NOT"]}, 2),
             _timing_part("c", "Extra credit: timing diagram", tm, [name], points=1)]
    md = ("```\n" + truth_table_text({name: e}, vs) + "\n```\n\n"
          f"Minterms: {name} = {sigma(minterms(e, vs))}. Circuit: one gate per operator of {es}, "
          "inputs on the left; complemented variables through NOT gates.")
    return _question("table", seed, prompt, parts, md, tags=["truthtable", "circuit"])


def _timing_part(pid, prompt, tm, outs, points=2):
    sigs = [{"name": v, "wave": tm["waves"][v], "given": True} for v in tm["inputs"]]
    sigs += [{"name": o, "given": False} for o in outs]
    ans = {"signals": [{"name": s["name"], "wave": tm["waves"][s["name"]]} for s in sigs]}
    return _part(pid, prompt, "timing", ans, {"timing": {"signals": {o: tm["waves"][o] for o in outs}}},
                 {"signals": sigs, "slots": len(tm["labels"]), "labels": tm["labels"]}, points)


def _gen_circuit(rng, seed):
    vs = ["x", "y", "z"]
    e = random_expr(rng, vs, 3, xor=True)
    es = to_str(e, True)
    nl = expr_to_netlist(e, vs, "direct")
    prompt = f"Draw the digital logic circuit for this Boolean expression: {es}"
    gates = [c["type"] for c in nl["components"] if c["type"] not in ("IN", "OUT")]
    part = _part("a", prompt, "circuit", nl, {"circuit": {"outputs": {"F": to_str(e)}}},
                 {"inputs": vs, "outputs": ["F"], "palette": ["AND", "OR", "NOT", "XOR", "NAND", "NOR", "XNOR"]}, 3)
    md = (f"Build it inside-out, one gate per operator: {', '.join(gates)}.\n\n"
          f"```\n{truth_table_text({'F': e}, vs)}\n```")
    return _question("circuit", seed, prompt, [part], md, tags=["circuit"])


def _gen_timing(rng, seed):
    n = rng.choice([2, 2, 3])
    vs = ["x", "y"] if n == 2 else ["x", "y", "z"]
    outs = {}
    if n == 2 and rng.random() < 0.5:
        outs["M"] = random_expr(rng, vs, 1)
        outs["N"] = random_expr(rng, vs, 2)
        if minterms(outs["M"], vs) == minterms(outs["N"], vs):
            outs["N"] = ("not", outs["M"])
    else:
        outs[rng.choice(["A", "F"])] = random_expr(rng, vs, 2)
    nl = exprs_to_netlist(outs, vs, "direct")
    tm = timing(outs, vs)
    prompt = ("Use a timing diagram showing the signals of the output for all possible input combinations. "
              "Enter input combinations in ascending order.")
    fig = dict(nl)
    fig["caption"] = "; ".join(f"{k} = {to_str(v, True)}" for k, v in outs.items())
    part = _timing_part("a", "Timing diagram", tm, list(outs), 2)
    md = "```\n" + timing_text(outs, vs) + "\n```\n\n" + "; ".join(f"{k} = {to_str(v, True)}" for k, v in outs.items())
    return _question("timing", seed, prompt, [part], md, figures=[fig], tags=["timing"])


SIMPLIFY_POOL = ["xy + xy'", "(x + y)(x + y')", "xyz + x'y + xyz'", "x'yz + xz", "(x + y)'(x' + y')'",
                 "xyz + x'z + yz'", "x'y'z + x'yz + xy'", "xy + x'z + yz", "(x + y)(x' + z)(y + z)",
                 "z + x'z' + xz'", "xz' + xz + x'yz", "x(x' + y)", "x + x'y", "(A + B)'(A' + B')'",
                 "A'BC + AC", "AB + A(CD + CD')", "(BC' + A'D)(AB' + CD')", "x'y + xyz' + xyz",
                 "xy + x(wz + wz')", "(x' + y)' + (x + y')'", "A + A'B + A'B'C", "x'z + xy'z + xyz",
                 "ab + a'c + bc", "x'yz' + x'yz + xyz' + xyz", "(a + b)(a + c)"]


def _gen_simplify(rng, seed):
    e = parse(rng.choice(SIMPLIFY_POOL))
    vs = variables(e)
    r = minimize(to_str(e), vs)
    lits = r["literals"]
    prompt = f"Simplify the Boolean expression to a minimum number of literals: {to_str(e, True)}"
    part = _part("a", prompt, "expr", {"text": r["expr"]},
                 {"equiv": r["expr"], "vars": vs, "literals_max": lits}, {"vars": vs, "label": "="}, 2)
    md = (f"Truth table / K-map of the expression: {sigma(r['minterms'])}\n\n```\n{r['text']}\n```\n\n"
          f"**{to_str(r['expr'], True)}** ({lits} literal{'s' if lits != 1 else ''})")
    return _question("simplify", seed, prompt, [part], md, tags=["algebra"])


EQUIV_POOL = [("x'y' + xy + x'y", "x' + y"), ("(x + y)'", "x'y'"), ("(xy)'", "x' + y'"), ("(xy)'", "x'y'"),
              ("x ⊕ y", "xy' + x'y"), ("(x ⊕ y)'", "xy + x'y'"), ("x + yz", "(x + y)(x + z)"),
              ("x(y + z)", "xy + z"), ("xy + x'z + yz", "xy + x'z"), ("(x + y)(x' + z)", "xz + x'y"),
              ("x + x'y", "x + y"), ("x(x' + y)", "y"), ("A'B + AB'", "(A + B)(AB)'"),
              ("(A + B)(A + C)", "A + BC"), ("xy + x'z", "(x + z)(x' + y)"), ("x ⊕ y ⊕ z", "(x ⊙ y) ⊕ z'"),
              ("x'y + y'z + xz'", "xy' + yz' + x'z"), ("(x' + y')(x + y)", "x ⊕ y")]


def _gen_equiv(rng, seed):
    a, b = rng.choice(EQUIV_POOL)
    if rng.random() < 0.5:
        a, b = b, a
    vs = sorted(set(variables(a)) | set(variables(b)), key=_natkey)
    same, diff = equivalent(a, b, vs)
    prompt = f"Is {to_str(parse(a), True)} = {to_str(parse(b), True)}? Justify with a truth table or algebra."
    parts = [_part("a", "Equal?", "choice", {"choice": "Yes" if same else "No"}, {"choice": "Yes" if same else "No"},
                   {"options": ["Yes", "No"], "label": "Equal?"}, 1),
             _part("b", "Justification", "text", {"text": "truth table comparison"}, None, {"lines": 6}, 1)]
    tt = truth_table_text({"L": a, "R": b}, vs)
    md = (f"```\n{tt}\n```\n\n" + ("The columns are identical: **Yes**." if same else
                                     f"They differ at minterm(s) {diff}: **No**."))
    return _question("equiv", seed, prompt, parts, md, tags=["algebra"])


def _gen_nand(rng, seed):
    n = 3 if rng.random() < 0.6 else 4
    vs = ["x", "y", "z"] if n == 3 else ["A", "B", "C", "D"]
    ones, _ = random_function(rng, n, 3, 6 if n == 3 else 9)
    r = minimize(sigma(ones), vs)
    nl = expr_to_netlist(sigma(ones), vs, "nand")
    prompt = f"Implement the following Boolean function with NAND gates only: F({', '.join(vs)}) = {sigma(ones)}"
    part = _part("a", prompt, "circuit", nl,
                 {"circuit": {"outputs": {"F": r["expr"]}, "allowed": ["NAND", "NOT"]}},
                 {"inputs": vs, "outputs": ["F"], "palette": ["NAND", "NOT"]}, 3,
                 rubric="NOT counts as a one-input NAND (Mano Fig 3.19)")
    md = (f"1) Simplify to SOP with a K-map:\n```\n{kmap_solution_text(sigma(ones), vs)['text']}\n```\n"
          f"2) NAND-NAND (Mano 3.6): one NAND per product term with >= 2 literals, an inverter (NAND with tied "
          f"inputs) for a single uncomplemented literal, one output NAND.\n\n**F = {to_str(r['expr'], True)} = "
          + _nand_form(r["cubes"], vs) + "**")
    return _question("nand", seed, prompt, [part], md, difficulty=2, tags=["nand"])


def _nand_form(cubes, vs):
    terms = []
    for c in cubes:
        t = cube_term(c, vs, True)
        terms.append(f"({t})′" if len(t.replace(PRIME_U, "")) > 1 else (t[:-1] if t.endswith(PRIME_U) else t + PRIME_U))
    return "(" + " · ".join(terms) + ")′"


# ---------------------------------------------------------------- CLI

def _ints(s):
    return [int(x) for x in re.split(r"[,\s]+", s.strip()) if x] if s else []


def _groups(s):
    return [_ints(g) for g in s.split(";") if g.strip()] if s else []


def main(argv=None):
    ap = argparse.ArgumentParser(prog="boolalg.py", description=CLI_HELP,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd")
    for c in ("table", "canon", "min", "kmap", "comp", "dual"):
        p = sp.add_parser(c)
        p.add_argument("expr")
        p.add_argument("--vars")
        p.add_argument("--dc", default="")
        p.add_argument("--pos", action="store_true")
        p.add_argument("--groups", default="")
        p.add_argument("--show", action="store_true")
    p = sp.add_parser("read"); p.add_argument("--vars", required=True); p.add_argument("--groups", required=True)
    p.add_argument("--dc", default=""); p.add_argument("--ones", default="")
    p = sp.add_parser("equiv"); p.add_argument("e1"); p.add_argument("e2"); p.add_argument("--vars"); p.add_argument("--dc", default="")
    p = sp.add_parser("net"); p.add_argument("expr"); p.add_argument("--vars"); p.add_argument("--style", default="direct")
    p.add_argument("--max-inputs", type=int); p.add_argument("--name", default="F")
    p = sp.add_parser("timing"); p.add_argument("expr"); p.add_argument("--vars"); p.add_argument("--name", default="F")
    p = sp.add_parser("gen"); p.add_argument("kind"); p.add_argument("--seed", type=int); p.add_argument("--json", action="store_true")
    p = sp.add_parser("solve"); p.add_argument("gen_id")
    a = ap.parse_args(argv)
    try:
        vs = _vars(a.vars) if getattr(a, "vars", None) else None
        dc = _ints(getattr(a, "dc", ""))
        if a.cmd == "table":
            f = parse_function(a.expr, vs, dc)
            if f["kind"] == "expr":
                print(truth_table_text({"F": a.expr}, f["vars"], dc))
            else:
                print(truth_table_text({"F": canonical_sop(f["minterms"], f["vars"]) or "0"}, f["vars"], dc))
            print(f"F = {sigma(f['minterms'], f['dontcare'])};  F = 0 at {pi([m for m in range(1 << len(f['vars'])) if m not in f['minterms'] and m not in f['dontcare']])}")
        elif a.cmd == "canon":
            print(canonical(a.expr, vs, dc)["text"])
        elif a.cmd in ("min", "kmap"):
            form = "pos" if a.pos else "sop"
            if a.cmd == "kmap" and a.groups:
                f = parse_function(a.expr, vs, dc)
                g = _groups(a.groups)
                print(kmap_text(f["vars"], f["minterms"], f["dontcare"], g))
                probs = check_kmap({"groups": g}, f["minterms"], f["dontcare"], f["vars"],
                                   target="ones" if form == "sop" else "zeros")
                print("groups OK (valid, prime, minimal cover)" if not probs else "problems:\n  " + "\n  ".join(probs))
            else:
                print(kmap_solution_text(a.expr, vs, dc, form)["text"])
            if a.show:
                f = parse_function(a.expr, vs, dc)
                sol = kmap_solution_text(a.expr, vs, dc, form)
                print(json.dumps(kmap_figure(f["vars"], f["minterms"], f["dontcare"], sol["groups"]), ensure_ascii=False))
        elif a.cmd == "read":
            v = _vars(a.vars)
            r = read_groups(_groups(a.groups), v)
            for g, gi in zip(_groups(a.groups), r["groups"]):
                print(f"m{g}: {gi['term'] if gi['valid'] else '; '.join(gi['problems'])}")
            print(f"F = {to_str(r['expr'], True) if r['expr'] else ''}")
        elif a.cmd == "equiv":
            same, diff = equivalent(a.e1, a.e2, vs, dc)
            print("equivalent" if same else f"NOT equivalent: they differ at minterms {diff}")
            allv = vs or sorted(set(parse_function(a.e1)["vars"]) | set(parse_function(a.e2)["vars"]), key=_natkey)
            if not is_spec(a.e1) and not is_spec(a.e2):
                print(truth_table_text({"E1": a.e1, "E2": a.e2}, allv, dc))
        elif a.cmd == "comp":
            print(f"F  = {pretty(a.expr)}\nF′ = {to_str(complement(a.expr), True)}")
        elif a.cmd == "dual":
            print(f"F  = {pretty(a.expr)}\ndual = {to_str(dual(a.expr), True)}")
        elif a.cmd == "net":
            print(json.dumps(expr_to_netlist(a.expr, vs, a.style, a.max_inputs, a.name), indent=1))
        elif a.cmd == "timing":
            print(timing_text({a.name: a.expr}, vs))
            print(json.dumps(timing({a.name: a.expr}, vs)["figure"]))
        elif a.cmd == "gen":
            if a.kind == "list":
                for k, v in GEN_KINDS.items():
                    print(f"{k:<10} {v}")
                return 0
            q = generate(a.kind, a.seed)
            if a.json:
                print(json.dumps(q, indent=1, ensure_ascii=False))
            else:
                print(q["id"])
                print(q["prompt"])
                for p_ in q["parts"]:
                    print(f"  ({p_['id']}) {p_['prompt']}")
        elif a.cmd == "solve":
            print(solve(a.gen_id))
        else:
            ap.print_help()
    except ValueError as ex:
        print(f"error: {ex}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
