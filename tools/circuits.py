"""Combinational-circuit engine for CSCI 160 (Mano & Ciletti, Digital Design 5e, Chapter 4).

CLI_HELP (python3 tools/circuits.py ... ; study.py wraps it as "study circ ..."):
  sim FILE.json [--inputs x,y,z]           truth table of a NETLIST / circuit figure (rows ascending)
  validate FILE.json                       structural errors (floating inputs, two drivers, loops, bad pins)
  check FILE.json --spec SPEC.json | --out "F=x'z+x'y" [--allowed AND,OR,NOT] [--max-inputs 3]
  delay FILE.json [--gate 5] [--delays '{"XOR":20,"NOT":5,"default":10}']   longest path + critical path
  analyze FILE.json                        Mano 4.3 analysis: T1, T2 ... expressions -> F in terms of inputs
  build "(z(x+y)')^x" [--vars x,y,z] [--name F] [--json]        expression -> AND/OR/NOT/XOR netlist
  mux "Σ(1,3,4)" --vars A,B,C [--size 4] [--json]              Mano 4.11 MUX implementation
  decoder "F1=Σ(2,5,7)" "F2=x'y+xy'z'" --vars x,y,z [--json]    decoder + OR gates (Mano Fig 4.21)
  addsub --a 0111 --b 0110 --m 0           Fig 4.13 adder-subtractor: S3..S0, C, V + interpretation
  adder --a 1101 --b 1011 [--cin 0]        Fig 4.9 ripple adder: carries C0..C4 and sums
  builder NAME [--n 4] [--form sop] [--json]   standard circuits (half_adder, full_adder, ripple_adder, ...)
  run FILE.json --wave x=0110 [--wave clk=0101] [--clock clk]  sequential simulation (flip-flops / latches)
  sevenseg | majority [--n 4] | converter excess3-bcd|bcd-excess3 | encoder [--priority low-index]
  gen list | gen KIND [--seed S] [--json] | solve GEN_ID
      kinds: halfadder fulladder addsub adder4 delay analyze mux decoder incdec

Conventions (textbook page refs are Mano 5e book pages; PDF page = book page + 18):
  * Values are "0", "1", "Z" (three-state high impedance) and "X" (unknown/conflict).
  * Several IN components may carry the same name (textbook figures repeat A, B, C at every gate): same signal.
  * Gate param "invert": [k, ...] marks bubbled inputs (Fig P4.16's AND with an inverted input). A bubble adds
    no delay unless the delay table has a "bubble" entry.
  * MUX: s0 = LSB select; optional "en" (active high, disabled -> y = 0). Mano 4.11 implementation puts the
    first n-1 variables on the selects (first variable = MSB select) and 0/1/z/z' on the data inputs (p.161).
  * DEC: a0 = LSB, active-high outputs, enable none/high/low (disabled -> all outputs 0).
  * ENC n=4: Table 4.8 priority encoder (p.157); "priority":"high-index" (D3 highest, default) or "low-index"
    (D0 highest, final s25 Part III Q2). When no input is 1, V = 0 and x = y = 0 (the table shows X).
  * Adder-subtractor (Fig 4.13, p.142): B_i XOR M, C0 = M, C = C4, V = C4 XOR C3 (overflow, p.143).
  * Propagation delay: longest input->output path, each component adds its delay ("delay" on the component
    overrides the per-type table). P4.16 (p.184): 15 ns with all gates 5 ns; 40 ns with XOR 20/NOT 5/others 10.
"""

import argparse
import itertools
import json
import os
import random
import re
import sys

CLI_HELP = __doc__
CLI_HELP_SHORT = "Combinational circuits (Mano ch. 4): simulate, check, delay, analyze, build. See CLI_HELP."

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIG_DIR = os.path.join(ROOT, "figures")

GATES = ("AND", "OR", "NAND", "NOR", "XOR", "XNOR")
SEQUENTIAL = ("DFF", "TFF", "JKFF")
LATCHES = ("SRLATCH", "DLATCH")
ALL_TYPES = ("IN", "OUT", "CONST") + GATES + ("NOT", "BUF", "TRI", "HA", "FA", "MUX", "DEC", "ENC", "ADD4") \
    + SEQUENTIAL + LATCHES
FREE_TYPES = ("IN", "OUT", "CONST")          # never counted as "gates" by check()

NICE = {"AND": "AND gate", "OR": "OR gate", "NAND": "NAND gate", "NOR": "NOR gate", "XOR": "XOR gate",
        "XNOR": "XNOR gate", "NOT": "inverter (NOT gate)", "BUF": "buffer", "TRI": "three-state buffer",
        "HA": "half adder", "FA": "full adder", "ENC": "priority encoder", "ADD4": "4-bit adder",
        "DFF": "D flip-flop", "TFF": "T flip-flop", "JKFF": "JK flip-flop", "SRLATCH": "SR latch",
        "DLATCH": "D latch", "CONST": "constant"}


class CircuitError(ValueError):
    """Raised when a netlist cannot be simulated; .errors holds the student-readable messages."""

    def __init__(self, errors):
        self.errors = list(errors) if isinstance(errors, (list, tuple)) else [str(errors)]
        super().__init__("; ".join(self.errors))


# ============================================================ Boolean expressions (private, minimal)
# boolalg.py is the full engine; this is a small parser so circuits.py works on its own. Notation per
# ARCHITECTURE: x' x′ ~x !x ¬x x̄ ; AND by juxtaposition, · * & ; OR + | ; XOR ⊕ ^ ; XNOR ⊙ ; 0 1 ; ( ).
# Precedence (high -> low): NOT, AND, XOR/XNOR, OR.

_PRIMES = "'′’‘´"


def _tokens(text):
    s = text.strip()
    if "=" in s:                       # "F = ...", "F(x,y,z) = ..."
        s = s.split("=", 1)[1]
    out, i = [], 0
    while i < len(s):
        ch = s[i]
        if ch.isspace():
            i += 1
        elif ch.isalpha() and ch not in "Σ∑Π∏":
            j = i + 1
            while j < len(s) and s[j].isdigit():
                j += 1
            out.append(("v", s[i:j]))
            i = j
            if i < len(s) and s[i] == "\u0304":      # combining macron = complement
                out.append(("'", None))
                i += 1
        elif ch in "01":
            out.append(("c", int(ch)))
            i += 1
        elif ch in _PRIMES:
            out.append(("'", None))
            i += 1
        elif ch in "~!¬":
            out.append(("~", None))
            i += 1
        elif ch in "+|∨":
            out.append(("+", None))
            i += 1
        elif ch in "·*&∧.":
            out.append(("&", None))
            i += 1
        elif ch in "^⊕":
            out.append(("^", None))
            i += 1
        elif ch in "⊙":
            out.append(("@", None))
            i += 1
        elif ch in "([{":
            out.append(("(", None))
            i += 1
        elif ch in ")]}":
            out.append((")", None))
            i += 1
        else:
            raise ValueError("unexpected character %r in %r" % (ch, text))
    return out


class _P:
    def __init__(self, toks, text):
        self.t, self.i, self.text = toks, 0, text

    def peek(self):
        return self.t[self.i][0] if self.i < len(self.t) else None

    def take(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def parse(self):
        e = self.orx()
        if self.i != len(self.t):
            raise ValueError("cannot parse %r (stopped at token %d)" % (self.text, self.i))
        return e

    def orx(self):
        terms = [self.xorx()]
        while self.peek() == "+":
            self.take()
            terms.append(self.xorx())
        return terms[0] if len(terms) == 1 else ("or", terms)

    def xorx(self):
        e = self.andx()
        while self.peek() in ("^", "@"):
            op = self.take()[0]
            r = self.andx()
            e = ("xor", [e, r]) if op == "^" else ("xnor", [e, r])
        return e

    def andx(self):
        fs = [self.unary()]
        while True:
            p = self.peek()
            if p == "&":
                self.take()
                fs.append(self.unary())
            elif p in ("v", "c", "(", "~"):
                fs.append(self.unary())
            else:
                break
        return fs[0] if len(fs) == 1 else ("and", fs)

    def unary(self):
        if self.peek() == "~":
            self.take()
            return ("not", self.unary())
        e = self.atom()
        while self.peek() == "'":
            self.take()
            e = ("not", e)
        return e

    def atom(self):
        p = self.peek()
        if p == "v":
            return ("v", self.take()[1])
        if p == "c":
            return ("c", self.take()[1])
        if p == "(":
            self.take()
            e = self.orx()
            if self.peek() != ")":
                raise ValueError("missing ')' in %r" % self.text)
            self.take()
            return e
        raise ValueError("cannot parse %r" % self.text)


def parse_expr(text):
    """Expression text -> AST tuple. Falls back to tools/boolalg.py (if present) only to report its error."""
    try:
        return _P(_tokens(text), text).parse()
    except ValueError:
        try:                                    # lazy: boolalg may accept a notation we do not
            import boolalg  # noqa: F401
            ast = boolalg.parse(text)
            if hasattr(boolalg, "evaluate"):
                return ("ext", ast)
        except Exception:
            pass
        raise


def expr_vars(ast, acc=None):
    acc = [] if acc is None else acc
    k = ast[0]
    if k == "ext":
        import boolalg
        for v in boolalg.variables(ast[1]):
            if v not in acc:
                acc.append(v)
        return acc
    if k == "v":
        if ast[1] not in acc:
            acc.append(ast[1])
    elif k == "not":
        expr_vars(ast[1], acc)
    elif k in ("and", "or", "xor", "xnor"):
        for a in ast[1]:
            expr_vars(a, acc)
    return acc


def eval_expr(ast, env):
    """Evaluate an AST with env {name: 0/1} -> 0/1."""
    k = ast[0]
    if k == "v":
        if ast[1] not in env:
            raise KeyError(ast[1])
        return int(env[ast[1]])
    if k == "c":
        return ast[1]
    if k == "not":
        return 1 - eval_expr(ast[1], env)
    vals = [eval_expr(a, env) for a in ast[1]]
    if k == "and":
        return int(all(vals))
    if k == "or":
        return int(any(vals))
    if k == "xor":
        return sum(vals) % 2
    if k == "xnor":
        return 1 - sum(vals) % 2
    if k == "ext":
        import boolalg
        return int(bool(boolalg.evaluate(ast[1], env)))
    raise ValueError(k)


def fmt_expr(ast):
    """AST -> Mano-style text (x'y + xz, (A + B)', A ⊕ B)."""
    k = ast[0]
    if k == "v":
        return ast[1]
    if k == "c":
        return str(ast[1])
    if k == "not":
        inner = ast[1]
        if inner[0] in ("v", "c"):
            return fmt_expr(inner) + "'"
        return "(" + fmt_expr(inner) + ")'"
    if k == "and":
        parts = []
        for a in ast[1]:
            s = fmt_expr(a)
            parts.append("(" + s + ")" if a[0] in ("or", "xor", "xnor") else s)
        return "".join(parts)
    if k == "or":
        return " + ".join("(" + fmt_expr(a) + ")" if a[0] in ("xor", "xnor") else fmt_expr(a) for a in ast[1])
    if k in ("xor", "xnor"):
        sym = " ⊕ " if k == "xor" else " ⊙ "
        return sym.join("(" + fmt_expr(a) + ")" if a[0] in ("or", "xor", "xnor") else fmt_expr(a)
                        for a in ast[1])
    return str(ast)


_SIGMA = re.compile(r"^\s*(?:[A-Za-z]\w*\s*(?:\([^)]*\))?\s*=\s*)?(Σm?|∑m?|sum|m|⌃|Πm?|ΠM|∏M?|prod|M|⇧)\s*\(([^)]*)\)"
                    r"(?:\s*\+?\s*d\s*\(([^)]*)\))?\s*$", re.I)


def parse_function(text, nvars=None):
    """'Σ(1,3,4)' / 'sum(1,3) + d(5)' / 'Π(0,4)' -> (minterms, dontcares) or None if not a Σ/Π form."""
    m = _SIGMA.match(text.strip())
    if not m:
        return None
    kind = m.group(1)
    nums = [int(x) for x in re.findall(r"\d+", m.group(2))]
    dc = [int(x) for x in re.findall(r"\d+", m.group(3) or "")]
    is_prod = kind.lower().startswith(("π", "∏", "prod")) or kind in ("M", "ΠM", "⇧")
    if is_prod:
        if nvars is None:
            raise ValueError("a product of maxterms needs the variable list")
        nums = [i for i in range(2 ** nvars) if i not in nums and i not in dc]
    return sorted(nums), sorted(dc)


def function_of(spec, varnames):
    """Expected function from a check value -> f(env) -> 0/1/None(don't care).
    spec: expression text | 'Σ(...)' text | {"minterms":[...], "dontcare":[...], "vars":[...]} | {"equiv": text}."""
    if isinstance(spec, dict):
        if "equiv" in spec:
            return function_of(spec["equiv"], spec.get("vars", varnames))
        vs = spec.get("vars", varnames)
        ms, dc = set(spec.get("minterms", [])), set(spec.get("dontcare", []))
        return _mint_fn(vs, ms, dc), vs
    pf = parse_function(spec, len(varnames))
    if pf is not None:
        return _mint_fn(varnames, set(pf[0]), set(pf[1])), varnames
    ast = parse_expr(spec)
    return (lambda env: eval_expr(ast, env)), expr_vars(ast)


def _mint_fn(vs, ms, dc):
    def f(env):
        idx = 0
        for v in vs:
            idx = idx * 2 + int(env[v])
        return None if idx in dc else int(idx in ms)
    return f


def minterms_of(text, varnames):
    """Expression/Σ text -> sorted minterm list over varnames (first = MSB)."""
    f, _ = function_of(text, varnames)
    out = []
    for i, bits in enumerate(itertools.product((0, 1), repeat=len(varnames))):
        if f(dict(zip(varnames, bits))) == 1:
            out.append(i)
    return out


# ------------------------------------------------------------ tiny Quine-McCluskey (private)

def _prime_implicants(n, ones, dc):
    terms = {(m, 0) for m in set(ones) | set(dc)}
    primes = set()
    while terms:
        nxt, used = set(), set()
        groups = {}
        for v, msk in terms:
            groups.setdefault(msk, set()).add(v)
        for msk, vals in groups.items():
            for v in vals:
                for b in range(n):
                    bit = 1 << b
                    if msk & bit or v & bit:
                        continue
                    if (v | bit) in vals:
                        nxt.add((v, msk | bit))
                        used.add((v, msk))
                        used.add((v | bit, msk))
        primes |= terms - used
        terms = nxt
    return primes


def _covers(imp, m):
    v, msk = imp
    return (m & ~msk) == (v & ~msk)


def _term_literals(n, imp):
    return n - bin(imp[1]).count("1")


def minimize(varnames, minterms, dontcare=(), pos=False):
    """Minimal SOP (or POS with pos=True) text. Tries boolalg.minimize-style helpers first if present."""
    n = len(varnames)
    if pos:
        zeros = [i for i in range(2 ** n) if i not in minterms and i not in dontcare]
        sop_comp = _min_terms(n, zeros, dontcare)
        if not sop_comp:
            return "1"
        if any(t[1] == 2 ** n - 1 for t in sop_comp):
            return "0"
        parts = []
        for v, msk in sop_comp:
            lits = []
            for i, name in enumerate(varnames):
                bit = 1 << (n - 1 - i)
                if not msk & bit:
                    lits.append(name + "'" if v & bit else name)
            parts.append("(" + " + ".join(lits) + ")" if len(lits) > 1 else lits[0])
        return "".join(parts)
    return _fmt_sop(varnames, _min_terms(n, minterms, dontcare))


def _min_terms(n, ones, dc):
    ones = sorted(set(ones))
    if not ones:
        return []
    primes = sorted(_prime_implicants(n, ones, dc), key=lambda p: (-bin(p[1]).count("1"), p[0]))
    essential = []
    for m in ones:
        cov = [p for p in primes if _covers(p, m)]
        if len(cov) == 1 and cov[0] not in essential:
            essential.append(cov[0])
    left = [m for m in ones if not any(_covers(p, m) for p in essential)]
    rest = [p for p in primes if p not in essential]
    best = None
    if not left:
        best = []
    else:
        for k in range(1, len(rest) + 1):
            for combo in itertools.combinations(rest, k):
                if all(any(_covers(p, m) for p in combo) for m in left):
                    cost = sum(_term_literals(n, p) for p in combo)
                    if best is None or cost < best[0]:
                        best = (cost, list(combo))
            if best is not None:
                best = best[1]
                break
    chosen = essential + best
    return sorted(chosen, key=lambda p: _term_key(n, p))


def _term_key(n, imp):
    """Order like the textbook: A'B'C + A'BC' + ... + ABC and AB + AC + BC (primed < plain < absent)."""
    v, msk = imp
    key = []
    for i in range(n):
        bit = 1 << (n - 1 - i)
        key.append(2 if msk & bit else (1 if v & bit else 0))
    return key


def _fmt_sop(varnames, terms):
    n = len(varnames)
    if not terms:
        return "0"
    out = []
    for v, msk in terms:
        lits = ""
        for i, name in enumerate(varnames):
            bit = 1 << (n - 1 - i)
            if not msk & bit:
                lits += name if v & bit else name + "'"
        out.append(lits or "1")
    if "1" in out:
        return "1"
    return " + ".join(out)


def canonical_sop(varnames, minterms):
    n = len(varnames)
    if not minterms:
        return "0"
    return " + ".join("".join(name if (m >> (n - 1 - i)) & 1 else name + "'" for i, name in enumerate(varnames))
                      for m in sorted(minterms))


# ============================================================ netlist compilation

def _who(c):
    t = c.get("type")
    if t == "IN":
        return "input %s" % c.get("name", c.get("id"))
    if t == "OUT":
        return "output %s" % c.get("name", c.get("id"))
    if t == "MUX":
        nice = "%dx1 MUX" % int(c.get("size", 2))
    elif t == "DEC":
        n = int(c.get("n", 2))
        nice = "%dx%d decoder" % (n, 2 ** n)
    else:
        nice = NICE.get(t, "%s component" % t)
    lab = " (%s)" % c["label"] if c.get("label") else ""
    return "the %s %s%s" % (nice, c.get("id"), lab)


def comp_pins(c):
    """(input pins, optional input pins, output pins) of a component dict."""
    t = c["type"]
    if t == "IN" or t == "CONST":
        return [], [], ["out"]
    if t == "OUT":
        return ["in"], [], []
    if t in GATES:
        n = int(c.get("n", 2))
        return ["in%d" % i for i in range(n)], [], ["out"]
    if t in ("NOT", "BUF"):
        return ["in"], [], ["out"]
    if t == "TRI":
        return ["in", "en"], [], ["out"]
    if t == "HA":
        return ["a", "b"], [], ["s", "c"]
    if t == "FA":
        return ["a", "b", "cin"], [], ["s", "cout"]
    if t == "MUX":
        size = int(c.get("size", 2))
        k = size.bit_length() - 1
        return ["i%d" % i for i in range(size)] + ["s%d" % i for i in range(k)], ["en"], ["y"]
    if t == "DEC":
        n = int(c.get("n", 2))
        ins = ["a%d" % i for i in range(n)]
        if c.get("enable", "none") != "none":
            ins.append("en")
        return ins, [], ["d%d" % i for i in range(2 ** n)]
    if t == "ENC":
        n = int(c.get("n", 4))
        outs = ["x", "y", "v"] if n == 4 else ["x", "y", "z", "v"]
        return ["d%d" % i for i in range(n)], [], outs
    if t == "ADD4":
        return ["a%d" % i for i in range(4)] + ["b%d" % i for i in range(4)] + ["cin"], [], \
            ["s%d" % i for i in range(4)] + ["cout"]
    if t == "DFF":
        return ["d", "clk"], [], ["q", "qn"]
    if t == "TFF":
        return ["t", "clk"], [], ["q", "qn"]
    if t == "JKFF":
        return ["j", "k", "clk"], [], ["q", "qn"]
    if t == "SRLATCH":
        return ["s", "r"], [], ["q", "qn"]
    if t == "DLATCH":
        return ["d", "en"], [], ["q", "qn"]
    raise KeyError(t)


def _param_errors(c):
    t, errs = c["type"], []
    if t in GATES:
        n = c.get("n", 2)
        if not isinstance(n, int) or not 2 <= n <= 8:
            errs.append("%s has n=%r inputs; gates take 2 to 8 inputs" % (_who(c), n))
        for k in c.get("invert", []) or []:
            if not isinstance(k, int) or not 0 <= k < (n if isinstance(n, int) else 2):
                errs.append("%s has a bubble on input %r, which does not exist" % (_who(c), k))
    if t == "MUX" and c.get("size", 2) not in (2, 4, 8):
        errs.append("%s has size %r; a MUX is 2x1, 4x1 or 8x1" % (_who(c), c.get("size")))
    if t == "DEC":
        if c.get("n", 2) not in (1, 2, 3, 4):
            errs.append("%s has n=%r; use a 2x4 or 3x8 decoder" % (_who(c), c.get("n")))
        if c.get("enable", "none") not in ("none", "high", "low"):
            errs.append("%s: enable must be none, high or low" % _who(c))
    if t == "ENC":
        if c.get("n", 4) not in (4, 8):
            errs.append("%s has n=%r; encoders are 4-input or 8-input" % (_who(c), c.get("n")))
        if c.get("priority", "high-index") not in ("high-index", "low-index"):
            errs.append("%s: priority must be high-index or low-index" % _who(c))
    if t == "CONST" and str(c.get("value", 0)) not in ("0", "1"):
        errs.append("%s must have value 0 or 1" % _who(c))
    if t == "TRI" and c.get("active", "high") not in ("high", "low"):
        errs.append("%s: active must be high or low" % _who(c))
    return errs


class Compiled:
    """Netlist resolved into nets. Built by compile_netlist(); .errors lists problems, .warnings minor ones."""

    def __init__(self):
        self.comps = {}          # id -> component dict
        self.order = []          # ids in component order
        self.net_of = {}         # (id, pin) -> net index
        self.nets = []           # [{"drivers":[(id,pin)], "readers":[(id,pin)]}]
        self.errors = []
        self.warnings = []
        self.loops = []          # combinational loops (lists of ids)


def _endpoint(s, comps, ends_errors):
    s = str(s)
    if "." in s:
        cid, pin = s.rsplit(".", 1)
    else:
        cid, pin = s, None
    if cid not in comps:
        ends_errors.append("a wire is connected to '%s' but there is no component %s" % (s, cid))
        return None
    c = comps[cid]
    try:
        ins, opt, outs = comp_pins(c)
    except KeyError:
        return None
    if pin is None:
        if len(outs) == 1 and not ins:
            pin = outs[0]
        elif len(ins) == 1 and not outs:
            pin = ins[0]
        elif len(outs) == 1:
            pin = outs[0]
        else:
            ends_errors.append("a wire is connected to '%s': say which pin of %s (one of %s)"
                               % (s, _who(c), ", ".join(ins + opt + outs)))
            return None
    if pin not in ins + opt + outs:
        ends_errors.append("%s has no pin '%s' (its pins are %s)" % (_who(c), pin, ", ".join(ins + opt + outs)))
        return None
    return (cid, pin)


def compile_netlist(netlist):
    """Resolve a NETLIST dict into nets and check its structure."""
    cp = Compiled()
    comps = netlist.get("components", [])
    for c in comps:
        cid = c.get("id")
        if cid is None:
            cp.errors.append("a component has no id: %r" % (c,))
            continue
        cid = str(cid)
        if cid in cp.comps:
            cp.errors.append("two components share the id %s" % cid)
            continue
        if c.get("type") not in ALL_TYPES:
            cp.errors.append("component %s has unknown type %r (known: %s)" % (cid, c.get("type"),
                                                                               ", ".join(ALL_TYPES)))
            continue
        c = dict(c)
        c["id"] = cid
        cp.comps[cid] = c
        cp.order.append(cid)
        cp.errors.extend(_param_errors(c))
    # union-find over pin endpoints
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for w in netlist.get("wires", []):
        a = _endpoint(w.get("from"), cp.comps, cp.errors)
        b = _endpoint(w.get("to"), cp.comps, cp.errors)
        if a is None or b is None:
            continue
        parent[find(a)] = find(b)
    groups = {}
    for ep in list(parent):
        groups.setdefault(find(ep), []).append(ep)
    for members in groups.values():
        net = {"drivers": [], "readers": []}
        for cid, pin in sorted(members):
            ins, opt, outs = comp_pins(cp.comps[cid])
            (net["drivers"] if pin in outs else net["readers"]).append((cid, pin))
        idx = len(cp.nets)
        cp.nets.append(net)
        for ep in members:
            cp.net_of[ep] = idx
    # driver rules
    for net in cp.nets:
        d = net["drivers"]
        if len(d) > 1:
            tri = [x for x in d if cp.comps[x[0]]["type"] == "TRI"]
            if len(tri) != len(d):
                names = " and ".join("%s.%s" % x for x in d)
                cp.errors.append("one wire is driven by %s; only three-state buffers may share an output line"
                                 % names)
    # floating inputs
    for cid in cp.order:
        c = cp.comps[cid]
        ins, opt, outs = comp_pins(c)
        for pin in ins:
            n = cp.net_of.get((cid, pin))
            if n is None or not cp.nets[n]["drivers"]:
                if c["type"] == "OUT":
                    cp.errors.append("%s is not connected to anything" % _who(c))
                elif len(ins) == 1:
                    cp.errors.append("%s has its input unconnected" % _who(c))
                else:
                    cp.errors.append("%s has input %s unconnected" % (_who(c), pin))
        for pin in opt:
            n = cp.net_of.get((cid, pin))
            if n is not None and not cp.nets[n]["drivers"]:
                cp.errors.append("%s has input %s connected to a wire with no source" % (_who(c), pin))
        if c["type"] == "IN" and (cid, "out") not in cp.net_of:
            cp.warnings.append("%s is not used" % _who(c))
        if c["type"] not in ("IN", "OUT", "CONST") and outs and \
                not any(cp.nets[cp.net_of[(cid, p)]]["readers"] for p in outs if (cid, p) in cp.net_of):
            cp.warnings.append("the output of %s is not used" % _who(c))
    cp.loops = _find_loops(cp)
    for loop in cp.loops:
        cp.errors.append("combinational loop: %s (feedback is only allowed through a flip-flop or latch)"
                         % " -> ".join(loop + [loop[0]]))
    return cp


def _succ(cp, cid, through_storage=False):
    """Components whose inputs are driven by cid's outputs (skipping edges into storage elements)."""
    c = cp.comps[cid]
    _, _, outs = comp_pins(c)
    res = []
    for p in outs:
        n = cp.net_of.get((cid, p))
        if n is None:
            continue
        for rid, rpin in cp.nets[n]["readers"]:
            rt = cp.comps[rid]["type"]
            if not through_storage and (rt in SEQUENTIAL or rt in LATCHES):
                continue
            if rid not in res:
                res.append(rid)
    return res


def _find_loops(cp):
    color, loops, stack = {}, [], []

    def dfs(u):
        color[u] = 1
        stack.append(u)
        for v in _succ(cp, u):
            if color.get(v) == 1:
                loop = stack[stack.index(v):]
                if sorted(loop) not in [sorted(x) for x in loops]:
                    loops.append(list(loop))
            elif color.get(v) is None:
                dfs(v)
        stack.pop()
        color[u] = 2

    for cid in cp.order:
        if color.get(cid) is None:
            dfs(cid)
    return loops


def validate(netlist):
    """List of student-readable error strings (empty list = the circuit can be simulated)."""
    return compile_netlist(netlist).errors


def lint(netlist):
    cp = compile_netlist(netlist)
    return cp.errors, cp.warnings


# ============================================================ simulation

def _v(x):
    return x if x in ("0", "1") else "X"


def _gate(t, vals):
    vals = [_v(x) for x in vals]
    if t in ("AND", "NAND"):
        r = "0" if "0" in vals else ("1" if all(x == "1" for x in vals) else "X")
    elif t in ("OR", "NOR"):
        r = "1" if "1" in vals else ("0" if all(x == "0" for x in vals) else "X")
    else:
        if "X" in vals:
            return "X"
        r = str(sum(int(x) for x in vals) % 2)
    if t in ("NAND", "NOR", "XNOR"):
        r = {"0": "1", "1": "0"}.get(r, "X")
    return r


def _not(x):
    return {"0": "1", "1": "0"}.get(x, "X")


def _bits_to_int(vals):
    """LSB-first list of '0'/'1' -> int, or None if any unknown."""
    if any(v not in ("0", "1") for v in vals):
        return None
    return sum(int(v) << i for i, v in enumerate(vals))


def _eval_comp(c, iv, state):
    """iv: pin -> value. Returns pin -> value for outputs. state: dict for storage elements (read only here)."""
    t = c["type"]
    if t == "CONST":
        return {"out": str(c.get("value", 0))}
    if t in GATES:
        n = int(c.get("n", 2))
        inv = set(c.get("invert", []) or [])
        vals = [_not(iv["in%d" % i]) if i in inv else iv["in%d" % i] for i in range(n)]
        return {"out": _gate(t, vals)}
    if t == "NOT":
        return {"out": _not(iv["in"])}
    if t == "BUF":
        return {"out": _v(iv["in"])}
    if t == "TRI":
        en = _v(iv["en"])
        if c.get("active", "high") == "low":
            en = _not(en)
        return {"out": "Z" if en == "0" else (_v(iv["in"]) if en == "1" else "X")}
    if t == "HA":
        return {"s": _gate("XOR", [iv["a"], iv["b"]]), "c": _gate("AND", [iv["a"], iv["b"]])}
    if t == "FA":
        a, b, ci = iv["a"], iv["b"], iv["cin"]
        return {"s": _gate("XOR", [a, b, ci]),
                "cout": _gate("OR", [_gate("AND", [a, b]), _gate("AND", [ci, _gate("XOR", [a, b])])])}
    if t == "MUX":
        size = int(c.get("size", 2))
        k = size.bit_length() - 1
        if "en" in iv and iv["en"] is not None:
            en = _v(iv["en"])
            if en == "0":
                return {"y": "0"}
            if en == "X":
                return {"y": "X"}
        sel = [_v(iv["s%d" % i]) for i in range(k)]
        cands = []
        for idx in range(size):
            if all(s == "X" or int(s) == (idx >> i) & 1 for i, s in enumerate(sel)):
                cands.append(_v(iv["i%d" % idx]))
        return {"y": cands[0] if len(set(cands)) == 1 else "X"}
    if t == "DEC":
        n = int(c.get("n", 2))
        outs = {"d%d" % i: "0" for i in range(2 ** n)}
        mode = c.get("enable", "none")
        if mode != "none":
            en = _v(iv["en"])
            if en == "X":
                return {k: "X" for k in outs}
            if (mode == "high" and en == "0") or (mode == "low" and en == "1"):
                return outs
        idx = _bits_to_int([iv["a%d" % i] for i in range(n)])
        if idx is None:
            return {k: "X" for k in outs}
        outs["d%d" % idx] = "1"
        return outs
    if t == "ENC":
        n = int(c.get("n", 4))
        d = [_v(iv["d%d" % i]) for i in range(n)]
        order = list(range(n - 1, -1, -1)) if c.get("priority", "high-index") == "high-index" else list(range(n))
        code, unknown = None, False
        for i in order:
            if d[i] == "1":
                code = i
                break
            if d[i] == "X":
                unknown = True
                break
        names = ["x", "y"] if n == 4 else ["x", "y", "z"]
        if unknown:
            out = {k: "X" for k in names}
            out["v"] = "X"
            return out
        w = len(names)
        out = {}
        for j, name in enumerate(names):
            out[name] = "0" if code is None else str((code >> (w - 1 - j)) & 1)
        out["v"] = "0" if code is None else "1"
        return out
    if t == "ADD4":
        a = _bits_to_int([iv["a%d" % i] for i in range(4)])
        b = _bits_to_int([iv["b%d" % i] for i in range(4)])
        ci = _bits_to_int([iv["cin"]])
        if None in (a, b, ci):
            return {k: "X" for k in ["s0", "s1", "s2", "s3", "cout"]}
        s = a + b + ci
        out = {"s%d" % i: str((s >> i) & 1) for i in range(4)}
        out["cout"] = str((s >> 4) & 1)
        return out
    if t in SEQUENTIAL or t in LATCHES:
        q = state.get(c["id"], str(c.get("init", 0)))
        if t == "SRLATCH":
            q, qn = _sr_outputs(c, iv, q)
            return {"q": q, "qn": qn}
        if t == "DLATCH":
            en = _v(iv["en"])
            if en == "1":
                q = _v(iv["d"])
            elif en == "X":
                q = "X" if _v(iv["d"]) != q else q
        return {"q": q, "qn": _not(q)}
    raise KeyError(t)


def _sr_outputs(c, iv, q):
    s, r = _v(iv["s"]), _v(iv["r"])
    if c.get("style", "nor") == "nand":            # S'R' latch (Fig 5.4): active-low inputs
        s, r = _not(s), _not(r)
        if s == "1" and r == "1":
            return "1", "1"
    elif s == "1" and r == "1":                     # NOR latch (Fig 5.3): both outputs 0 (forbidden)
        return "0", "0"
    if "X" in (s, r):
        return "X", "X"
    if s == "1":
        return "1", "0"
    if r == "1":
        return "0", "1"
    return q, _not(q)


def _topo(cp):
    indeg = {cid: 0 for cid in cp.order}
    for cid in cp.order:
        for v in _succ(cp, cid):
            indeg[v] += 1
    ready = [cid for cid in cp.order if indeg[cid] == 0]
    out = []
    while ready:
        u = ready.pop(0)
        out.append(u)
        for v in _succ(cp, u):
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
    out += [cid for cid in cp.order if cid not in out]
    return out


class Sim:
    """Evaluator over a compiled netlist. Input values are set by IN *name*."""

    def __init__(self, netlist, allow_loops=False):
        self.cp = compile_netlist(netlist)
        errs = [e for e in self.cp.errors if allow_loops is False or not e.startswith("combinational loop")]
        if errs:
            raise CircuitError(errs)
        self.order = _topo(self.cp)
        self.state = {}
        for cid in self.cp.order:
            c = self.cp.comps[cid]
            if c["type"] in SEQUENTIAL or c["type"] in LATCHES:
                self.state[cid] = str(c.get("init", 0))
        self.netval = ["X"] * len(self.cp.nets)
        self.conflicts = set()

    def input_names(self):
        names = []
        for cid in self.cp.order:
            c = self.cp.comps[cid]
            if c["type"] == "IN":
                nm = c.get("name", cid)
                if nm not in names:
                    names.append(nm)
        return names

    def output_names(self):
        return [self.cp.comps[cid].get("name", cid) for cid in self.cp.order if self.cp.comps[cid]["type"] == "OUT"]

    def _in(self, cid, pin):
        n = self.cp.net_of.get((cid, pin))
        return None if n is None else self.netval[n]

    def _resolve(self, n, produced):
        drivers = self.cp.nets[n]["drivers"]
        vals = [produced.get(d, "X") for d in drivers]
        if len(vals) == 1:
            return vals[0]
        if not vals:
            return "X"
        live = [v for v in vals if v != "Z"]
        if not live:
            return "Z"
        if len(live) == 1:
            return live[0]
        return live[0] if len(set(live)) == 1 else "X"

    def settle(self, inputs):
        """inputs: name -> '0'/'1'. Propagates until stable; returns {output name: value}."""
        produced = {}
        for _ in range(4 * len(self.order) + 4):
            changed = False
            for cid in self.order:
                c = self.cp.comps[cid]
                if c["type"] == "IN":
                    nm = c.get("name", cid)
                    outv = {"out": str(inputs.get(nm, "X"))}
                elif c["type"] == "OUT":
                    continue
                else:
                    ins, opt, _ = comp_pins(c)
                    iv = {p: self._in(cid, p) for p in ins}
                    for p in opt:
                        if (cid, p) in self.cp.net_of:
                            iv[p] = self._in(cid, p)
                    outv = _eval_comp(c, iv, self.state)
                for p, val in outv.items():
                    produced[(cid, p)] = val
                    n = self.cp.net_of.get((cid, p))
                    if n is None:
                        continue
                    new = self._resolve(n, produced)
                    if new != self.netval[n]:
                        self.netval[n] = new
                        changed = True
            if not changed:
                break
        for n, net in enumerate(self.cp.nets):   # bus conflict: two enabled three-state outputs on one line
            if len(net["drivers"]) > 1 and sum(produced.get(d, "X") != "Z" for d in net["drivers"]) > 1:
                self.conflicts.add(n)
        for cid in self.cp.order:              # latches remember their (transparent) value
            c = self.cp.comps[cid]
            if c["type"] in LATCHES:
                ins, _, _ = comp_pins(c)
                o = _eval_comp(c, {p: self._in(cid, p) for p in ins}, self.state)
                if o["q"] != o["qn"]:            # not the forbidden S = R = 1 (NOR) / 0 (NAND) state
                    self.state[cid] = o["q"]
        return self.outputs()

    def outputs(self):
        res = {}
        for cid in self.cp.order:
            c = self.cp.comps[cid]
            if c["type"] == "OUT":
                res[c.get("name", cid)] = self._in(cid, "in") or "X"
        return res

    def sample(self):
        """Flip-flop data inputs right now (taken just before a clock edge)."""
        data = {}
        for cid in self.cp.order:
            c = self.cp.comps[cid]
            if c["type"] in SEQUENTIAL:
                ins, _, _ = comp_pins(c)
                data[cid] = {p: _v(self._in(cid, p)) for p in ins if p != "clk"}
        return data

    def clock_edge(self, prev_clk, new_clk, data):
        """Update flip-flops whose clock went prev->new (pos or neg edge per FF) using sampled data.
        Returns True if any flip-flop was triggered."""
        updates = {}
        for cid, d in data.items():
            c = self.cp.comps[cid]
            before, after = prev_clk.get(cid), new_clk.get(cid)
            edge = c.get("edge", "pos")
            if not ((edge == "pos" and before == "0" and after == "1") or
                    (edge == "neg" and before == "1" and after == "0")):
                continue
            q = self.state[cid]
            if c["type"] == "DFF":
                nq = d["d"]
            elif c["type"] == "TFF":
                nq = q if d["t"] == "0" else (_not(q) if d["t"] == "1" else "X")
            else:
                nq = {("0", "0"): q, ("0", "1"): "0", ("1", "0"): "1", ("1", "1"): _not(q)}.get((d["j"], d["k"]), "X")
            updates[cid] = nq
        self.state.update(updates)
        return bool(updates)

    def clk_values(self):
        return {cid: self._in(cid, "clk") for cid in self.cp.order if self.cp.comps[cid]["type"] in SEQUENTIAL}

    def step(self, vals):
        """Apply new input values: data sampled before the change, clock edges detected, then re-settle."""
        data, before = self.sample(), self.clk_values()
        self.settle(vals)
        if self.clock_edge(before, self.clk_values(), data):
            self.settle(vals)
        return self.outputs()


def is_sequential(netlist):
    return any(c.get("type") in SEQUENTIAL + LATCHES for c in netlist.get("components", []))


def truth_table(netlist, inputs=None, outputs=None):
    """Combinational truth table. Returns {"inputs":[names], "outputs":[names], "rows":[[out values]...],
    "full_rows":[[input bits..., output values...]], "conflicts":[row indexes with bus conflicts]}.
    rows follow ascending input order (first input = MSB); values '0','1','Z','X'."""
    if is_sequential(netlist):
        raise CircuitError(["this circuit has flip-flops or latches; use simulate_sequence() instead"])
    sim = Sim(netlist)
    names = sim.input_names()
    if inputs:
        missing = [n for n in names if n not in inputs]
        if missing:
            raise CircuitError(["the circuit has input%s %s that the question does not list (%s)"
                                % ("s" if len(missing) > 1 else "", ", ".join(missing), ", ".join(inputs))])
        names = list(inputs)
    outs = list(outputs) if outputs else sim.output_names()
    rows, full, conflicts = [], [], []
    for i, bits in enumerate(itertools.product("01", repeat=len(names))):
        sim.conflicts = set()
        res = sim.settle(dict(zip(names, bits)))
        vals = [res.get(o, "X") for o in outs]
        rows.append(vals)
        full.append(list(bits) + vals)
        if sim.conflicts:
            conflicts.append(i)
    return {"inputs": names, "outputs": outs, "rows": rows, "full_rows": full, "conflicts": conflicts}


def evaluate(netlist, values):
    """One input combination: values {name: 0/1 or '0'/'1'} -> {output: value}."""
    sim = Sim(netlist)
    return sim.settle({k: str(v) for k, v in values.items()})


def simulate_sequence(netlist, input_waves, clock=None, init=None):
    """Sequential simulation.
    input_waves: {input name: "0110..."} one char per slot.
    clock: name of the IN that drives the flip-flop clocks.
      * clock wave given in input_waves -> slot-by-slot; flip-flops trigger on the edge between slots
        (data sampled from the previous slot's settled values).
      * clock not in input_waves (or None) -> cycle mode: each slot = apply inputs, read outputs (Mealy outputs
        of the present state), then one full clock pulse 0->1->0.
    init: {component id: '0'/'1'} initial flip-flop states (default component "init" or 0).
    Returns {"slots":[{"t":i,"inputs":{},"state":{ff id: q},"outputs":{},"next_state":{}}], "outputs":{name: wave}}."""
    sim = Sim(netlist, allow_loops=True)
    if init:
        sim.state.update({k: str(v) for k, v in init.items()})
    length = max((len(w) for w in input_waves.values()), default=0)
    ffs = [cid for cid in sim.cp.order if sim.cp.comps[cid]["type"] in SEQUENTIAL + LATCHES]
    names = sim.input_names()
    slots = []
    cycle_mode = clock is None or clock not in input_waves
    for t in range(length):
        vals = {n: (input_waves[n][t] if n in input_waves and t < len(input_waves[n]) else "0") for n in names}
        if cycle_mode:
            if clock:
                vals[clock] = "0"
            sim.step(vals)
            present = {cid: sim.state[cid] for cid in ffs}
            outs = sim.outputs()
            if clock:
                sim.step(dict(vals, **{clock: "1"}))
                sim.step(dict(vals, **{clock: "0"}))
            slots.append({"t": t, "inputs": {k: v for k, v in vals.items() if k != clock}, "state": present,
                          "outputs": outs, "next_state": {cid: sim.state[cid] for cid in ffs}})
        else:
            sim.step(vals)
            st = {cid: sim.state[cid] for cid in ffs}
            slots.append({"t": t, "inputs": dict(vals), "state": st, "outputs": sim.outputs(), "next_state": st})
    waves = {}
    for s in slots:
        for k, v in s["outputs"].items():
            waves[k] = waves.get(k, "") + (v if v in "01" else "x")
    return {"slots": slots, "outputs": waves}


# ============================================================ checking a drawn circuit

def check(netlist, spec):
    """Check a student's circuit against a check spec ({"circuit": {...}} or the inner dict).
    Inner keys: outputs {name: expr | "Σ(..)" | {"minterms":[..],"dontcare":[..]}}, vars (input order),
    allowed [types], only [types], require {type: count | {"min":a,"max":b}}, max_gate_inputs n,
    max_gates n (alias gates_max). Returns a list of problems (empty = PASS)."""
    spec = spec.get("circuit", spec) if isinstance(spec, dict) else {}
    problems = []
    cp = compile_netlist(netlist)
    problems.extend(cp.errors)
    comps = [cp.comps[c] for c in cp.order]
    # component constraints
    for key in ("allowed", "only"):
        lim = spec.get(key)
        if not lim:
            continue
        lim_u = [x.upper() for x in lim]
        bad = {}
        for c in comps:
            if c["type"] not in FREE_TYPES and c["type"] not in lim_u:
                bad.setdefault(c["type"], []).append(c["id"])
        for t, ids in bad.items():
            what = "%s%s %s" % (NICE.get(t, t).split(" (")[0], "s" if len(ids) > 1 else "", ", ".join(ids))
            if key == "only":
                problems.append("only %s may be used, but the circuit has the %s" % (", ".join(lim_u), what))
            else:
                problems.append("the %s %s not allowed here (allowed: %s)" % (
                    what, "are" if len(ids) > 1 else "is", ", ".join(lim_u)))
    mgi = spec.get("max_gate_inputs")
    if mgi:
        for c in comps:
            if c["type"] in GATES and int(c.get("n", 2)) > int(mgi):
                problems.append("%s has %d inputs; at most %d are allowed" % (_who(c), int(c.get("n", 2)), mgi))
    mg = spec.get("max_gates", spec.get("gates_max"))
    if mg is not None:
        ng = sum(1 for c in comps if c["type"] not in FREE_TYPES)
        if ng > int(mg):
            problems.append("the circuit uses %d components; at most %d are allowed" % (ng, mg))
    for t, want in (spec.get("require") or {}).items():
        have = sum(1 for c in comps if c["type"] == t.upper())
        lo, hi = (want.get("min", 0), want.get("max", 10 ** 9)) if isinstance(want, dict) else (want, want)
        if not lo <= have <= hi:
            exp = ("exactly %d" % lo) if lo == hi else ("%s to %s" % (lo, hi if hi < 10 ** 9 else "any"))
            problems.append("the design needs %s %s%s; it has %d" % (exp, NICE.get(t.upper(), t.upper()),
                                                                     "s" if lo != 1 else "", have))
    outs_spec = spec.get("outputs") or {}
    if not outs_spec or cp.errors:
        return problems
    if is_sequential(netlist):
        problems.append("the circuit contains flip-flops/latches; a combinational circuit was asked for")
        return problems
    sim = Sim(netlist)
    in_names = sim.input_names()
    out_names = sim.output_names()
    want_vars = list(spec.get("vars") or spec.get("inputs") or [])
    fns = {}
    exp_vars = list(want_vars)
    for name, exp in outs_spec.items():
        try:
            f, vs = function_of(exp, want_vars or in_names)
        except Exception as e:  # noqa: BLE001
            problems.append("cannot read the expected function for %s: %s" % (name, e))
            continue
        fns[name] = f
        for v in vs:
            if v not in exp_vars:
                exp_vars.append(v)
    for v in exp_vars:
        if v not in in_names:
            problems.append("the circuit has no input named %s" % v)
    if want_vars:
        extra = [v for v in in_names if v not in want_vars]
        if extra:
            problems.append("the circuit has extra input%s %s (expected inputs: %s)"
                            % ("s" if len(extra) > 1 else "", ", ".join(extra), ", ".join(want_vars)))
    for name in fns:
        if name not in out_names:
            problems.append("the circuit has no output named %s (outputs: %s)" % (name, ", ".join(out_names) or "none"))
    if problems:
        return problems
    allv = list(dict.fromkeys(exp_vars + in_names))
    wrong = {}
    for bits in itertools.product("01", repeat=len(allv)):
        env = dict(zip(allv, bits))
        sim.conflicts = set()
        res = sim.settle(env)
        for name, f in fns.items():
            want = f({k: int(v) for k, v in env.items()})
            if want is None:
                continue
            got = res.get(name)
            if got != str(want):
                wrong.setdefault(name, []).append((env, got, want))
        if sim.conflicts:
            wrong.setdefault("_bus", []).append((env, None, None))
    for name, rows in wrong.items():
        if name == "_bus":
            problems.append("bus conflict: two enabled three-state buffers drive the same line (e.g. %s)"
                            % " ".join("%s=%s" % kv for kv in rows[0][0].items()))
            continue
        ex = "; ".join("%s: circuit gives %s, expected %s" % (" ".join("%s=%s" % kv for kv in env.items()), got, want)
                       for env, got, want in rows[:3])
        problems.append("%s is wrong for %d input combination%s (%s%s)" % (
            name, len(rows), "s" if len(rows) > 1 else "", ex, "; ..." if len(rows) > 3 else ""))
    return problems


# ============================================================ propagation delay

def _delay_of(c, delays):
    if c["type"] in ("IN", "OUT", "CONST"):
        return 0
    if "delay" in c:
        return c["delay"]
    if isinstance(delays, (int, float)):
        d = delays
        bubble = 0
    else:
        d = delays.get(c["type"], delays.get("default", 10))
        bubble = delays.get("bubble", 0)
    if c.get("invert"):
        d += bubble
    return d


def propagation_delay(netlist, delays=10):
    """Longest input->output path. delays: number (every gate) or {"default":10, "XOR":20, "NOT":5, "bubble":0}.
    Returns {"total", "path":[ids], "path_text", "outputs":{name: {"time","path"}}, "arrival":{id: t}, "steps":[..]}."""
    cp = compile_netlist(netlist)
    if cp.errors:
        raise CircuitError(cp.errors)
    order = _topo(cp)
    arrival, via = {}, {}
    for cid in order:
        c = cp.comps[cid]
        if c["type"] == "IN":
            arrival[cid], via[cid] = 0, None
            continue
        if c["type"] == "CONST":
            arrival[cid], via[cid] = None, None
            continue
        if c["type"] in SEQUENTIAL:
            arrival[cid], via[cid] = 0, None        # a flip-flop output starts a new path
            continue
        ins, opt, _ = comp_pins(c)
        best, src = None, None
        for p in ins + opt:
            n = cp.net_of.get((cid, p))
            if n is None:
                continue
            for did, _dp in cp.nets[n]["drivers"]:
                a = arrival.get(did)
                if a is not None and (best is None or a > best):
                    best, src = a, did
        arrival[cid] = None if best is None else best + _delay_of(c, delays)
        via[cid] = src
    outputs = {}
    for cid in cp.order:
        c = cp.comps[cid]
        if c["type"] != "OUT" or arrival.get(cid) is None:
            continue
        path, cur = [], cid
        while cur is not None:
            path.append(cur)
            cur = via[cur]
        outputs[c.get("name", cid)] = {"time": arrival[cid], "path": path[::-1]}
    if not outputs:
        return {"total": 0, "path": [], "path_text": "", "outputs": {}, "arrival": arrival, "steps": []}
    worst = max(outputs, key=lambda k: outputs[k]["time"])

    def describe(path):
        bits = []
        for cid in path:
            c = cp.comps[cid]
            if c["type"] in ("IN", "OUT"):
                bits.append(c.get("name", cid))
            else:
                nm = NICE.get(c["type"], c["type"]).split(" (")[0]
                if c["type"] == "MUX":
                    nm = "%sx1 MUX" % c.get("size", 2)
                if c.get("invert"):
                    nm += " with inverted input"
                bits.append("%s %s (%g ns)" % (nm, cid, _delay_of(c, delays)))
        return " -> ".join(bits)

    steps = ["Delays: " + (("every gate %g ns" % delays) if isinstance(delays, (int, float)) else
                           ", ".join("%s %g ns" % (k, v) for k, v in delays.items()))]
    for cid in order:
        c = cp.comps[cid]
        if c["type"] in ("IN", "OUT", "CONST") or arrival.get(cid) is None:
            continue
        lab = " [%s]" % c["label"] if c.get("label") else ""
        steps.append("%s%s output settles at %g ns (latest input at %g ns + %g ns)" % (
            _who(c)[4:], lab, arrival[cid], arrival[cid] - _delay_of(c, delays), _delay_of(c, delays)))
    for name, o in outputs.items():
        steps.append("output %s: %g ns via %s" % (name, o["time"], describe(o["path"])))
    steps.append("Total propagation delay = longest path = %g ns (output %s)" % (outputs[worst]["time"], worst))
    return {"total": outputs[worst]["time"], "path": outputs[worst]["path"], "path_text": describe(outputs[worst]["path"]),
            "outputs": outputs, "arrival": arrival, "steps": steps, "critical_output": worst}


# ============================================================ analysis (Mano 4.3)

def _comp_exprs(c, ins):
    """Output-pin -> AST in terms of the given input-pin ASTs."""
    t = c["type"]
    if t in GATES:
        n = int(c.get("n", 2))
        inv = set(c.get("invert", []) or [])
        args = [("not", ins["in%d" % i]) if i in inv else ins["in%d" % i] for i in range(n)]
        base = {"AND": "and", "NAND": "and", "OR": "or", "NOR": "or", "XOR": "xor", "XNOR": "xor"}[t]
        e = (base, args)
        if t in ("NAND", "NOR", "XNOR"):
            e = ("not", e) if t != "XNOR" else ("xnor", args)
        return {"out": e}
    if t == "NOT":
        return {"out": ("not", ins["in"])}
    if t == "BUF":
        return {"out": ins["in"]}
    if t == "CONST":
        return {"out": ("c", int(c.get("value", 0)))}
    if t == "HA":
        return {"s": ("xor", [ins["a"], ins["b"]]), "c": ("and", [ins["a"], ins["b"]])}
    if t == "FA":
        a, b, ci = ins["a"], ins["b"], ins["cin"]
        return {"s": ("xor", [a, b, ci]), "cout": ("or", [("and", [a, b]), ("and", [ci, ("xor", [a, b])])])}
    if t == "MUX":
        size = int(c.get("size", 2))
        k = size.bit_length() - 1
        terms = []
        for idx in range(size):
            lits = [ins["s%d" % i] if (idx >> i) & 1 else ("not", ins["s%d" % i]) for i in range(k - 1, -1, -1)]
            terms.append(("and", lits + [ins["i%d" % idx]]))
        e = ("or", terms)
        if "en" in ins:
            e = ("and", [ins["en"], e])
        return {"y": e}
    if t == "DEC":
        n = int(c.get("n", 2))
        out = {}
        for idx in range(2 ** n):
            lits = [ins["a%d" % i] if (idx >> i) & 1 else ("not", ins["a%d" % i]) for i in range(n - 1, -1, -1)]
            mode = c.get("enable", "none")
            if mode == "high":
                lits.append(ins["en"])
            elif mode == "low":
                lits.append(("not", ins["en"]))
            out["d%d" % idx] = ("and", lits)
        return out
    raise CircuitError(["analysis of %s is not supported (gates, HA, FA, MUX and decoders only)" % _who(c)])


def simplify(ast):
    """Remove double complements and flatten nested AND/OR (x'' = x, (ab)c = abc)."""
    k = ast[0]
    if k in ("v", "c", "ext"):
        return ast
    if k == "not":
        inner = simplify(ast[1])
        if inner[0] == "not":
            return inner[1]
        if inner[0] == "c":
            return ("c", 1 - inner[1])
        return ("not", inner)
    kids = []
    for a in ast[1]:
        a = simplify(a)
        if a[0] == k and k in ("and", "or", "xor"):
            kids.extend(a[1])
        else:
            kids.append(a)
    return (k, kids)


def _subst(ast, defs):
    k = ast[0]
    if k == "v":
        return _subst(defs[ast[1]], defs) if ast[1] in defs else ast
    if k == "c":
        return ast
    if k == "not":
        return ("not", _subst(ast[1], defs))
    return (k, [_subst(a, defs) for a in ast[1]])


def analyze(netlist):
    """Mano 4.3 analysis. Names every gate output (component "label", else the output it drives, else T1, T2, ...;
    an inverter on a named signal X is called X'), writes each signal in terms of earlier names, then substitutes.
    Returns {"vars":[inputs], "signals":[{"name","symbolic","expanded"}], "outputs":{name:{"symbolic","expanded",
    "minterms","canonical","sop"}}, "steps":[text lines]}."""
    cp = compile_netlist(netlist)
    if cp.errors:
        raise CircuitError(cp.errors)
    if is_sequential(netlist):
        raise CircuitError(["analysis of circuits with flip-flops: use seqlogic.analyze()"])
    order = _topo(cp)
    in_names = []
    netname = {}
    used = set()
    for cid in cp.order:
        c = cp.comps[cid]
        if c["type"] == "IN":
            nm = c.get("name", cid)
            if nm not in in_names:
                in_names.append(nm)
            used.add(nm)
    for cid in cp.order:
        c = cp.comps[cid]
        if c["type"] == "OUT":
            used.add(c.get("name", cid))
        if c.get("label"):
            used.add(c["label"])
    defs = {}                 # name -> AST in terms of names
    signals = []
    counter = [0]

    def fresh():
        while True:
            counter[0] += 1
            nm = "T%d" % counter[0]
            if nm not in used:
                used.add(nm)
                return nm

    def net_ast(cid, pin):
        n = cp.net_of[(cid, pin)]
        return netname[n]

    for cid in order:
        c = cp.comps[cid]
        t = c["type"]
        if t == "IN":
            if (cid, "out") in cp.net_of:
                netname[cp.net_of[(cid, "out")]] = ("v", c.get("name", cid))
            continue
        if t == "OUT":
            continue
        ins, opt, outs = comp_pins(c)
        iv = {p: net_ast(cid, p) for p in ins}
        for p in opt:
            if (cid, p) in cp.net_of:
                iv[p] = net_ast(cid, p)
        exprs = _comp_exprs(c, iv)
        for p in outs:
            if (cid, p) not in cp.net_of:
                continue
            n = cp.net_of[(cid, p)]
            e = simplify(exprs[p])
            readers = cp.nets[n]["readers"]
            drives_out = [cp.comps[r].get("name", r) for r, rp in readers if cp.comps[r]["type"] == "OUT"]
            body = e[1] if e[0] == "not" and e[1][0] in ("and", "or", "xor", "xnor") else e
            simple_in = all(_is_simple(a, in_names) for a in (body[1] if body[0] in ("and", "or", "xor", "xnor")
                                                               else [body]))
            if t in ("CONST", "BUF") or (t == "NOT" and _is_simple(e, in_names)):
                netname[n] = e                     # x' of an input: written inline, never named
                continue
            if not drives_out and not c.get("label") and len(readers) == 1 and t in GATES and simple_in \
                    and len(outs) == 1:
                netname[n] = e                     # unlabeled 2-level product/sum used once: inline (AB in F2)
                continue
            if drives_out:
                name = drives_out[0]
            elif c.get("label") and len(outs) == 1:
                name = c["label"]
            elif t == "NOT" and e[1][0] == "v":
                name = e[1][1] + "'"
                if name in used:
                    name = fresh()
            else:
                name = fresh()
            used.add(name)
            defs[name] = e
            netname[n] = ("v", name)
            signals.append(name)
    out = {"vars": in_names, "signals": [], "outputs": {}, "steps": []}
    sig_expanded = {}
    for name in signals:
        exp = simplify(_subst(defs[name], defs))
        sig_expanded[name] = exp
        out["signals"].append({"name": name, "symbolic": fmt_expr(defs[name]), "expanded": fmt_expr(exp)})
    steps = out["steps"]
    steps.append("Step 1-2: label every gate output and write its function (Mano 4.3, p.127):")
    for s in out["signals"]:
        if s["name"] == s["symbolic"]:          # X' = complement of the named signal X: obvious, not listed
            continue
        line = "  %s = %s" % (s["name"], s["symbolic"])
        if s["symbolic"] != s["expanded"]:
            line += "   (= %s)" % s["expanded"]
        steps.append(line)
    steps.append("Step 4: substitute to get each output in terms of the inputs %s:" % ", ".join(in_names))
    for cid in cp.order:
        c = cp.comps[cid]
        if c["type"] != "OUT":
            continue
        name = c.get("name", cid)
        src = netname[cp.net_of[(cid, "in")]]
        sym = defs[name] if name in defs else src
        exp = simplify(_subst(src, defs))
        ms = []
        for i, bits in enumerate(itertools.product((0, 1), repeat=len(in_names))):
            if eval_expr(exp, dict(zip(in_names, bits))):
                ms.append(i)
        info = {"symbolic": fmt_expr(sym), "expanded": fmt_expr(exp), "minterms": ms,
                "canonical": canonical_sop(in_names, ms), "sop": minimize(in_names, ms)}
        out["outputs"][name] = info
        chain = [name, fmt_expr(sym)]
        one_level = fmt_expr(simplify(_subst1(sym, defs)))
        if one_level not in chain:
            chain.append(one_level)
        if info["expanded"] not in chain:
            chain.append(info["expanded"])
        steps.append("  " + " = ".join(chain))
        steps.append("     = Σm(%s) = %s" % (", ".join(map(str, ms)), info["canonical"]))
        steps.append("     minimal SOP: %s = %s" % (name, info["sop"]))
    return out


def _is_simple(a, in_names):
    return (a[0] == "v" and a[1] in in_names) or a[0] == "c" or \
        (a[0] == "not" and a[1][0] == "v" and a[1][1] in in_names)


def _subst1(ast, defs):
    """Substitute one level (names -> their symbolic definitions)."""
    k = ast[0]
    if k == "v":
        return defs.get(ast[1], ast)
    if k == "c":
        return ast
    if k == "not":
        return ("not", _subst1(ast[1], defs))
    return (k, [_subst1(a, defs) for a in ast[1]])


# ============================================================ netlist building helpers

class NB:
    """Small netlist builder. add() returns the id; wire('g1.out', 'g2.in0')."""

    def __init__(self):
        self.components, self.wires, self.notes = [], [], []
        self._n = {}

    def nid(self, prefix):
        self._n[prefix] = self._n.get(prefix, 0) + 1
        return "%s%d" % (prefix, self._n[prefix])

    def add(self, type_, id=None, x=None, y=None, **params):
        cid = id or self.nid({"IN": "in", "OUT": "out", "CONST": "k"}.get(type_, "g" if type_ in GATES + ("NOT", "BUF")
                                                                           else type_.lower()))
        c = {"id": cid, "type": type_}
        c.update(params)
        if x is not None:
            c["x"], c["y"] = x, y
        self.components.append(c)
        return cid

    def inp(self, name, x=None, y=None):
        return self.add("IN", id=name, name=name, x=x, y=y)

    def out(self, name, src, x=None, y=None):
        cid = self.add("OUT", id="o_" + name, name=name, x=x, y=y)
        self.wire(src, cid + ".in")
        return cid

    def wire(self, a, b, points=None):
        if "." not in a:
            a = a + ".out"
        w = {"from": a, "to": b}
        if points:
            w["points"] = [list(p) for p in points]
        self.wires.append(w)

    def gate(self, type_, srcs, label=None, x=None, y=None, invert=None, id=None):
        params = {}
        if type_ in GATES:
            params["n"] = len(srcs)
        if label:
            params["label"] = label
        if invert:
            params["invert"] = invert
        cid = self.add(type_, id=id, x=x, y=y, **params)
        if type_ in GATES:
            for i, s in enumerate(srcs):
                self.wire(s, "%s.in%d" % (cid, i))
        else:
            self.wire(srcs[0], cid + ".in")
        return cid

    def const(self, v):
        key = "_const%d" % v
        if not hasattr(self, key):
            setattr(self, key, self.add("CONST", id="k%d" % v, value=v))
        return getattr(self, key)

    def netlist(self, caption=None, layout=True):
        nl = {"kind": "circuit", "components": self.components, "wires": self.wires}
        if caption:
            nl["caption"] = caption
        if self.notes:
            nl["notes"] = self.notes
        if layout:
            auto_layout(nl)
        return nl


def auto_layout(netlist, dx=140, dy=80, x0=40, y0=40):
    """Give x,y (20 px grid) to components that have none: inputs left, levels by depth, outputs right."""
    cp = compile_netlist(netlist)
    level = {}
    for cid in _topo(cp):
        c = cp.comps[cid]
        if c["type"] in ("IN", "CONST"):
            level[cid] = 0
            continue
        ins, opt, _ = comp_pins(c)
        lv = 0
        for p in ins + opt:
            n = cp.net_of.get((cid, p))
            if n is None:
                continue
            for did, _ in cp.nets[n]["drivers"]:
                lv = max(lv, level.get(did, 0) + 1)
        level[cid] = lv
    maxlv = max(level.values()) if level else 0
    for cid, c in cp.comps.items():
        if c["type"] == "OUT":
            level[cid] = maxlv + (0 if level.get(cid, 0) > maxlv else 1)
    slots = {}
    byid = {c["id"]: c for c in netlist["components"]}
    for cid in cp.order:
        c = byid[cid]
        lv = level.get(cid, 0)
        k = slots.get(lv, 0)
        h = 1 if c["type"] in GATES + ("IN", "OUT", "CONST", "NOT", "BUF", "TRI") else 2
        slots[lv] = k + h
        if "x" not in c:
            c["x"] = x0 + lv * dx
            c["y"] = y0 + k * dy
    return netlist


# ============================================================ standard circuits (Mano 4.5 - 4.11)

def build_from_expr(text, vars=None, name="F", palette=("AND", "OR", "NOT", "XOR")):
    """Expression -> netlist with n-input AND/OR gates, inverters and XOR (if allowed); one IN per variable."""
    ast = parse_expr(text)
    vs = list(vars) if vars else sorted(expr_vars(ast), key=lambda v: (v[0], int(v[1:] or -1)))
    nb = NB()
    for v in vs:
        nb.inp(v)
    cache = {}

    def build(e):
        key = repr(e)
        if key in cache:
            return cache[key]
        k = e[0]
        if k == "v":
            r = e[1]
        elif k == "c":
            r = nb.const(e[1])
        elif k == "not":
            r = nb.gate("NOT", [build(e[1])])
        elif k in ("xor", "xnor") and "XOR" not in palette:
            a = e[1][0]
            for b in e[1][1:]:
                a2 = ("or", [("and", [a, ("not", b)]), ("and", [("not", a), b])])
                a = a2
            r = build(a if k == "xor" else ("not", a))
        else:
            t = {"and": "AND", "or": "OR", "xor": "XOR", "xnor": "XNOR"}[k]
            srcs = [build(a) for a in e[1]]
            r = nb.gate(t, srcs)
        cache[key] = r
        return r

    nb.out(name, build(ast))
    return nb.netlist()


def build_multi(exprs, vars, palette=("AND", "OR", "NOT", "XOR"), share_inverters=True):
    """{name: expr text} -> one netlist (shared inputs and inverters)."""
    nb = NB()
    for v in vars:
        nb.inp(v)
    cache = {}

    def build(e):
        key = repr(e)
        if key in cache:
            return cache[key]
        k = e[0]
        if k == "v":
            r = e[1]
        elif k == "c":
            r = nb.const(e[1])
        elif k == "not":
            r = nb.gate("NOT", [build(e[1])])
        elif k in ("xor", "xnor") and "XOR" not in palette:
            a = e[1][0]
            for b in e[1][1:]:
                a = ("or", [("and", [a, ("not", b)]), ("and", [("not", a), b])])
            r = build(a if k == "xor" else ("not", a))
        elif len(e[1]) == 1:
            r = build(e[1][0])
        else:
            t = {"and": "AND", "or": "OR", "xor": "XOR", "xnor": "XNOR"}[k]
            r = nb.gate(t, [build(a) for a in e[1]])
        cache[key] = r
        return r

    for name, text in exprs.items():
        nb.out(name, build(parse_expr(text)))
    return nb.netlist()


def half_adder(form="xor", x="x", y="y"):
    """Mano Fig 4.5 (p.134): form 'sop' (a) S = xy' + x'y, C = xy ; form 'xor' (b) S = x ⊕ y, C = xy."""
    nb = NB()
    nb.inp(x, 40, 60)
    nb.inp(y, 40, 140)
    if form == "sop":
        nx = nb.gate("NOT", [x], x=120, y=20)
        ny = nb.gate("NOT", [y], x=120, y=100)
        a1 = nb.gate("AND", [x, ny], x=220, y=40)
        a2 = nb.gate("AND", [nx, y], x=220, y=120)
        s = nb.gate("OR", [a1, a2], x=340, y=80)
        c = nb.gate("AND", [x, y], x=340, y=200)
    else:
        s = nb.gate("XOR", [x, y], x=200, y=60)
        c = nb.gate("AND", [x, y], x=200, y=160)
    nb.out("S", s, 480, 80 if form == "sop" else 60)
    nb.out("C", c, 480, 200 if form == "sop" else 160)
    return nb.netlist("Half adder (Mano Fig 4.5%s)" % ("a" if form == "sop" else "b"))


def full_adder(form="sop", x="x", y="y", z="z"):
    """Mano full adder. form 'sop' = Fig 4.7 (p.135) two-level; 'ha' = Fig 4.8 (p.137) two half adders drawn
    with XOR/AND gates + OR; 'ha_blocks' = two HA components + OR; 'xor' = S = x⊕y⊕z, C = xy + xz + yz."""
    nb = NB()
    nb.inp(x, 40, 60)
    nb.inp(y, 40, 140)
    nb.inp(z, 40, 220)
    if form == "sop":
        nx = nb.gate("NOT", [x], x=120, y=20)
        ny = nb.gate("NOT", [y], x=120, y=100)
        nz = nb.gate("NOT", [z], x=120, y=180)
        t = [nb.gate("AND", [nx, ny, z], x=240, y=20), nb.gate("AND", [nx, y, nz], x=240, y=100),
             nb.gate("AND", [x, ny, nz], x=240, y=180), nb.gate("AND", [x, y, z], x=240, y=260)]
        s = nb.gate("OR", t, x=380, y=140)
        c1 = nb.gate("AND", [x, y], x=240, y=360)
        c2 = nb.gate("AND", [x, z], x=240, y=440)
        c3 = nb.gate("AND", [y, z], x=240, y=520)
        c = nb.gate("OR", [c1, c2, c3], x=380, y=440)
        nb.out("S", s, 520, 140)
        nb.out("C", c, 520, 440)
        cap = "Full adder in sum-of-products form (Mano Fig 4.7)"
    elif form == "ha":
        x1 = nb.gate("XOR", [x, y], x=160, y=80, label="x⊕y")
        a1 = nb.gate("AND", [x, y], x=160, y=180, label="xy")
        s = nb.gate("XOR", [x1, z], x=320, y=100)
        a2 = nb.gate("AND", [x1, z], x=320, y=200, label="(x⊕y)z")
        c = nb.gate("OR", [a2, a1], x=460, y=220)
        nb.out("S", s, 580, 100)
        nb.out("C", c, 580, 220)
        cap = "Full adder with two half adders and an OR gate (Mano Fig 4.8)"
    elif form == "ha_blocks":
        h1 = nb.add("HA", id="ha1", x=160, y=80)
        nb.wire(x, "ha1.a")
        nb.wire(y, "ha1.b")
        h2 = nb.add("HA", id="ha2", x=300, y=140)
        nb.wire("ha1.s", "ha2.a")
        nb.wire(z, "ha2.b")
        c = nb.gate("OR", ["ha2.c", "ha1.c"], x=440, y=220)
        nb.out("S", "ha2.s", 560, 140)
        nb.out("C", c, 560, 220)
        del h1, h2
        cap = "Full adder from two half adders + OR (block form)"
    else:
        s = nb.gate("XOR", [x, y, z], x=200, y=60)
        c1 = nb.gate("AND", [x, y], x=200, y=140)
        c2 = nb.gate("AND", [x, z], x=200, y=220)
        c3 = nb.gate("AND", [y, z], x=200, y=300)
        c = nb.gate("OR", [c1, c2, c3], x=340, y=220)
        nb.out("S", s, 480, 60)
        nb.out("C", c, 480, 220)
        cap = "Full adder: S = x ⊕ y ⊕ z, C = xy + xz + yz"
    return nb.netlist(cap)


def ripple_adder(n=4):
    """Mano Fig 4.9 (p.137): n full adders, inputs A0.., B0.., C0; outputs S0.., C{n}.
    Drawn like the book: B_i A_i arrows into the top of each FA, FA0 on the right, carries right to left,
    sums out of the bottom, C{n} down on the far left (uses the board's "orient":"down" blocks)."""
    nb = NB()
    W, Y = 160, 140                      # stage pitch, FA top
    X = [100 + (n - 1 - i) * W for i in range(n)]
    for i in range(n - 1, -1, -1):
        nb.add("IN", id="B%d" % i, name="B%d" % i, orient="down", x=X[i] + 20, y=40)
        nb.add("IN", id="A%d" % i, name="A%d" % i, orient="down", x=X[i] + 40, y=40)
    nb.add("IN", id="C0", name="C0", orient="down", x=X[0] + 110, y=40)
    for i in range(n):
        x = X[i]
        nb.add("FA", id="fa%d" % i, orient="down", x=x, y=Y)
        nb.wire("B%d" % i, "fa%d.b" % i, [[x + 30, 110]])
        nb.wire("A%d" % i, "fa%d.a" % i, [[x + 50, 110]])
        nb.add("OUT", id="o_S%d" % i, name="S%d" % i, orient="down", x=x + 30, y=Y + 120)
        nb.wire("fa%d.s" % i, "o_S%d.in" % i, [[x + 40, Y + 100]])
        if i == 0:
            nb.wire("C0", "fa0.cin", [[x + 120, Y + 40]])
        else:
            nb.wire("fa%d.cout" % (i - 1), "fa%d.cin" % i, [[x + 100, Y + 40]])
            nb.notes.append({"text": "C%d" % i, "x": x + 96, "y": Y + 32})
    nb.add("OUT", id="o_C%d" % n, name="C%d" % n, orient="down", x=X[n - 1] - 60, y=Y + 120)
    nb.wire("fa%d.cout" % (n - 1), "o_C%d.in" % n, [[X[n - 1] - 50, Y + 40]])
    return nb.netlist("%d-bit adder (Mano Fig 4.9)" % n, layout=False)


def adder_subtractor(n=4):
    """Mano Fig 4.13 (p.142): XOR(B_i, M) into each FA, C0 = M, outputs S0..S{n-1}, C = C_n, V = C_n ⊕ C_{n-1}.
    Drawn like the book: B_i A_i at the top, the XOR for B_i above its FA, the M line across with junction dots,
    FA0 on the right with the carries running right to left, sums down, C on the left, V = C4 ⊕ C3 bottom left."""
    nb = NB()
    W, YF, YM = 200, 300, 140            # stage pitch, FA top, M line
    X = [240 + (n - 1 - i) * W for i in range(n)]
    xm = X[0] + 130                      # M comes down the right side
    for i in range(n - 1, -1, -1):
        nb.add("IN", id="B%d" % i, name="B%d" % i, orient="down", x=X[i] - 100, y=40)
        nb.add("IN", id="A%d" % i, name="A%d" % i, orient="down", x=X[i] + 40, y=40)
    nb.add("IN", id="M", name="M", orient="down", x=xm - 10, y=40)
    couts = []
    for i in range(n):
        x = X[i]
        nb.add("XOR", id="x%d" % i, n=2, x=x - 70, y=180)
        nb.wire("M", "x%d.in0" % i, [[xm, YM], [x - 80, YM], [x - 80, 190]])
        nb.wire("B%d" % i, "x%d.in1" % i, [[x - 90, 210]])
        nb.add("FA", id="fa%d" % i, orient="down", x=x, y=YF)
        nb.wire("x%d.out" % i, "fa%d.b" % i, [[x + 30, 200]])
        nb.wire("A%d" % i, "fa%d.a" % i, [[x + 50, 200]])
        nb.add("OUT", id="o_S%d" % i, name="S%d" % i, orient="down", x=x + 30, y=YF + 120)
        nb.wire("fa%d.s" % i, "o_S%d.in" % i, [[x + 40, YF + 100]])
        if i == 0:
            nb.wire("M", "fa0.cin", [[xm, YF + 40]])
            nb.notes.append({"text": "C0", "x": x + 90, "y": YF + 32})
        else:
            nb.wire("fa%d.cout" % (i - 1), "fa%d.cin" % i, [[x + 100, YF + 40]])
            nb.notes.append({"text": "C%d" % i, "x": x + 92 + (20 if i == n - 1 else 0), "y": YF + 32})
        couts.append("fa%d.cout" % i)
    xl = X[n - 1]
    nb.notes.append({"text": "C%d" % n, "x": xl - 60, "y": YF + 32})
    nb.add("OUT", id="o_C", name="C", orient="down", x=xl - 150, y=YF + 120)
    nb.wire(couts[-1], "o_C.in", [[xl - 140, YF + 40]])
    nb.add("XOR", id="xv", n=2, x=xl - 100, y=YF + 200)
    nb.wire(couts[-2], "xv.in0", [[xl + 140, YF + 40], [xl + 140, YF + 180], [xl - 110, YF + 180], [xl - 110, YF + 210]])
    nb.wire(couts[-1], "xv.in1", [[xl - 120, YF + 40], [xl - 120, YF + 230]])
    nb.add("OUT", id="o_V", name="V", x=xl, y=YF + 210)
    nb.wire("xv.out", "o_V.in", [[xl - 10, YF + 220]])
    return nb.netlist("Four-bit adder-subtractor with overflow detection (Mano Fig 4.13)", layout=False)


def _bits(s, n=None):
    s = str(s).replace(" ", "")
    if n is not None and len(s) != n:
        raise ValueError("%r should have %d bits" % (s, n))
    if not set(s) <= {"0", "1"}:
        raise ValueError("%r is not a binary number" % s)
    return s


def _signed(bits):
    v = int(bits, 2)
    return v - (1 << len(bits)) if bits[0] == "1" else v


def addsub_eval(A, B, M, n=None):
    """Fig 4.13 adder-subtractor on bit strings (MSB first). Returns dict with S (MSB first), C, V, carries
    C0..Cn, the B ⊕ M column, and the textbook interpretation lines. Simulated on the actual netlist."""
    A, B = _bits(A), _bits(B)
    n = n or len(A)
    A, B, M = A.zfill(n), B.zfill(n), int(M)
    nl = adder_subtractor(n)
    vals = {"M": M}
    for i in range(n):
        vals["A%d" % i] = A[n - 1 - i]
        vals["B%d" % i] = B[n - 1 - i]
    out = evaluate(nl, vals)
    S = "".join(out["S%d" % i] for i in range(n - 1, -1, -1))
    bx = "".join(str(int(b) ^ M) for b in B)
    carries = [M]
    for i in range(n):
        a, b = int(A[n - 1 - i]), int(bx[n - 1 - i])
        carries.append((a + b + carries[-1]) >> 1)
    C, V = int(out["C"]), int(out["V"])
    assert C == carries[n] and V == carries[n] ^ carries[n - 1] and \
        int(S, 2) == (int(A, 2) + int(bx, 2) + M) % (1 << n)
    op = "+" if M == 0 else "-"
    lines = [
        "M = %d -> the circuit %s: each B bit goes through XOR with M (B ⊕ %d = %s), C0 = M = %d"
        % (M, "adds (A + B)" if M == 0 else "subtracts (A + B' + 1 = A - B)", M,
           "B" if M == 0 else "B'", M),
        "   A        = %s" % A,
        "   B ⊕ M    = %s%s" % (bx, "" if M == 0 else "   (1's complement of B = %s)" % B),
        "   + C0     = %d" % M,
        "   carries C%d..C0 = %s" % (n, "".join(str(c) for c in carries[::-1])),
        "   S        = %s   C = C%d = %d   V = C%d ⊕ C%d = %d ⊕ %d = %d"
        % (S, n, C, n, n - 1, carries[n], carries[n - 1], V),
        "Unsigned: %d %s %d -> S = %d%s" % (int(A, 2), op, int(B, 2), int(S, 2),
                                            (" with end carry C = 1" if C else "") if M == 0 else
                                            ("; C = 1 means A >= B (no borrow)" if C else
                                             "; C = 0 means A < B, S is the 2's complement of B - A")),
        "Signed 2's complement: %+d %s %+d -> S = %+d%s" % (
            _signed(A), op, _signed(B), _signed(S),
            "; V = 1: OVERFLOW (true result %+d does not fit in %d bits)" % (
                _signed(A) + (_signed(B) if M == 0 else -_signed(B)), n) if V else "; V = 0: no overflow, S is correct"),
    ]
    return {"A": A, "B": B, "M": M, "B_xor_M": bx, "S": S, "C": C, "V": V,
            "carries": carries, "lines": lines}


def adder4_eval(A, B, cin=0, n=None):
    """Fig 4.9 ripple adder: returns A_i, B_i, C0..Cn, S_i (index 0 = LSB) and the column addition text."""
    A, B = _bits(A), _bits(B)
    n = n or max(len(A), len(B))
    A, B = A.zfill(n), B.zfill(n)
    nl = ripple_adder(n)
    vals = {"C0": int(cin)}
    for i in range(n):
        vals["A%d" % i] = A[n - 1 - i]
        vals["B%d" % i] = B[n - 1 - i]
    out = evaluate(nl, vals)
    carries = [int(cin)]
    for i in range(n):
        carries.append((int(A[n - 1 - i]) + int(B[n - 1 - i]) + carries[-1]) >> 1)
    S = "".join(out["S%d" % i] for i in range(n - 1, -1, -1))
    assert int(out["C%d" % n]) == carries[n]
    total = int(A, 2) + int(B, 2) + int(cin)
    lines = ["  carries  %s" % "".join(str(c) for c in carries[::-1][:-1]) + "   (C%d..C1; C0 = %d)" % (n, int(cin)),
             "  A        %s" % A, "+ B        %s" % B, "  ------------",
             "  C%d S   %d %s   = %d + %d = %d" % (n, carries[n], S, int(A, 2), int(B, 2), total)]
    return {"A": {"A%d" % i: A[n - 1 - i] for i in range(n)}, "B": {"B%d" % i: B[n - 1 - i] for i in range(n)},
            "C": {"C%d" % i: str(carries[i]) for i in range(n + 1)},
            "S": {"S%d" % i: S[n - 1 - i] for i in range(n)}, "sum": S, "cout": carries[n],
            "result": str(carries[n]) + S if carries[n] else S, "lines": lines}


def incrementer(n=3):
    """Final s25/f25 Part I Q1: add 1 to A2A1A0 with n half adders only (first HA gets the constant 1).
    Drawn as a ripple row: A_i into the top of each HA, HA0 on the right, carries right to left, sums down."""
    nb = NB()
    W, Y = 180, 140
    X = [100 + (n - 1 - i) * W for i in range(n)]
    for i in range(n - 1, -1, -1):
        nb.add("IN", id="A%d" % i, name="A%d" % i, orient="down", x=X[i] + 40, y=40)
    nb.add("CONST", id="k1", value=1, x=X[0] - 10, y=Y - 40)
    for i in range(n):
        x = X[i]
        h = nb.add("HA", id="ha%d" % i, orient="down", x=x, y=Y)
        nb.wire("A%d" % i, h + ".a")
        if i == 0:
            nb.wire("k1.out", h + ".b", [[x + 30, Y - 30]])
        else:
            xp = X[i - 1] - 20
            nb.wire("ha%d.c" % (i - 1), h + ".b", [[xp, Y + 40], [xp, Y - 30], [x + 30, Y - 30]])
        nb.add("OUT", id="o_S%d" % i, name="S%d" % i, orient="down", x=x + 30, y=Y + 120)
        nb.wire(h + ".s", "o_S%d.in" % i)
    xl = X[n - 1]
    nb.add("OUT", id="o_C%d" % n, name="C%d" % n, orient="down", x=xl - 60, y=Y + 120)
    nb.wire("ha%d.c" % (n - 1), "o_C%d.in" % n, [[xl - 50, Y + 40]])
    return nb.netlist("%d-bit incrementer from %d half adders" % (n, n), layout=False)


def decrementer(n=3):
    """Final Part I Q2: subtract 1 using half adders + external gates.
    D = A - 1 = (A' + 1)': invert A, increment with half adders (first HA b = 1), invert the sums.
    Each stage is a half subtractor: D_i = A_i ⊕ b_i, borrow b_{i+1} = A_i' b_i (= HA carry of A_i' and b_i).
    Output B{n} = final borrow (1 only when A = 0, i.e. 000 - 1 = 111 with borrow)."""
    nb = NB()
    W, Y = 200, 180
    X = [160 + (n - 1 - i) * W for i in range(n)]
    for i in range(n - 1, -1, -1):
        nb.add("IN", id="A%d" % i, name="A%d" % i, orient="down", x=X[i] - 80, y=30)
    nb.add("CONST", id="k1", value=1, x=X[0] - 10, y=Y - 40)
    for i in range(n):
        x = X[i]
        ni = nb.add("NOT", id="na%d" % i, x=x - 50, y=90)
        nb.wire("A%d" % i, ni + ".in", [[x - 70, 100]])
        h = nb.add("HA", id="ha%d" % i, orient="down", x=x, y=Y)
        nb.wire(ni + ".out", h + ".a", [[x + 50, 100]])
        if i == 0:
            nb.wire("k1.out", h + ".b", [[x + 30, Y - 30]])
        else:
            xp = X[i - 1] - 20
            nb.wire("ha%d.c" % (i - 1), h + ".b", [[xp, Y + 40], [xp, Y - 30], [x + 30, Y - 30]])
        no = nb.add("NOT", id="nd%d" % i, x=x + 20, y=Y + 110)
        nb.wire(h + ".s", no + ".in", [[x + 40, Y + 100], [x + 10, Y + 100], [x + 10, Y + 120]])
        nb.add("OUT", id="o_D%d" % i, name="D%d" % i, orient="down", x=x + 80, y=Y + 150)
        nb.wire(no + ".out", "o_D%d.in" % i, [[x + 90, Y + 120]])
    xl = X[n - 1]
    nb.add("OUT", id="o_B%d" % n, name="B%d" % n, orient="down", x=xl - 50, y=Y + 150)
    nb.wire("ha%d.c" % (n - 1), "o_B%d.in" % n, [[xl - 40, Y + 40]])
    return nb.netlist("%d-bit decrementer: half adders + inverters (A - 1 = (A' + 1)')" % n, layout=False)


def mux_table(minterms, vars, dontcare=()):
    """Mano 4.11 (p.161): first n-1 vars -> selects, data input k = 0, 1, z or z' (z = last var)."""
    n = len(vars)
    z = vars[-1]
    data = []
    rows = []
    for k in range(2 ** (n - 1)):
        m0, m1 = 2 * k, 2 * k + 1
        f0 = None if m0 in dontcare else int(m0 in minterms)
        f1 = None if m1 in dontcare else int(m1 in minterms)
        if f0 is None and f1 is None:
            d = "0"
        elif f0 is None:
            d = str(f1)
        elif f1 is None:
            d = str(f0)
        elif f0 == f1:
            d = str(f0)
        elif f0 == 0:
            d = z
        else:
            d = z + "'"
        data.append(d)
        rows.append({"select": format(k, "0%db" % (n - 1)), "minterms": (m0, m1), "F": (f0, f1), "data": d})
    return data, rows


def mux_implementation(minterms, vars, size=None, dontcare=(), name="F"):
    """Implement Σ(minterms) of vars with a MUX.
    size = 2^(n-1): Mano 4.11 (data 0/1/z/z'). size = 2^n: data inputs are the truth-table column.
    size = 2^(n-2) (e.g. 4 vars on a 4x1 MUX): first n-2 vars on the selects, each data input is a function of the
    last two vars built from external gates (final s25 Part IV Q2).
    Returns {"netlist", "data":[...], "steps":[...], "selects":[vars]}."""
    vars = list(vars)
    n = len(vars)
    minterms = sorted(set(minterms))
    size = size or 2 ** (n - 1)
    k = size.bit_length() - 1
    if size not in (2, 4, 8, 16) or not 0 < k <= n:
        raise ValueError("a %dx1 MUX cannot implement a %d-variable function this way" % (size, n))
    sel, rest = vars[:k], vars[k:]
    nb = NB()
    for v in vars:
        nb.inp(v)
    mux = nb.add("MUX", id="mux", size=size)
    for i, v in enumerate(reversed(sel)):
        nb.wire(v, "mux.s%d" % i)
    steps = ["%s(%s) = Σ(%s); %dx1 MUX: selects %s (S%d = %s is the MSB select)" % (
        name, ", ".join(vars), ", ".join(map(str, minterms)), size,
        ", ".join("S%d=%s" % (k - 1 - i, v) for i, v in enumerate(sel)), k - 1, sel[0])]
    data = []
    inv = {}
    for idx in range(size):
        group = [idx * 2 ** len(rest) + j for j in range(2 ** len(rest))]
        sub = [j for j in range(2 ** len(rest)) if group[j] in minterms]
        subdc = [j for j in range(2 ** len(rest)) if group[j] in dontcare]
        if rest:
            expr = minimize(rest, sub, subdc)
        else:
            expr = "1" if sub else "0"
        data.append(expr)
        steps.append("  %s = %s -> I%d (minterms %s): %s = %s" % (
            "".join(sel), format(idx, "0%db" % k), idx, ", ".join(map(str, group)), name, expr))
        if expr in ("0", "1"):
            nb.wire(nb.const(int(expr)), "mux.i%d" % idx)
        elif re.fullmatch(r"[A-Za-z]\d*", expr):
            nb.wire(expr, "mux.i%d" % idx)
        elif re.fullmatch(r"[A-Za-z]\d*'", expr):
            v = expr[:-1]
            if v not in inv:
                inv[v] = nb.gate("NOT", [v])
            nb.wire(inv[v], "mux.i%d" % idx)
        else:
            src = _build_into(nb, parse_expr(expr), inv)
            nb.wire(src, "mux.i%d" % idx)
    nb.out(name, "mux.y")
    nl = nb.netlist("%s = Σ(%s) with a %dx1 multiplexer" % (name, ", ".join(map(str, minterms)), size))
    return {"netlist": nl, "data": data, "selects": sel, "steps": steps}


def _build_into(nb, e, inv):
    k = e[0]
    if k == "v":
        return e[1]
    if k == "c":
        return nb.const(e[1])
    if k == "not" and e[1][0] == "v":
        v = e[1][1]
        if v not in inv:
            inv[v] = nb.gate("NOT", [v])
        return inv[v]
    if k == "not":
        return nb.gate("NOT", [_build_into(nb, e[1], inv)])
    t = {"and": "AND", "or": "OR", "xor": "XOR", "xnor": "XNOR"}[k]
    return nb.gate(t, [_build_into(nb, a, inv) for a in e[1]])


def decoder_implementation(functions, vars):
    """Mano Fig 4.21 (p.155): an n-to-2^n decoder makes every minterm; one OR gate per function.
    functions: {name: minterm list or expression text}. Returns {"netlist", "minterms":{name:[...]}, "steps"}."""
    vars = list(vars)
    n = len(vars)
    nb = NB()
    for v in vars:
        nb.inp(v)
    dec = nb.add("DEC", id="dec", n=n)
    for i, v in enumerate(reversed(vars)):
        nb.wire(v, "dec.a%d" % i)
    steps = ["%dx%d decoder: inputs %s (%s = MSB) -> outputs D0..D%d are the minterms m0..m%d" % (
        n, 2 ** n, ", ".join(vars), vars[0], 2 ** n - 1, 2 ** n - 1)]
    mins = {}
    for name, f in functions.items():
        ms = sorted(f) if isinstance(f, (list, tuple, set)) else minterms_of(f, vars)
        mins[name] = ms
        if not ms:
            nb.out(name, nb.const(0))
        elif len(ms) == 1:
            nb.out(name, "dec.d%d" % ms[0])
        else:
            g = nb.gate("OR", ["dec.d%d" % m for m in ms])
            nb.out(name, g)
        steps.append("  %s = Σ(%s) -> OR of decoder outputs %s" % (name, ", ".join(map(str, ms)),
                                                                    ", ".join("D%d" % m for m in ms) or "(none: 0)"))
    return {"netlist": nb.netlist("Decoder implementation of %s" % ", ".join(functions)), "minterms": mins,
            "steps": steps}


def full_adder_two_mux():
    """Final f25/s25 Part IV: full adder with two 4x1 MUXes (selects x, y; data from z)."""
    nb = NB()
    for v in "xyz":
        nb.inp(v)
    nz = nb.gate("NOT", ["z"], id="nz")
    k0, k1 = nb.const(0), nb.const(1)
    for name, data in (("S", ["z", nz, nz, "z"]), ("C", [k0, "z", "z", k1])):
        m = nb.add("MUX", id="mux" + name, size=4)
        nb.wire("x", m + ".s1")
        nb.wire("y", m + ".s0")
        for i, d in enumerate(data):
            nb.wire(d, "%s.i%d" % (m, i))
        nb.out(name, m + ".y")
    nl = nb.netlist("Full adder with two 4x1 multiplexers (S: z, z', z', z ; C: 0, z, z, 1)")
    return nl


def majority(n=3):
    """Majority function (Mano P4.6; final s26 Q3 uses n=4): output 1 when more inputs are 1 than 0."""
    vars = ["A", "B", "C", "D", "E"][:n]
    ms = [i for i in range(2 ** n) if bin(i).count("1") * 2 > n]
    return {"vars": vars, "minterms": ms, "sop": minimize(vars, ms),
            "truth_table": [[format(i, "0%db" % n), str(int(i in ms))] for i in range(2 ** n)],
            "mux": mux_implementation(ms, vars, name="F")}


def code_converter(kind="excess3-bcd"):
    """BCD <-> excess-3 (Mano 4.4 example is BCD -> excess-3, p.130). Unused codes are don't-cares.
    Returns {"inputs","outputs","table","minterms","dontcare","sop":{out: expr},"netlist"}."""
    if kind in ("bcd-excess3", "bcd-xs3"):
        ins, outs = ["A", "B", "C", "D"], ["w", "x", "y", "z"]
        pairs = [(d, d + 3) for d in range(10)]
    elif kind in ("excess3-bcd", "xs3-bcd"):
        ins, outs = ["w", "x", "y", "z"], ["A", "B", "C", "D"]
        pairs = [(d + 3, d) for d in range(10)]
    else:
        raise ValueError("kind must be excess3-bcd or bcd-excess3")
    valid = dict(pairs)
    dc = [i for i in range(16) if i not in valid]
    res = {"inputs": ins, "outputs": outs, "table": [], "minterms": {}, "dontcare": dc, "sop": {}}
    for i in range(16):
        res["table"].append([format(i, "04b"), format(valid[i], "04b") if i in valid else "XXXX"])
    for j, o in enumerate(outs):
        ms = [i for i in valid if (valid[i] >> (3 - j)) & 1]
        res["minterms"][o] = sorted(ms)
        res["sop"][o] = minimize(ins, ms, dc)
    res["netlist"] = build_multi(res["sop"], ins)
    return res


SEVEN_SEG = {0: "abcdef", 1: "bc", 2: "abdeg", 3: "abcdg", 4: "bcfg", 5: "acdfg", 6: "acdefg", 7: "abc",
             8: "abcdefg", 9: "abcdfg"}     # Mano Fig P4.9(b), p.183 (6 has a, 7 = abc, 9 has d)


def seven_segment():
    """BCD (A B C D, A = MSB) -> segments a..g, invalid codes 10-15 BLANK (outputs 0, not don't-cares)."""
    vars = ["A", "B", "C", "D"]
    res = {"vars": vars, "minterms": {}, "sop": {}, "table": []}
    for seg in "abcdefg":
        ms = [d for d in range(10) if seg in SEVEN_SEG[d]]
        res["minterms"][seg] = ms
        res["sop"][seg] = minimize(vars, ms)
    for i in range(16):
        res["table"].append([format(i, "04b"), "".join("1" if i < 10 and s in SEVEN_SEG[i] else "0" for s in "abcdefg")])
    return res


def priority_encoder(priority="high-index", gates=True):
    """Table 4.8 4-input priority encoder (p.157). 'high-index': x = D2 + D3, y = D3 + D1D2', V = D0+D1+D2+D3.
    'low-index' (D0 highest; final s25 Part III Q2). Returns table rows (condensed with X), K-map minterms
    and minimized expressions, plus a gate netlist."""
    vars = ["D0", "D1", "D2", "D3"]
    order = [3, 2, 1, 0] if priority == "high-index" else [0, 1, 2, 3]
    xm, ym, vm = [], [], []
    for i in range(16):
        d = [(i >> (3 - k)) & 1 for k in range(4)]     # D0 is the MSB of the minterm number (Fig 4.22)
        code = next((k for k in order if d[k]), None)
        if code is None:
            continue
        vm.append(i)
        if code & 2:
            xm.append(i)
        if code & 1:
            ym.append(i)
    cond = [["0", "0", "0", "0", "X", "X", "0"]]
    for k in order[::-1]:
        row = []
        for j in range(4):
            if j == k:
                row.append("1")
            elif order.index(j) < order.index(k):
                row.append("0")
            else:
                row.append("X")
        cond.append(row + [str(k >> 1), str(k & 1), "1"])
    sop = {"x": minimize(vars, xm, [0]), "y": minimize(vars, ym, [0]), "V": minimize(vars, vm)}
    res = {"vars": vars, "priority": priority, "table": cond, "minterms": {"x": xm, "y": ym, "V": vm},
           "dontcare": [0], "sop": sop}
    if gates:
        res["netlist"] = build_multi(sop, vars)
    return res


def mux2_tristate():
    """Mano Fig 4.30(a) (p.163): Y = A when select S = 0 (upper buffer enabled through the inverter), Y = B when S = 1."""
    nb = NB()
    nb.inp("A", 40, 40)
    nb.inp("B", 40, 140)
    nb.inp("S", 40, 240)
    ns = nb.gate("NOT", ["S"], id="ns", x=120, y=200)
    t0 = nb.add("TRI", id="t0", x=220, y=40)
    nb.wire("A", "t0.in")
    nb.wire(ns, "t0.en")
    t1 = nb.add("TRI", id="t1", x=220, y=140)
    nb.wire("B", "t1.in")
    nb.wire("S", "t1.en")
    o = nb.add("OUT", id="o_Y", name="Y", x=380, y=80)
    nb.wire(t0 + ".out", o + ".in")
    nb.wire(t1 + ".out", o + ".in")
    return nb.netlist("2-to-1-line MUX with three-state buffers (Mano Fig 4.30a)")


def mux4_tristate(enable=True):
    """Mano Fig 4.30(b): 2x4 decoder drives the four buffer controls so only one buffer is active."""
    nb = NB()
    for i in range(4):
        nb.inp("I%d" % i, 40, 40 + 80 * i)
    nb.inp("S1", 40, 380)
    nb.inp("S0", 40, 440)
    if enable:
        nb.inp("E", 40, 500)
    nb.add("DEC", id="dec", n=2, enable="high" if enable else "none", x=180, y=400)
    nb.wire("S0", "dec.a0")
    nb.wire("S1", "dec.a1")
    if enable:
        nb.wire("E", "dec.en")
    o = nb.add("OUT", id="o_Y", name="Y", x=440, y=160)
    for i in range(4):
        t = nb.add("TRI", id="t%d" % i, x=300, y=40 + 80 * i)
        nb.wire("I%d" % i, t + ".in")
        nb.wire("dec.d%d" % i, t + ".en")
        nb.wire(t + ".out", o + ".in")
    return nb.netlist("4-to-1-line MUX with three-state buffers and a 2x4 decoder (Mano Fig 4.30b)")


def comparator2():
    """2-bit magnitude comparator A1A0 vs B1B0 -> G (A>B), E (A=B), L (A<B), minimized SOP."""
    vars = ["A1", "A0", "B1", "B0"]
    g, e, l = [], [], []
    for i in range(16):
        a, b = i >> 2, i & 3
        (g if a > b else e if a == b else l).append(i)
    sop = {"G": minimize(vars, g), "E": minimize(vars, e), "L": minimize(vars, l)}
    return {"vars": vars, "minterms": {"G": g, "E": e, "L": l}, "sop": sop, "netlist": build_multi(sop, vars)}


def lookahead_adder4():
    """Mano Fig 4.12 (p.140) 4-bit carry-lookahead adder: P = A ⊕ B, G = AB, C_{i+1} two-level, S = P ⊕ C.
    Used to check P4.14 (XOR 10 ns, AND/OR 5 ns -> 30 ns)."""
    nb = NB()
    for i in range(4):
        nb.inp("A%d" % i)
        nb.inp("B%d" % i)
    nb.inp("C0")
    P = [nb.gate("XOR", ["A%d" % i, "B%d" % i], id="p%d" % i) for i in range(4)]
    G = [nb.gate("AND", ["A%d" % i, "B%d" % i], id="gg%d" % i) for i in range(4)]
    C = ["C0"]
    for i in range(1, 5):
        terms = [G[i - 1]]
        for j in range(i - 1, -1, -1):
            srcs = [P[k] for k in range(i - 1, j - 1, -1)] + ([G[j - 1]] if j > 0 else ["C0"])
            terms.append(nb.gate("AND", srcs))
        C.append(nb.gate("OR", terms, id="c%d" % i))
    for i in range(4):
        nb.out("S%d" % i, nb.gate("XOR", [P[i], C[i]], id="s%d" % i))
    nb.out("C4", C[4])
    return nb.netlist("4-bit carry lookahead adder (Mano Fig 4.12)")


BUILDERS = {
    "half_adder": half_adder, "full_adder": full_adder, "ripple_adder": ripple_adder,
    "adder_subtractor": adder_subtractor, "incrementer": incrementer, "decrementer": decrementer,
    "full_adder_two_mux": full_adder_two_mux, "mux2_tristate": mux2_tristate, "mux4_tristate": mux4_tristate,
    "lookahead_adder4": lookahead_adder4,
    "priority_encoder": lambda **kw: priority_encoder(**kw)["netlist"],
    "comparator2": lambda **kw: comparator2()["netlist"],
    "excess3_to_bcd": lambda **kw: code_converter("excess3-bcd")["netlist"],
    "bcd_to_excess3": lambda **kw: code_converter("bcd-excess3")["netlist"],
}


# ============================================================ figures

def load_figure(name_or_path):
    """figures/<name>.json (name without .json) or any path. Returns the dict."""
    p = name_or_path
    if not os.path.exists(p):
        p = os.path.join(FIG_DIR, name_or_path if name_or_path.endswith(".json") else name_or_path + ".json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _load_netlist(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "components" in data:
        return data
    for key in ("netlist", "figure", "answer"):
        if isinstance(data.get(key), dict) and "components" in data[key]:
            return data[key]
    for fig in data.get("figures", []):
        if fig.get("kind") == "circuit":
            return fig
    raise SystemExit("%s does not contain a circuit (no 'components')" % path)


def table_text(tt):
    head = " ".join(tt["inputs"]) + " | " + " ".join(tt["outputs"])
    lines = [head, "-" * len(head)]
    for r in tt["full_rows"]:
        k = len(tt["inputs"])
        lines.append(" ".join(v.rjust(len(n)) for v, n in zip(r[:k], tt["inputs"])) + " | " +
                     " ".join(v.rjust(len(n)) for v, n in zip(r[k:], tt["outputs"])))
    return "\n".join(lines)


# ============================================================ generators

GEN_KINDS = ["halfadder", "fulladder", "addsub", "adder4", "delay", "analyze", "mux", "decoder", "incdec"]
TOPIC_OF = {"halfadder": "adders", "fulladder": "adders", "addsub": "adders", "adder4": "adders", "incdec": "adders",
            "analyze": "boolean", "delay": "msi", "mux": "msi", "decoder": "msi"}


def _q(kind, seed, prompt, parts, answer, difficulty=1, figures=None, tags=None, typ="circuit", topic="adders"):
    return {"id": "gen:%s:%s" % (kind, seed), "topic": topic, "type": typ,
            "points": sum(p.get("points", 1) for p in parts), "difficulty": difficulty, "source": "generated",
            "tags": tags or [kind], "prompt": prompt, "figures": figures or [], "parts": parts, "answer": answer,
            "rubric": ["full credit: every part correct", "partial: right method, one slip"]}


def _tt_part(pid, inputs, outputs, fns, points=2, prompt=None):
    rows = []
    cols = {o: [] for o in outputs}
    for bits in itertools.product((0, 1), repeat=len(inputs)):
        env = dict(zip(inputs, bits))
        row = []
        for o in outputs:
            v = fns[o](env)
            row.append(str(v))
            cols[o].append(v)
        rows.append(row)
    return {"id": pid, "prompt": prompt or "Truth table", "points": points, "answer_kind": "truthtable",
            "config": {"inputs": inputs, "outputs": outputs, "editable_headers": False},
            "answer": {"inputs": inputs, "outputs": outputs, "rows": rows},
            "check": {"rows": cols}, "rubric": "1 point per output column"}


def _gen_halfadder(rng, seed):
    x, y = rng.choice([("x", "y"), ("A", "B"), ("a", "b")])
    sop_only = rng.random() < 0.5
    pal = ["AND", "OR", "NOT"] if sop_only else ["AND", "OR", "NOT", "XOR"]
    fns = {"C": lambda e: e[x] & e[y], "S": lambda e: e[x] ^ e[y]}
    nl = half_adder("sop" if sop_only else "xor", x, y)
    parts = [
        _tt_part("a", [x, y], ["C", "S"], fns, prompt="Give the truth table of a half adder with inputs %s, %s "
                 "(carry C, sum S). Inputs in ascending order." % (x, y)),
        {"id": "b", "prompt": "Draw the circuit diagram of the half adder%s." % (
            " using only AND, OR and NOT gates" if sop_only else ""), "points": 2, "answer_kind": "circuit",
         "config": {"inputs": [x, y], "outputs": ["S", "C"], "palette": pal},
         "answer": nl, "check": {"circuit": {"outputs": {"S": "%s'%s + %s%s'" % (x, y, x, y), "C": x + y},
                                             "vars": [x, y], "allowed": pal}},
         "rubric": "2 = both outputs correct; 1 = one output correct"}]
    ans = ("Half adder (Mano 4.5, Table 4.3 / Fig 4.5): C = %s%s, S = %s'%s + %s%s' = %s ⊕ %s.\n\n"
           "| %s | %s | C | S |\n|---|---|---|---|\n| 0 | 0 | 0 | 0 |\n| 0 | 1 | 0 | 1 |\n| 1 | 0 | 0 | 1 |\n"
           "| 1 | 1 | 1 | 0 |\n\nCircuit: %s" % (x, y, x, y, x, y, x, y, x, y,
                                                 "two inverters, two ANDs and an OR for S; one AND for C (Fig 4.5a)"
                                                 if sop_only else "one XOR for S and one AND for C (Fig 4.5b)"))
    return _q("halfadder", seed, "**Half adder** (Quiz 7 / final s26 Q2).", parts, ans, figures=[], tags=["halfadder", "quiz7"])


def _gen_fulladder(rng, seed):
    x, y, z = "x", "y", "z"
    mode = rng.choice(["sop", "ha", "free"])
    fns = {"C": lambda e: int(e[x] + e[y] + e[z] >= 2), "S": lambda e: (e[x] + e[y] + e[z]) % 2}
    if mode == "sop":
        req, pal, how = {"allowed": ["AND", "OR", "NOT"]}, ["AND", "OR", "NOT"], " in sum-of-products form (AND, OR, NOT only)"
        nl = full_adder("sop", x, y, z)
    elif mode == "ha":
        req, pal, how = {"only": ["HA", "OR"], "require": {"HA": 2, "OR": 1}}, ["HA", "OR"], \
            " using two half adders and an OR gate"
        nl = full_adder("ha_blocks", x, y, z)
    else:
        req, pal, how = {}, ["AND", "OR", "NOT", "XOR"], ""
        nl = full_adder("xor", x, y, z)
    chk = {"outputs": {"S": "%s ^ %s ^ %s" % (x, y, z), "C": "%s%s + %s%s + %s%s" % (x, y, x, z, y, z)},
           "vars": [x, y, z]}
    chk.update(req)
    parts = [_tt_part("a", [x, y, z], ["C", "S"], fns, prompt="Give the truth table of a full adder (inputs %s, %s, %s; "
                      "outputs C, S)." % (x, y, z)),
             {"id": "b", "prompt": "Draw the full adder%s." % how, "points": 3, "answer_kind": "circuit",
              "config": {"inputs": [x, y, z], "outputs": ["S", "C"], "palette": pal}, "answer": nl,
              "check": {"circuit": chk}, "rubric": "3 = correct with constraints; 2 = one output wrong; 1 = attempt"},
             {"id": "c", "prompt": "Write S and C as sums of minterms.", "points": 1, "answer_kind": "text",
              "config": {"lines": 2}, "answer": {"text": "S = Σ(1,2,4,7), C = Σ(3,5,6,7)"}, "rubric": "both lists"}]
    ans = ("Full adder (Mano 4.5, Table 4.4): S = Σ(1,2,4,7) = %s ⊕ %s ⊕ %s, C = Σ(3,5,6,7) = %s%s + %s%s + %s%s.\n"
           "Fig 4.7 = two-level SOP; Fig 4.8 = HA(%s,%s) then HA(sum,%s), C = OR of the two carries."
           % (x, y, z, x, y, x, z, y, z, x, y, z))
    return _q("fulladder", seed, "**Full adder** (Quiz 7 / final s26 Q2).", parts, ans, tags=["fulladder", "quiz7"])


def _gen_addsub(rng, seed):
    cases = []
    for _ in range(rng.choice([2, 3])):
        M = rng.randint(0, 1)
        A = format(rng.randint(0, 15), "04b")
        B = format(rng.randint(0, 15), "04b")
        cases.append((M, A, B))
    parts, ans_lines = [], []
    for i, (M, A, B) in enumerate(cases):
        r = addsub_eval(A, B, M)
        pid = "abcdefg"[i]
        parts.append({"id": pid, "prompt": "M = %d, A = %s, B = %s: give the four sum outputs S3S2S1S0, the carry C "
                      "and the overflow V." % (M, A, B), "points": 3, "answer_kind": "bits",
                      "config": {"registers": [{"label": "S3..S0", "width": 4}, {"label": "C", "width": 1},
                                               {"label": "V", "width": 1}], "labels": True},
                      "answer": {"registers": [r["S"], str(r["C"]), str(r["V"])]},
                      "check": {"registers": [r["S"], str(r["C"]), str(r["V"])]},
                      "rubric": "1 per field"})
        ans_lines.append("(%s) M=%d A=%s B=%s -> S = %s, C = %d, V = %d\n    " % (pid, M, A, B, r["S"], r["C"], r["V"])
                         + "\n    ".join(r["lines"]))
    prompt = ("The adder-subtractor circuit of Mano Fig. 4.13 has the following values for mode input M and data "
              "inputs A and B. In each case determine the values of the four SUM outputs, the carry C and the "
              "overflow V. (Final s25 Part III Q3 / s26 Q5.)")
    return _q("addsub", seed, prompt, parts, "\n".join(ans_lines), difficulty=2, typ="numbers",
              figures=[dict(adder_subtractor(4), caption="Mano Fig 4.13")], tags=["addsub", "overflow"])


def _gen_adder4(rng, seed):
    A = format(rng.randint(1, 15), "04b")
    B = format(rng.randint(1, 15), "04b")
    r = adder4_eval(A, B)
    reg = lambda labels, vals: {"registers": [{"label": l, "width": 1} for l in labels], "labels": True}  # noqa: E731
    parts = [
        {"id": "a", "prompt": "%s + %s = ?" % (A, B), "points": 1, "answer_kind": "number",
         "config": {"label": "%s + %s =" % (A, B)}, "answer": {"text": r["result"]},
         "check": {"text_any": [r["result"], r["result"].zfill(5)], "normalize": "bits"}},
        {"id": "b", "prompt": "Values of A0 to A3", "points": 1, "answer_kind": "bits",
         "config": reg(["A0", "A1", "A2", "A3"], None), "answer": {"registers": list(r["A"].values())},
         "check": {"registers": list(r["A"].values())}},
        {"id": "c", "prompt": "Values of B0 to B3", "points": 1, "answer_kind": "bits",
         "config": reg(["B0", "B1", "B2", "B3"], None), "answer": {"registers": list(r["B"].values())},
         "check": {"registers": list(r["B"].values())}},
        {"id": "d", "prompt": "Values of C0 to C4", "points": 2, "answer_kind": "bits",
         "config": reg(["C0", "C1", "C2", "C3", "C4"], None), "answer": {"registers": list(r["C"].values())},
         "check": {"registers": list(r["C"].values())}},
        {"id": "e", "prompt": "Values of S0 to S3", "points": 1, "answer_kind": "bits",
         "config": reg(["S0", "S1", "S2", "S3"], None), "answer": {"registers": list(r["S"].values())},
         "check": {"registers": list(r["S"].values())}},
    ]
    ans = "\n".join(r["lines"]) + "\nA: %s\nB: %s\nC: %s\nS: %s" % tuple(
        ", ".join("%s=%s" % kv for kv in r[k].items()) for k in "ABCS")
    return _q("adder4", seed, "Consider the four-bit adder (Mano Fig 4.9). Calculate the sum and label the "
              "coefficients (final f25 Part III).", parts, ans, figures=[ripple_adder(4)], typ="numbers",
              tags=["adder4"])


def random_circuit(rng, nin=3, ngates=None, nout=1, types=("AND", "OR", "NAND", "NOR", "XOR", "NOT")):
    """Small random combinational circuit (every gate used). Inputs A, B, C...; outputs F (F1, F2)."""
    names = ["A", "B", "C", "D"][:nin]
    while True:
        nb = NB()
        for v in names:
            nb.inp(v)
        avail = list(names)
        ngates_ = ngates or rng.randint(4, 6)
        gates = []
        for i in range(ngates_):
            t = rng.choice(types)
            if t == "NOT":
                src = [rng.choice(avail)]
            else:
                k = 2 if rng.random() < 0.8 or len(avail) < 3 else 3
                pool = avail[-3:] if gates and rng.random() < 0.6 else avail
                pool = list(dict.fromkeys(pool + [rng.choice(avail)]))
                if len(pool) < k:
                    pool = avail
                src = rng.sample(pool, min(k, len(pool)))
                if len(src) < 2:
                    continue
            g = nb.gate(t, src)
            gates.append(g)
            avail.append(g)
        nl = nb.netlist(layout=False)
        cp = compile_netlist(nl)
        unused = [g for g in gates if (g, "out") not in cp.net_of]
        if len(unused) != nout:
            continue
        if any((v, "out") not in cp.net_of for v in names):
            continue
        onames = ["F"] if nout == 1 else ["F%d" % (i + 1) for i in range(nout)]
        for nm, g in zip(onames, unused):
            nb.out(nm, g)
        nl = nb.netlist()
        try:
            tt = truth_table(nl)
        except CircuitError:
            continue
        cols = list(zip(*tt["rows"]))
        if any(len(set(c)) == 1 for c in cols):
            continue
        return nl


def _gen_delay(rng, seed):
    nl = random_circuit(rng, nin=3, ngates=rng.randint(4, 6), nout=rng.choice([1, 2]))
    if rng.random() < 0.4:
        d = rng.choice([5, 10])
        delays, dtext = d, "Assume ALL gates have a %d ns delay." % d
    else:
        delays = {"XOR": rng.choice([15, 20]), "NOT": 5, "default": 10}
        delays = {"default": delays["default"], "XOR": delays["XOR"], "NOT": 5}
        dtext = ("Assume an exclusive-OR gate has a propagation delay of %d ns, inverters %d ns and all other gates "
                 "%d ns." % (delays["XOR"], delays["NOT"], delays["default"]))
    r = propagation_delay(nl, delays)
    tot = r["total"]
    tot_s = ("%g" % tot)
    parts = [{"id": "a", "prompt": "Total propagation time (ns)", "points": 2, "answer_kind": "number",
              "config": {"label": "delay =", "unit": "ns"}, "answer": {"text": tot_s},
              "check": {"text_any": [tot_s, tot_s + " ns", tot_s + "ns"], "normalize": "spaces"},
              "rubric": "2 = right total; 1 = right method, wrong path"},
             {"id": "b", "prompt": "Which path is the critical (longest) path?", "points": 1, "answer_kind": "text",
              "config": {"lines": 2}, "answer": {"text": r["path_text"]}}]
    return _q("delay", seed, "What is the total propagation time of the circuit below? " + dtext +
              " (Final s25 Part III Q1 / s26 Q1, Mano P4.16 style.)", parts, "\n".join(r["steps"]), difficulty=2,
              figures=[nl], tags=["delay"], topic="msi")


def _gen_analyze(rng, seed):
    nout = rng.choice([1, 2])
    nl = random_circuit(rng, nin=3, ngates=rng.randint(4, 6), nout=nout,
                        types=("AND", "OR", "NAND", "NOR", "NOT", "AND", "OR"))
    a = analyze(nl)
    parts = []
    for i, (name, info) in enumerate(a["outputs"].items()):
        parts.append({"id": "abc"[i], "prompt": "Derive the Boolean expression for %s in terms of the inputs." % name,
                      "points": 3, "answer_kind": "expr", "config": {"vars": a["vars"], "label": name + " ="},
                      "answer": {"text": info["sop"]}, "check": {"equiv": info["sop"], "vars": a["vars"]},
                      "rubric": "3 = equivalent expression; 2 = one slip; 1 = intermediate labels only"})
    parts.append({"id": "abc"[len(parts)], "prompt": "How many rows and columns does the truth table of this "
                  "circuit have?", "points": 1, "answer_kind": "text", "config": {"lines": 1},
                  "answer": {"text": "%d rows, %d columns" % (2 ** len(a["vars"]), len(a["vars"]) + nout)},
                  "check": {"text_any": ["%d rows, %d columns" % (2 ** len(a["vars"]), len(a["vars"]) + nout),
                                         "%d rows %d columns" % (2 ** len(a["vars"]), len(a["vars"]) + nout)],
                            "normalize": "spaces"}})
    return _q("analyze", seed, "Analysis (Mano 4.3, final s25 Part I): derive the Boolean expression of each "
              "output in terms of the inputs.", parts, "\n".join(a["steps"]), difficulty=2, figures=[nl],
              tags=["analysis"], typ="expr", topic="boolean")


def _gen_mux(rng, seed):
    style = rng.choice(["3v4", "4v8", "4v8", "4v4"])
    if style == "3v4":
        vars, size = ["A", "B", "C"], 4
    elif style == "4v8":
        vars, size = ["A", "B", "C", "D"], 8
    else:
        vars, size = ["A", "B", "C", "D"], 4
    n = len(vars)
    while True:
        ms = sorted(rng.sample(range(2 ** n), rng.randint(3, 2 ** n - 3)))
        r = mux_implementation(ms, vars, size)
        if len(set(r["data"])) >= 3:
            break
    use_pi = rng.random() < 0.25 and style != "4v4"
    if use_pi:
        maxt = [i for i in range(2 ** n) if i not in ms]
        ftext = "F(%s) = Π(%s)" % (", ".join(vars), ", ".join(map(str, maxt)))
    else:
        ftext = "F(%s) = Σ(%s)" % (", ".join(vars), ", ".join(map(str, ms)))
    allowed = ["MUX", "NOT"] if style != "4v4" else ["MUX", "NOT", "AND", "OR", "NAND", "NOR", "XOR", "XNOR"]
    parts = [
        {"id": "a", "prompt": "What goes on each data input I0..I%d (0, 1, a variable, its complement%s)?" % (
            size - 1, ", or a function of the last two variables" if style == "4v4" else ""), "points": 2,
         "answer_kind": "text", "config": {"lines": 2},
         "answer": {"text": ", ".join("I%d = %s" % (i, d) for i, d in enumerate(r["data"]))}},
        {"id": "b", "prompt": "Draw the implementation with %s %dx1 MUX%s." % ("an" if size == 8 else "a", size, " and external gates"
                                                                              if style == "4v4" else ""),
         "points": 3, "answer_kind": "circuit",
         "config": {"inputs": vars, "outputs": ["F"], "palette": allowed + ["CONST"]}, "answer": r["netlist"],
         "check": {"circuit": {"outputs": {"F": {"minterms": ms, "vars": vars}}, "vars": vars,
                               "allowed": allowed, "require": {"MUX": 1}}},
         "rubric": "3 = correct; 2 = one data input wrong; 1 = selects right only"}]
    return _q("mux", seed, "Implement the following Boolean function with %s %dx1 multiplexer%s:\n\n%s\n\n(Mano 4.11; "
              "finals f25/s25 Part IV.)" % ("an" if size == 8 else "a", size, " and external gates" if style == "4v4" else "", ftext), parts,
              "\n".join(r["steps"]), difficulty=3, tags=["mux"], topic="msi")


def _gen_decoder(rng, seed):
    vars = ["x", "y", "z"]
    k = rng.choice([2, 3])
    funcs, texts = {}, []
    for i in range(k):
        ms = sorted(rng.sample(range(8), rng.randint(2, 4)))
        name = "F%d" % (i + 1)
        funcs[name] = ms
        sop = minimize(vars, ms)
        texts.append("%s = %s" % (name, sop))
    r = decoder_implementation(funcs, vars)
    parts = [{"id": "a", "prompt": "List the minterms of each function.", "points": 1, "answer_kind": "text",
              "config": {"lines": k}, "answer": {"text": "; ".join("%s = Σ(%s)" % (n, ", ".join(map(str, m)))
                                                                for n, m in funcs.items())}},
             {"id": "b", "prompt": "Draw the circuit with a 3x8 decoder and OR gates.", "points": 3,
              "answer_kind": "circuit", "config": {"inputs": vars, "outputs": list(funcs), "palette": ["DEC", "OR", "NOR"]},
              "answer": r["netlist"],
              "check": {"circuit": {"outputs": {n: {"minterms": m, "vars": vars} for n, m in funcs.items()},
                                    "vars": vars, "allowed": ["DEC", "OR", "NOR", "NOT", "AND", "NAND"],
                                    "require": {"DEC": 1}}}}]
    return _q("decoder", seed, "Using a decoder and external gates, design the combinational circuit defined by:\n\n"
              + "\n".join(texts) + "\n\n(Mano Fig 4.21; final s25 Part IV Q3.)", parts, "\n".join(r["steps"]),
              difficulty=3, tags=["decoder"], topic="msi")


def _gen_incdec(rng, seed):
    inc = rng.random() < 0.5
    n = rng.choice([3, 3, 4])
    vars = ["A%d" % i for i in range(n - 1, -1, -1)]
    if inc:
        nl = incrementer(n)
        outs = {}
        for i in range(n):
            ms = [v for v in range(2 ** n) if ((v + 1) >> i) & 1]
            outs["S%d" % i] = {"minterms": ms, "vars": vars}
        chk = {"outputs": outs, "vars": vars, "only": ["HA"], "require": {"HA": n}}
        prompt = "Using %d half adders ONLY, design a circuit that adds one to (increments) a %d-bit binary number " \
                 "A%d..A0 (outputs S%d..S0)." % (n, n, n - 1, n - 1)
        ans = ("Incrementer: HA0 adds A0 + 1 (constant 1 on its second input): S0 = A0', carry A0. Each next HA adds "
               "A_i and the previous carry: S_i = A_i ⊕ c_i, c_{i+1} = A_i c_i. The last carry is the overflow C%d." % n)
    else:
        nl = decrementer(n)
        outs = {}
        for i in range(n):
            ms = [v for v in range(2 ** n) if (((v - 1) % (2 ** n)) >> i) & 1]
            outs["D%d" % i] = {"minterms": ms, "vars": vars}
        chk = {"outputs": outs, "vars": vars, "allowed": ["HA", "NOT", "AND", "OR", "XOR", "XNOR", "NAND", "NOR"]}
        prompt = "Using half adders and external gates, design a circuit that subtracts one from (decrements) a " \
                 "%d-bit binary number A%d..A0 (outputs D%d..D0)." % (n, n - 1, n - 1)
        ans = ("Decrementer: A - 1 = (A' + 1)'. Invert every A_i, feed A_i' into half adders that increment (first HA "
               "gets 1), then invert the sums: D_i = (A_i' ⊕ b_i)' = A_i ⊕ b_i, borrow b_{i+1} = A_i' b_i "
               "(HA carry). 000 - 1 = 111 with borrow B%d = 1." % n)
    parts = [{"id": "a", "prompt": prompt, "points": 4, "answer_kind": "circuit",
              "config": {"inputs": vars, "outputs": list(outs), "palette": ["HA", "NOT", "CONST"]},
              "answer": nl, "check": {"circuit": chk}}]
    return _q("incdec", seed, prompt + " (Finals s25/f25 Part I.)", parts, ans, difficulty=2, tags=["incdec"])


_GENS = {"halfadder": _gen_halfadder, "fulladder": _gen_fulladder, "addsub": _gen_addsub, "adder4": _gen_adder4,
         "delay": _gen_delay, "analyze": _gen_analyze, "mux": _gen_mux, "decoder": _gen_decoder,
         "incdec": _gen_incdec}


def generate(kind, seed=None):
    if kind not in _GENS:
        raise ValueError("unknown kind %r (kinds: %s)" % (kind, ", ".join(GEN_KINDS)))
    if seed is None:
        seed = random.randint(1, 99999)
    rng = random.Random("%s:%s" % (kind, seed))
    return _GENS[kind](rng, seed)


def solve(gen_id):
    """'gen:kind:seed' -> model answer text."""
    parts = gen_id.split(":")
    if len(parts) != 3 or parts[0] != "gen":
        raise ValueError("expected gen:KIND:SEED, got %r" % gen_id)
    q = generate(parts[1], parts[2])
    lines = [q["answer"], ""]
    for p in q["parts"]:
        a = p.get("answer", {})
        if p["answer_kind"] == "circuit":
            shown = "(circuit: %d components; see figure)" % len(a.get("components", []))
        elif "text" in a:
            shown = a["text"]
        elif "registers" in a:
            shown = " ".join(a["registers"])
        elif "rows" in a:
            shown = " | ".join("".join(r) for r in a["rows"])
        else:
            shown = json.dumps(a)
        lines.append("(%s) %s" % (p["id"], shown))
    return "\n".join(lines)


# ============================================================ CLI

def _delays_arg(args):
    if args.delays:
        d = json.loads(args.delays)
        return d
    if args.gate is not None:
        return args.gate
    return 10


def main(argv=None):
    ap = argparse.ArgumentParser(prog="circuits.py", description=CLI_HELP_SHORT,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("sim")
    p.add_argument("file")
    p.add_argument("--inputs")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("validate")
    p.add_argument("file")
    p = sub.add_parser("check")
    p.add_argument("file")
    p.add_argument("--spec")
    p.add_argument("--out", action="append", default=[])
    p.add_argument("--vars")
    p.add_argument("--allowed")
    p.add_argument("--max-inputs", type=int)
    p = sub.add_parser("delay")
    p.add_argument("file")
    p.add_argument("--gate", type=float)
    p.add_argument("--delays")
    p = sub.add_parser("analyze")
    p.add_argument("file")
    p = sub.add_parser("build")
    p.add_argument("expr")
    p.add_argument("--vars")
    p.add_argument("--name", default="F")
    p.add_argument("--json", action="store_true")
    p.add_argument("--show", action="store_true")
    p = sub.add_parser("mux")
    p.add_argument("function")
    p.add_argument("--vars", required=True)
    p.add_argument("--size", type=int)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("decoder")
    p.add_argument("functions", nargs="+")
    p.add_argument("--vars", required=True)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("addsub")
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--m", type=int, required=True)
    p = sub.add_parser("adder")
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--cin", type=int, default=0)
    p = sub.add_parser("builder")
    p.add_argument("name", choices=sorted(BUILDERS))
    p.add_argument("--n", type=int)
    p.add_argument("--form")
    p.add_argument("--priority")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("run")
    p.add_argument("file")
    p.add_argument("--wave", action="append", default=[])
    p.add_argument("--clock")
    sub.add_parser("sevenseg")
    p = sub.add_parser("majority")
    p.add_argument("--n", type=int, default=3)
    p = sub.add_parser("converter")
    p.add_argument("kind", choices=["excess3-bcd", "bcd-excess3"])
    p = sub.add_parser("encoder")
    p.add_argument("--priority", default="high-index", choices=["high-index", "low-index"])
    p = sub.add_parser("gen")
    p.add_argument("kind")
    p.add_argument("--seed")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("solve")
    p.add_argument("gen_id")
    args = ap.parse_args(argv)
    try:
        return _run(args, ap)
    except CircuitError as e:
        print("Problems with the circuit:")
        for m in e.errors:
            print("  - " + m)
        return 1


def _run(args, ap):
    c = args.cmd
    if c is None:
        print(CLI_HELP)
        return 0
    if c == "sim":
        nl = _load_netlist(args.file)
        tt = truth_table(nl, args.inputs.split(",") if args.inputs else None)
        print(json.dumps(tt) if args.json else table_text(tt))
        if tt["conflicts"]:
            print("bus conflict in rows: %s" % tt["conflicts"])
    elif c == "validate":
        errs, warns = lint(_load_netlist(args.file))
        for e in errs:
            print("ERROR: " + e)
        for w in warns:
            print("warning: " + w)
        print("OK" if not errs else "%d error(s)" % len(errs))
        return 1 if errs else 0
    elif c == "check":
        nl = _load_netlist(args.file)
        if args.spec:
            with open(args.spec, encoding="utf-8") as f:
                spec = json.load(f)
        else:
            spec = {"outputs": dict(o.split("=", 1) for o in args.out)}
            if args.vars:
                spec["vars"] = args.vars.split(",")
            if args.allowed:
                spec["allowed"] = args.allowed.split(",")
            if args.max_inputs:
                spec["max_gate_inputs"] = args.max_inputs
        probs = check(nl, spec)
        print("PASS" if not probs else "FAIL:\n  - " + "\n  - ".join(probs))
        return 1 if probs else 0
    elif c == "delay":
        r = propagation_delay(_load_netlist(args.file), _delays_arg(args))
        print("\n".join(r["steps"]))
    elif c == "analyze":
        print("\n".join(analyze(_load_netlist(args.file))["steps"]))
    elif c == "build":
        nl = build_from_expr(args.expr, args.vars.split(",") if args.vars else None, args.name)
        if args.json:
            print(json.dumps(nl, indent=1))
        else:
            print("%d components:" % len(nl["components"]))
            for comp in nl["components"]:
                print("  %s %s" % (comp["id"], comp["type"]))
            print(table_text(truth_table(nl)))
    elif c == "mux":
        vs = args.vars.split(",")
        pf = parse_function(args.function, len(vs))
        ms = pf[0] if pf else minterms_of(args.function, vs)
        r = mux_implementation(ms, vs, args.size, pf[1] if pf else ())
        print(json.dumps(r["netlist"], indent=1) if args.json else "\n".join(r["steps"]))
    elif c == "decoder":
        vs = args.vars.split(",")
        funcs = {}
        for i, f in enumerate(args.functions):
            name, body = (f.split("=", 1) if "=" in f else ("F%d" % (i + 1), f))
            pf = parse_function(body, len(vs))
            funcs[name.strip()] = pf[0] if pf else minterms_of(body, vs)
        r = decoder_implementation(funcs, vs)
        print(json.dumps(r["netlist"], indent=1) if args.json else "\n".join(r["steps"]))
    elif c == "addsub":
        r = addsub_eval(args.a, args.b, args.m)
        print("\n".join(r["lines"]))
        print("ANSWER: S3S2S1S0 = %s  C = %d  V = %d" % (r["S"], r["C"], r["V"]))
    elif c == "adder":
        r = adder4_eval(args.a, args.b, args.cin)
        print("\n".join(r["lines"]))
        for k in "ABCS":
            print("  " + "  ".join("%s = %s" % kv for kv in r[k].items()))
    elif c == "builder":
        kw = {}
        if args.n:
            kw["n"] = args.n
        if args.form:
            kw["form"] = args.form
        if args.priority:
            kw["priority"] = args.priority
        nl = BUILDERS[args.name](**kw)
        if args.json:
            print(json.dumps(nl, indent=1))
        else:
            print(nl.get("caption", args.name))
            if not is_sequential(nl):
                print(table_text(truth_table(nl)))
    elif c == "run":
        nl = _load_netlist(args.file)
        waves = dict(w.split("=", 1) for w in args.wave)
        r = simulate_sequence(nl, waves, clock=args.clock)
        for s in r["slots"]:
            print("t=%d in=%s state=%s out=%s next=%s" % (s["t"], s["inputs"], s["state"], s["outputs"], s["next_state"]))
        for k, v in r["outputs"].items():
            print("%s: %s" % (k, v))
    elif c == "sevenseg":
        r = seven_segment()
        print("ABCD | abcdefg   (codes 1010-1111 blank)")
        for row in r["table"]:
            print("%s | %s" % tuple(row))
        for s, e in r["sop"].items():
            print("%s = Σ(%s) = %s" % (s, ", ".join(map(str, r["minterms"][s])), e))
    elif c == "majority":
        r = majority(args.n)
        for row in r["truth_table"]:
            print(" ".join(row))
        print("F = Σ(%s) = %s" % (", ".join(map(str, r["minterms"])), r["sop"]))
        print("\n".join(r["mux"]["steps"]))
    elif c == "converter":
        r = code_converter(args.kind)
        print(" ".join(r["inputs"]) + " -> " + " ".join(r["outputs"]))
        for row in r["table"]:
            print("%s -> %s" % tuple(row))
        for o, e in r["sop"].items():
            print("%s = %s   (Σ(%s) + d(%s))" % (o, e, ", ".join(map(str, r["minterms"][o])),
                                                 ", ".join(map(str, r["dontcare"]))))
    elif c == "encoder":
        r = priority_encoder(args.priority)
        print("D0 D1 D2 D3 | x y V   (priority: %s)" % args.priority)
        for row in r["table"]:
            print(" ".join(x.rjust(2) for x in row[:4]) + " | " + " ".join(row[4:]))
        for o, e in r["sop"].items():
            print("%s = %s" % (o, e))
    elif c == "gen":
        if args.kind == "list":
            print("\n".join(GEN_KINDS))
            return 0
        q = generate(args.kind, args.seed)
        if args.json:
            print(json.dumps(q, indent=1, ensure_ascii=False))
        else:
            print(q["id"])
            print(q["prompt"])
            for p in q["parts"]:
                print("(%s) %s" % (p["id"], p["prompt"]))
    elif c == "solve":
        print(solve(args.gen_id))
    return 0


if __name__ == "__main__":
    sys.exit(main())
