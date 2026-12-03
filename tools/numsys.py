#!/usr/bin/env python3
"""Number systems, complements, signed numbers and binary codes, exactly as in Mano & Ciletti,
*Digital Design* 5th ed., Chapter 1 (printed page numbers; PDF page = printed page + 18).

Textbook conventions followed (and where they come from):
  * Base conversion (1.3, pp. 6-8): integer part by repeated division by r, remainders read bottom-up
    (Example 1.1 / 1.2); fraction part by repeated multiplication by r, integers read top-down
    (Example 1.3 / 1.4). A non-terminating fraction is TRUNCATED after `max_frac` digits (Example 1.4
    stops after six digits: (0.513)10 = (0.406517...)8) and marked with "...".
  * Octal/hex <-> binary by grouping 3/4 bits from the binary point outward (1.4, pp. 8-9).
  * Complements (1.5, pp. 10-12): (r-1)'s = (r^n - 1) - N (subtract every digit from r-1);
    r's = r^n - N for N != 0 and 0 for N = 0. A radix point is removed temporarily and restored.
  * Subtraction with complements (1.5, pp. 12-14): add M to the complement of N; with r's complement an
    end carry is discarded (result positive); NO end carry -> answer = -(r's complement of the sum).
    With (r-1)'s complement the end carry is added back (end-around carry, Example 1.8).
  * Signed numbers (1.6, pp. 14-18, Table 1.3): signed-magnitude, signed-1's-complement,
    signed-2's-complement. 2's-complement addition: add including the sign bits, discard the carry out of
    the sign position. Overflow (4.5, p. 143): unsigned -> end carry out of the MSB; signed -> carry INTO the
    sign bit != carry OUT of the sign bit. Range of an n-bit 2's-complement register: -2^(n-1) .. 2^(n-1)-1
    (Table 1.3 for n=4; p. 143 "+127 to -128" for 8 bits). NOTE: the lecturer's Quiz-3 notes
    (material/pages/notes_quiz3-notes-2.png) give the signed range as -(2^(n-1)-1) .. +(2^(n-1)-1), which is
    the signed-magnitude / 1's-complement range. Model answers give the 2's-complement range and mention the
    lecturer's form; grade checks accept both.
  * Quiz 4 operands written WITHOUT a sign (e.g. "10 + 10", "5 + 7") are treated as UNSIGNED 4-bit numbers
    ("For signed numbers, use signed-2's-complement": the signed ones are written "(+7) + (-2)"). 10 does not
    fit a signed 4-bit register (-8..+7), which confirms the reading. Overflow for unsigned = end carry.
    The step output always also shows the signed reading of the same bit patterns.
  * Codes (1.7, pp. 18-26): BCD (Table 1.4; 1010-1111 are not BCD digits), BCD addition (add 0110 when the
    binary sum > 1001 or produces a carry, p. 20-21), Table 1.5 codes 2421 / excess-3 / 8,4,-2,-1 (only the
    combinations listed in the table are valid; the "unused" rows are invalid), Gray code (Table 1.6),
    ASCII (Table 1.7) with the parity bit in the leftmost (MSB) position (p. 26). Minimum bits for k items =
    ceil(log2 k) (p. 18: "An n-bit binary code ... up to 2^n distinct combinations").
  * Register contents (1.8, p. 27): the same bits read as BCD / excess-3 / unsigned / signed. A BCD reading
    is "meaningless" when a 4-bit group is not assigned to a decimal digit.
"""

CLI_HELP = """numsys.py: Mano Ch 1 engine (study num ... / study code ...)
  conv  156.25 --from 10 --to 2 [--max-frac 8]       base conversion with the textbook tables
  comp  1011000 [--base 2] [--kind r|r-1|2s|1s|10s|9s] [--digits n]
  sub   1010100 1000011 [--base 2] [--kind r|r-1]     subtraction with complements (Mano 1.5)
  signed 10100001                                      read a pattern: unsigned / s-m / 1's / 2's
  encode -62 --bits 8 [--rep 2s|1s|sm|all]             decimal -> signed n-bit pattern
  add   +7 -2 --bits 4 | add 0111 1110 --bits 4 [--sub] [--signed|--unsigned]
  range 32 [--signed|--unsigned]                       n-bit register ranges (exact integers + 2^n form)
  register 10100001                                    Quiz 2 style: BCD / excess-3 / unsigned / signed
  bcd 185 | bcd 000110000101 [--encode|--decode] | bcdadd 184 576   BCD encode / decode / addition
                                                       (0/1 strings of 4k bits are decoded unless --encode)
  excess3 395 | excess3 011011001000   2421 7 | 84-2-1 7   gray 1011 [--to-binary]
  ascii BITS --parity even [--codes 66,73,84,83]       8-bit ASCII with the parity bit in the MSB
  minbits 12                                           ceil(log2 k)
  gen KIND [--seed S] | gen list | solve gen:KIND:SEED
"""

import argparse
import json
import math
import random
import re
import sys
from fractions import Fraction

DIGITS = "0123456789ABCDEF"
SUBSCRIPT = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
MINUS = "−"


def sub(base):
    """Subscript for a base: sub(2) -> '₂'."""
    return str(base).translate(SUBSCRIPT)


def paren(s, base):
    """'(1011)₂' style."""
    return f"({s}){sub(base)}"


def _sgn(v):
    return MINUS if v < 0 else ""


def fmt_int(v):
    """Integer with thousands separators and a real minus sign."""
    return f"{_sgn(v)}{abs(v):,}"


def dec_str(fr, places=10):
    """Exact decimal string for a Fraction when it terminates, else rounded with '…'."""
    fr = Fraction(fr)
    neg = fr < 0
    fr = abs(fr)
    d = fr.denominator
    while d % 2 == 0:
        d //= 2
    while d % 5 == 0:
        d //= 5
    ip = fr.numerator // fr.denominator
    rest = fr - ip
    digits = []
    exact = d == 1
    limit = 60 if exact else places
    while rest and len(digits) < limit:
        rest *= 10
        dg = rest.numerator // rest.denominator
        digits.append(str(dg))
        rest -= dg
    s = str(ip) + ("." + "".join(digits) if digits else "")
    if not exact:
        s += "…"
    return ("-" if neg else "") + s


# ---------------------------------------------------------------- parsing numbers

def _clean_number(s):
    s = str(s).strip().replace(" ", "").replace("_", "").replace(MINUS, "-")
    m = re.fullmatch(r"\(([^()]*)\)[₀-₉0-9]*", s)          # (1011)2 / (1011)₂
    if m:
        s = m.group(1)
    s = re.sub(r"[₀-₉]+$", "", s)
    return s


def digit_value(ch, base):
    v = DIGITS.find(ch.upper())
    if v < 0 or v >= base:
        raise ValueError(f"'{ch}' is not a digit in base {base} (allowed: {DIGITS[:base]})")
    return v


def parse_number(s, base=10):
    """'156.25' in base -> Fraction. Accepts a sign, a radix point, '(1011)₂' wrappers, spaces."""
    if not 2 <= base <= 16:
        raise ValueError("base must be 2..16")
    t = _clean_number(s)
    neg = t.startswith("-")
    t = t.lstrip("+-")
    if not t or t.count(".") > 1:
        raise ValueError(f"cannot read the number '{s}'")
    ip, _, fp = t.partition(".")
    val = Fraction(0)
    for ch in ip:
        val = val * base + digit_value(ch, base)
    scale = Fraction(1)
    for ch in fp:
        scale /= base
        val += digit_value(ch, base) * scale
    return -val if neg else val


# ---------------------------------------------------------------- base conversion

def int_to_base(n, base):
    """Non-negative int -> digit string in base."""
    if n == 0:
        return "0"
    out = []
    while n:
        n, r = divmod(n, base)
        out.append(DIGITS[r])
    return "".join(reversed(out))


def division_table(n, base):
    """Mano Example 1.1 rows: (dividend, quotient, remainder) until the quotient is 0."""
    rows = []
    if n == 0:
        return [(0, 0, 0)]
    while n:
        q, r = divmod(n, base)
        rows.append((n, q, r))
        n = q
    return rows


def multiplication_table(frac, base, max_frac=8):
    """Mano Example 1.3 rows: (fraction, product, integer digit, new fraction). Returns (rows, terminated)."""
    rows = []
    f = Fraction(frac)
    while f and len(rows) < max_frac:
        p = f * base
        dgt = p.numerator // p.denominator
        nf = p - dgt
        rows.append((f, p, dgt, nf))
        f = nf
    return rows, f == 0


def frac_to_base(frac, base, max_frac=8):
    rows, done = multiplication_table(frac, base, max_frac)
    return "".join(DIGITS[r[2]] for r in rows), done


def value_to_base(val, base, max_frac=8):
    """Fraction -> (string, exact?) in base."""
    val = Fraction(val)
    neg = val < 0
    val = abs(val)
    ip = val.numerator // val.denominator
    fp = val - ip
    s = int_to_base(ip, base)
    exact = True
    if fp:
        fd, exact = frac_to_base(fp, base, max_frac)
        s += "." + fd + ("" if exact else "…")
    return ("-" if neg else "") + s, exact


def _pow2(base):
    return {2: 1, 4: 2, 8: 3, 16: 4}.get(base)


def _power_series(digits_str, base):
    """Mano 1.2 expansion lines for converting to decimal."""
    t = digits_str.lstrip("+-")
    ip, _, fp = t.partition(".")
    terms, vals = [], []
    for i, ch in enumerate(ip):
        e = len(ip) - 1 - i
        d = digit_value(ch, base)
        terms.append(f"{d}×{base}^{e}")
        vals.append(Fraction(d) * Fraction(base) ** e)
    for i, ch in enumerate(fp):
        e = -(i + 1)
        d = digit_value(ch, base)
        terms.append(f"{d}×{base}^{e}")
        vals.append(Fraction(d) * Fraction(base) ** e)
    return terms, vals


def _group_bits_to_base(bits, k):
    """Binary string (maybe with a point) -> groups of k bits from the point outward."""
    ip, _, fp = bits.partition(".")
    pad_i = (-len(ip)) % k
    ip2 = "0" * pad_i + ip
    pad_f = (-len(fp)) % k if fp else 0
    fp2 = fp + "0" * pad_f
    ig = [ip2[i:i + k] for i in range(0, len(ip2), k)]
    fg = [fp2[i:i + k] for i in range(0, len(fp2), k)] if fp else []
    return ig, fg


def convert(number, from_base=10, to_base=2, max_frac=8):
    """Convert a number between bases 2..16 with the textbook's working.

    Returns dict: answer (digit string), exact (False when a fraction was truncated), value (Fraction),
    steps (list of text lines), text (full exam-style working)."""
    from_base, to_base = int(from_base), int(to_base)
    val = parse_number(number, from_base)
    src = _clean_number(number).upper().lstrip("+")
    neg = val < 0
    if neg:
        src = src.lstrip("-")
    steps = []
    k1, k2 = _pow2(from_base), _pow2(to_base)
    if from_base == to_base:
        ans, exact = value_to_base(val, to_base, max_frac)
        steps.append("Same base: nothing to convert.")
    elif k1 and k2 and from_base != 4 and to_base != 4:
        # grouping shortcut (Mano 1.4)
        if from_base == 2:
            bits = src
        else:
            ip, _, fp = src.partition(".")
            gi = [format(digit_value(c, from_base), f"0{k1}b") for c in ip]
            gf = [format(digit_value(c, from_base), f"0{k1}b") for c in fp]
            steps.append(f"Each base-{from_base} digit -> {k1} bits (Table 1.2):")
            steps.append("   " + "  ".join(f"{c}={g}" for c, g in zip(ip, gi))
                         + ("   .   " + "  ".join(f"{c}={g}" for c, g in zip(fp, gf)) if fp else ""))
            bits = "".join(gi) + ("." + "".join(gf) if fp else "")
            steps.append(f"   {paren(src, from_base)} = {paren(bits, 2)}")
        if to_base == 2:
            ip, _, fp = bits.partition(".")
            ip = ip.lstrip("0") or "0"
            fp = fp.rstrip("0")
            ans = ip + ("." + fp if fp else "")
            exact = True
        else:
            ig, fg = _group_bits_to_base(bits, k2)
            steps.append(f"Group the bits in {k2}s starting at the binary point (pad with 0s at the ends):")
            line1 = "  ".join(ig) + ("  .  " + "  ".join(fg) if fg else "")
            line2 = "  ".join(DIGITS[int(g, 2)].rjust(k2) for g in ig) + \
                ("  .  " + "  ".join(DIGITS[int(g, 2)].rjust(k2) for g in fg) if fg else "")
            steps.append("   " + line1)
            steps.append("   " + line2)
            ip = "".join(DIGITS[int(g, 2)] for g in ig).lstrip("0") or "0"
            fp = "".join(DIGITS[int(g, 2)] for g in fg).rstrip("0")
            ans = ip + ("." + fp if fp else "")
            exact = True
    else:
        if from_base != 10:
            terms, vals = _power_series(src, from_base)
            steps.append(f"To decimal: expand in powers of {from_base} (Mano 1.2):")
            steps.append(f"   {paren(src, from_base)} = " + " + ".join(terms))
            steps.append("              = " + " + ".join(dec_str(v) for v in vals)
                         + f" = {paren(dec_str(abs(val)), 10)}")
        if to_base == 10:
            ans, exact = dec_str(abs(val)), True
            if ans.endswith("…"):
                exact = False
        else:
            a = abs(val)
            ip = a.numerator // a.denominator
            fp = a - ip
            rows = division_table(ip, to_base) if ip else []
            if ip:
                steps.append(f"Integer part {ip}: divide by {to_base} repeatedly; the remainders are the digits "
                             f"a0, a1, ... (Mano Example 1.1):")
            else:
                steps.append("Integer part 0 -> 0")
            w = len(str(ip))
            for i, (n, q, r) in enumerate(rows):
                rd = f"{r}" if r < 10 else f"{r} ({DIGITS[r]})"
                steps.append(f"   {str(n).rjust(w)} / {to_base} = {str(q).rjust(w)}  remainder {rd:<7} a{i} = {DIGITS[r]}")
            istr = int_to_base(ip, to_base)
            if ip:
                steps.append(f"   read the remainders from the bottom up: {paren(istr, to_base)}")
            ans, exact = istr, True
            if fp:
                mrows, exact = multiplication_table(fp, to_base, max_frac)
                steps.append(f"Fraction part {dec_str(fp)}: multiply by {to_base} repeatedly; the integer parts are "
                             f"the digits a-1, a-2, ... (Mano Example 1.3):")
                fw = max(len(dec_str(r[0])) for r in mrows)
                pw = max(len(dec_str(r[1])) for r in mrows)
                nw = max(len(dec_str(r[3])) for r in mrows)
                for i, (f, p, dgt, nf) in enumerate(mrows):
                    dd = f"{dgt}" if dgt < 10 else f"{dgt} ({DIGITS[dgt]})"
                    steps.append(f"   {dec_str(f).rjust(fw)} × {to_base} = {dec_str(p).rjust(pw)}   integer {dd:<6} "
                                 f"fraction {dec_str(nf).ljust(nw)}   a-{i + 1} = {DIGITS[dgt]}")
                fstr = "".join(DIGITS[r[2]] for r in mrows)
                if not exact:
                    steps.append(f"   the fraction does not terminate: stop after {max_frac} digits (truncate, as in Example 1.4)")
                steps.append(f"   read the integers from the top down: {paren('0.' + fstr + ('' if exact else '…'), to_base)}")
                ans = istr + "." + fstr + ("" if exact else "…")
    if neg:
        ans = "-" + ans
    head = f"{paren(('-' if neg else '') + src, from_base)} = {paren(ans, to_base)}"
    steps.append("Answer: " + head)
    return {"answer": ans, "exact": exact, "value": val, "steps": steps,
            "text": f"Convert {paren(('-' if neg else '') + src, from_base)} to base {to_base}\n" + "\n".join(steps)}


# ---------------------------------------------------------------- complements (Mano 1.5)

_KIND_ALIASES = {"r": "r", "radix": "r", "2s": "r", "2": "r", "10s": "r", "rs": "r", "r's": "r",
                 "r-1": "r-1", "diminished": "r-1", "1s": "r-1", "1": "r-1", "9s": "r-1", "r-1s": "r-1",
                 "(r-1)'s": "r-1", "(r-1)s": "r-1", "15s": "r-1", "7s": "r-1", "8s": "r", "16s": "r"}


def _kind(kind):
    key = str(kind).lower().replace("’", "'")
    k = _KIND_ALIASES.get(key) or _KIND_ALIASES.get(key.replace("'", ""))
    if k is None:
        raise ValueError(f"unknown complement kind '{kind}' (use r, r-1, 2s, 1s, 10s, 9s)")
    return k


def comp_name(base, kind):
    return f"{base}'s" if kind == "r" else f"{base - 1}'s"


def complement(number, base=2, kind="r", digits=None):
    """(r-1)'s or r's complement of an n-digit base-r number (Mano 1.5). A radix point is removed temporarily
    and restored. `digits` pads to n digits first. Returns dict(answer, steps, text)."""
    base = int(base)
    kind = _kind(kind)
    s = _clean_number(number).upper().lstrip("+")
    point = s.find(".")
    raw = s.replace(".", "")
    for ch in raw:
        digit_value(ch, base)
    if digits and len(raw) < digits:
        raw = "0" * (digits - len(raw)) + raw
        if point >= 0:
            point += digits - len(s.replace(".", ""))
    n = len(raw)
    top = DIGITS[base - 1]
    dim = "".join(DIGITS[base - 1 - digit_value(c, base)] for c in raw)
    steps = []
    name = comp_name(base, kind)
    if point >= 0:
        steps.append("Remove the radix point temporarily (Mano 1.5); restore it at the end.")
    steps.append(f"n = {n} digits.  {base - 1}'s complement = ({base}^{n} - 1) - N: subtract every digit from {top}:")
    steps.append(f"     {top * n}")
    steps.append(f"   - {raw}")
    steps.append(f"   = {dim}")
    if kind == "r-1":
        res = dim
    else:
        nv = int(raw, base)
        if nv == 0:
            res = "0" * n
            steps.append(f"N = 0, so its {name} complement is 0 (Mano: r^n - N for N != 0, 0 for N = 0).")
        else:
            res = int_to_base((int(dim, base) + 1) % base ** n, base).rjust(n, "0")
            steps.append(f"{name} complement = {base - 1}'s complement + 1 = {dim} + 1 = {res}")
            if base == 2:
                steps.append("   shortcut: keep the least significant 0's and the first 1, complement every bit to the left.")
            elif base == 10:
                steps.append("   shortcut: keep the least significant 0's, subtract the first nonzero digit from 10, the rest from 9.")
    if point >= 0:
        res = res[:point] + "." + res[point:]
    steps.append(f"Answer: the {name} complement of {s} is {res}")
    return {"answer": res, "steps": steps, "text": "\n".join(steps)}


def _add_digits(a, b, base):
    """Add two equal-length digit strings; returns (sum string same length, end carry)."""
    carry, out = 0, []
    for x, y in zip(reversed(a), reversed(b)):
        t = digit_value(x, base) + digit_value(y, base) + carry
        out.append(DIGITS[t % base])
        carry = t // base
    return "".join(reversed(out)), carry


def subtract_with_complement(m, n, base=2, kind="r"):
    """M - N for unsigned base-r integers using the r's or (r-1)'s complement (Mano 1.5, Examples 1.5-1.8)."""
    base = int(base)
    kind = _kind(kind)
    M = _clean_number(m).upper().lstrip("+")
    N = _clean_number(n).upper().lstrip("+")
    width = max(len(M), len(N))
    Mp, Np = M.rjust(width, "0"), N.rjust(width, "0")
    name = comp_name(base, kind)
    steps = []
    if Mp != M or Np != N:
        steps.append(f"Both numbers must have the same number of digits ({width}): M = {Mp}, N = {Np}")
    c = complement(Np, base, kind)["answer"]
    s, carry = _add_digits(Mp, c, base)
    w = width + 1
    steps.append(f"{'M ='.rjust(26)} {Mp.rjust(w)}")
    steps.append(f"{(name + ' complement of N =').rjust(26)} +{c.rjust(w - 1)}" if len(c) == w - 1 else
                 f"{(name + ' complement of N =').rjust(26)} {c.rjust(w)}")
    steps.append(f"{'Sum ='.rjust(26)} {(('1' if carry else '') + s).rjust(w)}")
    if kind == "r":
        if carry:
            steps.append(f"{('Discard end carry ' + str(base) + '^' + str(width) + ' =').rjust(26)} -{('1' + '0' * width).rjust(w - 1)}")
            steps.append(f"{'Answer: M - N ='.rjust(26)} {s.rjust(w)}")
            steps.append("The end carry means M >= N, so the result is positive.")
            ans = s
        else:
            cs = complement(s, base, "r")["answer"]
            steps.append(f"There is no end carry, so M < N: answer = -({name} complement of {s}) = -{cs}")
            ans = "-" + cs
    else:
        if carry:
            s2, _ = _add_digits(s, "1".rjust(width, "0"), base)
            steps.append(f"{'End-around carry ='.rjust(26)} +{'1'.rjust(w - 1)}")
            steps.append(f"{'Answer: M - N ='.rjust(26)} {s2.rjust(w)}")
            ans = s2
        else:
            cs = complement(s, base, "r-1")["answer"]
            steps.append(f"There is no end carry, so M < N: answer = -({name} complement of {s}) = -{cs}")
            ans = "-" + cs
    check = int(Mp, base) - int(Np, base)
    steps.append(f"Check in decimal: {int(Mp, base)} - {int(Np, base)} = {check}")
    return {"answer": ans, "end_carry": carry, "steps": steps,
            "text": f"Using {name} complement, subtract {M} - {N} (base {base}):\n" + "\n".join(steps)}


# ---------------------------------------------------------------- signed numbers (Mano 1.6)

REPS = {"unsigned": "unsigned", "u": "unsigned",
        "sm": "signed-magnitude", "signed-magnitude": "signed-magnitude", "magnitude": "signed-magnitude",
        "1s": "signed-1's-complement", "1": "signed-1's-complement", "signed-1's-complement": "signed-1's-complement",
        "2s": "signed-2's-complement", "2": "signed-2's-complement", "signed-2's-complement": "signed-2's-complement"}


def _rep(rep):
    r = REPS.get(str(rep).lower().replace("’", "'"))
    if not r:
        raise ValueError(f"unknown representation '{rep}' (unsigned, sm, 1s, 2s)")
    return r


def _bits(s):
    b = _clean_number(s).replace(" ", "")
    if not b or set(b) - {"0", "1"}:
        raise ValueError(f"'{s}' is not a bit pattern")
    return b


def flip(bits):
    return "".join("1" if c == "0" else "0" for c in bits)


def twos(bits):
    """2's complement of an n-bit pattern (n bits kept)."""
    n = len(bits)
    return format((-int(bits, 2)) % (1 << n), f"0{n}b")


def value_of(bits, rep):
    """Integer value of a bit pattern in a representation. Negative zero is returned as 0 (see interpret)."""
    b = _bits(bits)
    rep = _rep(rep)
    n = len(b)
    u = int(b, 2)
    if rep == "unsigned" or b[0] == "0":
        return u
    if rep == "signed-magnitude":
        return -int(b[1:] or "0", 2)
    if rep == "signed-1's-complement":
        return -int(flip(b), 2)
    return u - (1 << n)


def interpret(bits):
    """Read one bit pattern as unsigned / signed-magnitude / signed-1's / signed-2's (Mano 1.6) with steps.
    Returns dict rep -> {"value": int, "text": "−95", "steps": [...]}."""
    b = _bits(bits)
    n = len(b)
    out = {}
    u = int(b, 2)
    terms = [f"2^{n - 1 - i}" for i, c in enumerate(b) if c == "1"]
    vals = [str(1 << (n - 1 - i)) for i, c in enumerate(b) if c == "1"]
    out["unsigned"] = {"value": u, "text": str(u),
                       "steps": [f"unsigned: {' + '.join(terms) or '0'} = {' + '.join(vals) or '0'} = {u}"]}
    mag = int(b[1:] or "0", 2)
    if b[0] == "0":
        for rep in ("signed-magnitude", "signed-1's-complement", "signed-2's-complement"):
            out[rep] = {"value": u, "text": f"+{u}",
                        "steps": [f"{rep}: sign bit 0 -> positive; the other bits {b[1:]} = {u}, so +{u}"]}
        return out
    out["signed-magnitude"] = {"value": -mag, "text": f"{MINUS}{mag}",
                               "steps": [f"signed-magnitude: sign bit 1 -> negative; magnitude {b[1:]} = {mag}, so {MINUS}{mag}"]}
    c1 = flip(b)
    m1 = int(c1, 2)
    out["signed-1's-complement"] = {"value": -m1, "text": f"{MINUS}{m1}",
                                    "steps": [f"signed-1's-complement: sign bit 1 -> negative; complement every bit: "
                                              f"{b} -> {c1} = {m1}, so {MINUS}{m1}"]}
    c2 = twos(b)
    m2 = int(c2, 2)
    out["signed-2's-complement"] = {"value": -m2, "text": f"{MINUS}{m2}",
                                    "steps": [f"signed-2's-complement: sign bit 1 -> negative; take the 2's complement: "
                                              f"{b} -> {c1} + 1 = {c2} = {m2}, so {MINUS}{m2}",
                                              f"   (check: -2^{n - 1} + {u - (1 << (n - 1))} = {u - (1 << n)})"]}
    return out


def signed_range(n, rep="2s"):
    """(lo, hi) of an n-bit register in a representation."""
    rep = _rep(rep)
    n = int(n)
    if rep == "unsigned":
        return 0, (1 << n) - 1
    if rep == "signed-2's-complement":
        return -(1 << (n - 1)), (1 << (n - 1)) - 1
    return -((1 << (n - 1)) - 1), (1 << (n - 1)) - 1


def range_text(n, signed=False):
    """Exam-style range answer for an n-bit register (exact integers and powers of two).

    Unsigned: 0 to 2^n - 1 (Mano 1.8 p. 27). Signed: the 2's-complement range -2^(n-1) to 2^(n-1) - 1
    (Table 1.3, p. 143) plus the lecturer's Quiz-3 notes form -(2^(n-1) - 1) to +(2^(n-1) - 1)."""
    n = int(n)
    if not signed:
        lo, hi = signed_range(n, "unsigned")
        return {"answer": f"0 to {hi:,}", "power": f"0 to 2^{n} − 1",
                "accept": [f"0 to {hi}", f"0 to 2^{n}-1"],
                "text": f"unsigned {n}-bit: 0 to 2^{n} − 1 = 0 to {hi:,}"}
    lo, hi = signed_range(n, "2s")
    lo2, hi2 = signed_range(n, "sm")
    return {"answer": f"{MINUS}{-lo:,} to +{hi:,}", "power": f"−2^{n - 1} to 2^{n - 1} − 1",
            "accept": [f"-{-lo} to {hi}", f"-2^{n - 1} to 2^{n - 1}-1", f"-{-lo2} to {hi2}",
                       f"-(2^{n - 1}-1) to 2^{n - 1}-1"],
            "text": (f"signed {n}-bit (signed-2's-complement): −2^{n - 1} to 2^{n - 1} − 1 = {MINUS}{-lo:,} to +{hi:,}\n"
                     f"   (lecturer's Quiz-3 notes write −(2^{n - 1} − 1) to +(2^{n - 1} − 1) = {MINUS}{-lo2:,} to +{hi2:,},\n"
                     f"    which is the signed-magnitude / 1's-complement range; 2's complement has one extra negative value)")}


def encode_signed(value, n, rep="2s"):
    """Decimal -> n-bit pattern in a representation, with the textbook steps (Mano 1.6, the -9 example).
    Raises ValueError when the value does not fit."""
    rep = _rep(rep)
    v = int(value)
    n = int(n)
    lo, hi = signed_range(n, rep)
    if not lo <= v <= hi:
        raise ValueError(f"{v} does not fit in {n} bits as {rep} (range {lo} to {hi})")
    steps = []
    pos = format(abs(v), f"0{n}b")
    if rep == "unsigned" or v >= 0:
        steps.append(f"+{abs(v)} in {n} bits: {pos}" + ("" if rep == "unsigned" else " (sign bit 0)"))
        return {"bits": pos, "steps": steps, "text": "\n".join(steps)}
    steps.append(f"+{-v} in {n} bits: {pos}")
    if rep == "signed-magnitude":
        res = "1" + pos[1:]
        steps.append(f"signed-magnitude: change only the sign bit to 1 -> {res}")
    elif rep == "signed-1's-complement":
        res = flip(pos)
        steps.append(f"signed-1's-complement: complement every bit (including the sign bit) -> {res}")
    else:
        c1 = flip(pos)
        res = twos(pos)
        steps.append(f"signed-2's-complement: 1's complement {c1}, add 1 -> {res}")
        steps.append(f"   (shortcut: keep the rightmost 0's and the first 1, flip the rest)")
    return {"bits": res, "steps": steps, "text": "\n".join(steps)}


def parse_operand(tok, n):
    """CLI/question operand -> (int value or None, bits or None, explicit_sign).
    '+7', '-2', '(−5)' -> decimal with sign; '0111' (only 0/1 and exactly n chars) -> bit pattern; '10' -> decimal."""
    t = str(tok).strip().replace(MINUS, "-").replace(" ", "")
    if t.startswith("(") and t.endswith(")"):
        t = t[1:-1]
    explicit = t[:1] in "+-"
    if not explicit and set(t) <= {"0", "1"} and len(t) == n:
        return None, t, False
    return int(t), None, explicit


def _carry_chain(a, b, cin=0):
    """Ripple addition of two n-bit strings. Returns (sum bits, carries list c[0..n] with c[0] = cin)."""
    n = len(a)
    c = [cin]
    s = []
    for i in range(n):
        x, y = int(a[n - 1 - i]), int(b[n - 1 - i])
        t = x + y + c[-1]
        s.append(str(t % 2))
        c.append(t // 2)
    return "".join(reversed(s)), c


def add(a, b, n=4, signed=None, subtract=False):
    """n-bit addition (or subtraction a - b) like Quiz 4, with carries row, carry out and overflow.

    a, b: int (decimal value) or a bit string of length n (or a token like '+7', '-2', '0111').
    signed: True / False / None = infer: signed if any decimal operand has an explicit sign or is negative;
    bit-pattern operands default to signed-2's-complement. A decimal operand that does not fit a signed
    n-bit register but fits unsigned (e.g. 10 in 4 bits) forces unsigned. Overflow per Mano 4.5 (p. 143):
    unsigned -> end carry; signed -> carry into the sign bit != carry out."""
    n = int(n)
    ops = []
    for x in (a, b):
        if isinstance(x, int):
            ops.append((x, None, x < 0))
        else:
            ops.append(parse_operand(x, n))
    notes = []
    any_dec = any(o[1] is None for o in ops)
    explicit = any(o[2] for o in ops if o[1] is None) or any(o[0] is not None and o[0] < 0 for o in ops)
    if signed is None:
        signed = explicit if any_dec else True
        if any_dec and not explicit:
            notes.append("No operand has a sign, so the numbers are read as UNSIGNED (Quiz 4: only the signed "
                         "values are written with + / −).")
    slo, shi = signed_range(n, "2s")
    ulo, uhi = signed_range(n, "unsigned")
    if signed:
        for v, bits, _ in ops:
            if bits is None and not slo <= v <= shi:
                if 0 <= v <= uhi and not explicit:
                    signed = False
                    notes.append(f"{v} cannot be represented as a signed-2's-complement {n}-bit number "
                                 f"(range {slo} to +{shi}); it is treated as unsigned ({ulo} to {uhi}).")
                    break
                raise ValueError(f"{v} cannot be represented in {n} bits as signed-2's-complement "
                                 f"(range {slo} to +{shi}).")
    enc = []
    steps = []
    for v, bits, _ in ops:
        if bits is not None:
            enc.append(bits)
            continue
        if signed:
            e = encode_signed(v, n, "2s")
        else:
            if not ulo <= v <= uhi:
                raise ValueError(f"{v} cannot be represented in {n} bits (unsigned range 0 to {uhi}).")
            e = encode_signed(v, n, "unsigned")
        enc.append(e["bits"])
        steps.append(f"{('+' if v >= 0 and signed else '') + str(v)}: "
                     + "; ".join(x.strip() for x in e["steps"] if "shortcut" not in x))
    A, B = enc
    if subtract:
        Bc = twos(B)
        steps.append(f"Subtraction: take the 2's complement of the subtrahend {B} -> {Bc} and ADD (Mano 1.6).")
        sbits, c = _carry_chain(A, flip(B), 1)
        Badd = flip(B)
        cin = 1
    else:
        sbits, c = _carry_chain(A, B, 0)
        Badd = B
        cin = 0
    cout, cmsb = c[n], c[n - 1]
    v_signed = cout != cmsb
    v_unsigned = (cout == 1) if not subtract else (cout == 0)
    sv = value_of(sbits, "2s")
    uv = int(sbits, 2)
    av = [value_of(x, "2s") if signed else int(x, 2) for x in (A, B)]
    true = av[0] - av[1] if subtract else av[0] + av[1]
    carries = "".join(str(x) for x in reversed(c[1:n])) + ("1" if cin else " ")
    op = "−" if subtract else "+"
    w = n + 2
    lines = [f"{'carries'.ljust(10)}{(str(cout) + carries).rjust(w)}",
             f"{''.ljust(10)}{A.rjust(w)}",
             f"{op.ljust(10)}{(Badd if not subtract else B).rjust(w)}" if not subtract else
             f"{'+ (2s c.)'.ljust(10)}{Bc.rjust(w)}",
             f"{''.ljust(10)}{('-' * (n + 1)).rjust(w)}",
             f"{''.ljust(10)}{(str(cout) + sbits).rjust(w)}"]
    if subtract:
        notes.append("(the ripple adder adds A + B' + 1; the carries shown include that +1)")
    mode = "signed" if signed else "unsigned"
    ovf = v_signed if signed else v_unsigned
    res = {"a_bits": A, "b_bits": B, "sum": sbits, "carry_out": cout, "carry_into_msb": cmsb,
           "overflow": ovf, "overflow_signed": v_signed, "overflow_unsigned": v_unsigned,
           "mode": mode, "value_signed": sv, "value_unsigned": uv, "true_result": true, "notes": notes}
    out = list(notes) + steps + lines
    out.append(f"{n}-bit result (the carry out of the MSB is not part of the result): {sbits}")
    if signed:
        out.append(f"Signed (2's complement): carry into the sign bit = {cmsb}, carry out = {cout} -> "
                   f"{'different -> OVERFLOW' if v_signed else 'equal -> no overflow'}")
        out.append(f"   {sbits} = {sv:+d}; the true {'difference' if subtract else 'sum'} is {true:+d}"
                   + ("" if not v_signed else f", which does not fit in {n} bits ({slo} to +{shi})"))
        out.append(f"   (unsigned reading of the same bits: {uv}, end carry {cout})")
    else:
        out.append(f"Unsigned: end carry out of the MSB = {cout} -> "
                   + (("OVERFLOW" if v_unsigned else "no overflow") if not subtract else
                      ("no borrow (A >= B)" if cout else "borrow: A < B, result is negative")))
        out.append(f"   {sbits} = {uv}; the true {'difference' if subtract else 'sum'} is {true}" + (f", which needs {n + 1} bits" if v_unsigned and not subtract else ""))
        out.append(f"   (signed-2's-complement reading of the same bits: ({value_of(A, '2s'):+d}) {op} ({value_of(B, '2s'):+d}) -> "
                   f"{sv:+d}, overflow {'yes' if v_signed else 'no'})")
    out.append(f"Answer: {sbits}   Overflow? {'Yes' if ovf else 'No'}")
    res["steps"] = out
    res["text"] = "\n".join(out)
    return res


# ---------------------------------------------------------------- codes (Mano 1.7)

BCD = {d: format(d, "04b") for d in range(10)}
EXCESS3 = {d: format(d + 3, "04b") for d in range(10)}
C2421 = dict(zip(range(10), ["0000", "0001", "0010", "0011", "0100", "1011", "1100", "1101", "1110", "1111"]))
C8421N = dict(zip(range(10), ["0000", "0111", "0110", "0101", "0100", "1011", "1010", "1001", "1000", "1111"]))
CODES = {"bcd": BCD, "8421": BCD, "excess3": EXCESS3, "excess-3": EXCESS3, "2421": C2421,
         "84-2-1": C8421N, "8,4,-2,-1": C8421N}
CODE_NAMES = {"bcd": "BCD", "8421": "BCD", "excess3": "excess-3", "excess-3": "excess-3", "2421": "2421",
              "84-2-1": "8,4,−2,−1", "8,4,-2,-1": "8,4,−2,−1"}


def _digits_of(num):
    s = str(num).strip().replace(" ", "").replace(",", "")
    if not s.isdigit():
        raise ValueError(f"'{num}' is not a non-negative decimal integer")
    return [int(c) for c in s]


def code_encode(num, code="bcd"):
    """Decimal digits -> 4-bit code groups (Table 1.4 / 1.5). Returns dict(answer 'xxxx xxxx', steps)."""
    table = CODES[code.lower()]
    ds = _digits_of(num)
    groups = [table[d] for d in ds]
    name = CODE_NAMES[code.lower()]
    steps = [f"{name}: each decimal digit -> its 4-bit code (Table {'1.4' if table is BCD else '1.5'}):"]
    steps.append("   " + "   ".join(f"{d}->{g}" for d, g in zip(ds, groups)))
    if table is EXCESS3:
        steps.append("   (excess-3 = the binary value of the digit plus 3)")
    ans = " ".join(groups)
    steps.append(f"Answer: ({''.join(map(str, ds))})10 = ({ans}){name}")
    return {"answer": ans, "bits": "".join(groups), "steps": steps, "text": "\n".join(steps)}


def code_decode(bits, code="bcd"):
    """4-bit code groups -> decimal digits. Invalid groups are reported (dict: answer or None, problems)."""
    table = CODES[code.lower()]
    inv = {v: k for k, v in table.items()}
    b = _bits(bits)
    if len(b) % 4:
        b = "0" * ((-len(b)) % 4) + b
    groups = [b[i:i + 4] for i in range(0, len(b), 4)]
    name = CODE_NAMES[code.lower()]
    steps, digs, problems = [], [], []
    for g in groups:
        if g in inv:
            digs.append(str(inv[g]))
            steps.append(f"   {g} -> {inv[g]}")
        else:
            digs.append("?")
            problems.append(f"{g} is not {'an' if name[0] in 'e8' else 'a'} {name} digit")
            steps.append(f"   {g} -> not assigned to any decimal digit in {name}")
    if problems:
        ans = None
        steps.append(f"Not valid {name}: " + "; ".join(problems)
                     + (" (only 0000-1001 are BCD digits; 1010-1111 are unused, Table 1.4)" if table is BCD else
                        " (unused combination in Table 1.5)"))
    else:
        ans = "".join(digs).lstrip("0") or "0"
        steps.append(f"Answer: ({' '.join(groups)}){name} = ({''.join(digs)})10")
    return {"answer": ans, "digits": digs, "groups": groups, "problems": problems,
            "steps": [f"Split into 4-bit groups and read each as a {name} digit:"] + steps,
            "text": "\n".join([f"Split into 4-bit groups and read each as a {name} digit:"] + steps)}


def bcd_add(a, b):
    """BCD addition digit by digit with the +6 (0110) correction (Mano p. 20-21, 184 + 576 = 760)."""
    da, db = _digits_of(a), _digits_of(b)
    n = max(len(da), len(db))
    da = [0] * (n - len(da)) + da
    db = [0] * (n - len(db)) + db
    carry = 0
    cols = []
    for x, y in zip(reversed(da), reversed(db)):
        cin = carry
        s = x + y + cin
        binsum = format(s, "04b") if s < 16 else format(s, "05b")
        fix = s > 9
        out = s + 6 if fix else s
        carry = 1 if fix else 0
        cols.append({"a": BCD[x], "b": BCD[y], "cin": cin, "binary": binsum, "add6": fix,
                     "digit": format(out % 16, "04b"), "cout": carry})
    cols.reverse()
    w = 7
    rows = [("carry in", [str(c["cin"]) if c["cin"] else "" for c in cols]),
            ("", [c["a"] for c in cols]), ("+", [c["b"] for c in cols]),
            ("binary sum", [c["binary"] for c in cols]),
            ("add 6", ["0110" if c["add6"] else "" for c in cols]),
            ("BCD sum", [c["digit"] for c in cols])]
    lines = [f"{lab:<11}" + "".join(v.rjust(w) for v in vals) for lab, vals in rows]
    total = int("".join(map(str, da))) + int("".join(map(str, db)))
    digs = " ".join(c["digit"] for c in cols)
    if carry:
        digs = "0001 " + digs
        lines.append(f"{'final carry':<11}" + "1".rjust(w) + "  -> leading BCD digit 0001")
    steps = ["Add each pair of BCD digits in binary (with the carry from the right); if the binary sum is "
             "greater than 1001 or produces a carry, add 0110 (Mano 1.7):"] + lines
    steps.append(f"Answer: {''.join(map(str, da))} + {''.join(map(str, db))} = {total} = ({digs})BCD")
    return {"answer": digs, "value": total, "columns": cols, "steps": steps, "text": "\n".join(steps)}


def binary_to_gray(bits):
    """g(n-1) = b(n-1); g(i) = b(i+1) XOR b(i). Table 1.6."""
    b = _bits(bits)
    g = b[0] + "".join(str(int(b[i - 1]) ^ int(b[i])) for i in range(1, len(b)))
    steps = [f"Gray: keep the MSB ({b[0]}), then each next bit = XOR of neighbouring binary bits:"]
    steps.append("   " + ", ".join([f"g{len(b) - 1} = {b[0]}"] + [f"{b[i - 1]}⊕{b[i]} = {g[i]}" for i in range(1, len(b))]))
    steps.append(f"Answer: binary {b} -> Gray {g}")
    return {"answer": g, "steps": steps, "text": "\n".join(steps)}


def gray_to_binary(bits):
    g = _bits(bits)
    b = g[0]
    for i in range(1, len(g)):
        b += str(int(b[-1]) ^ int(g[i]))
    steps = [f"Binary: keep the MSB ({g[0]}), then each next binary bit = previous BINARY bit XOR this Gray bit:"]
    steps.append("   " + ", ".join([f"b{len(g) - 1} = {g[0]}"] + [f"{b[i - 1]}⊕{g[i]} = {b[i]}" for i in range(1, len(g))]))
    steps.append(f"Answer: Gray {g} -> binary {b} = {int(b, 2)}")
    return {"answer": b, "steps": steps, "text": "\n".join(steps)}


def ascii7(ch):
    """7-bit ASCII code of a character (Table 1.7)."""
    o = ord(ch)
    if o > 127:
        raise ValueError(f"'{ch}' is not a 7-bit ASCII character")
    return format(o, "07b")


def parity_bit(bits7, parity="even"):
    ones = bits7.count("1")
    if parity == "even":
        return "1" if ones % 2 else "0"
    return "0" if ones % 2 else "1"


def ascii_parity(text, parity="even", codes=None):
    """8-bit ASCII with the parity bit in the MSB (Mano p. 26; lecturer's Quiz-3 notes method).
    codes: optional decimal codes given in the question (checked against Table 1.7)."""
    parity = parity.lower()
    if parity not in ("even", "odd"):
        raise ValueError("parity must be even or odd")
    codes = list(codes) if codes else [ord(c) for c in text]
    out, steps = [], []
    steps.append("1) decimal code -> 7-bit binary (repeated division, pad to 7 bits); "
                 f"2) count the 1's; 3) put the {parity}-parity bit in front (MSB) so the total number of 1's is {parity}.")
    for ch, code in zip(text, codes):
        b7 = format(code, "07b")
        p = parity_bit(b7, parity)
        ones = b7.count("1")
        out.append(p + b7)
        steps.append(f"   {ch} = {code:>3} = {b7}  ({ones} ones, {'odd' if ones % 2 else 'even'}) -> parity bit {p} -> {p}{b7}")
    steps.append(f"Answer ({parity} parity): " + "  ".join(out))
    return {"answer": out, "steps": steps, "text": "\n".join(steps)}


def ascii_decode(bits):
    """8-bit (parity + 7) or 7-bit pattern -> character and parity type."""
    b = _bits(bits)
    b7 = b[-7:]
    ch = chr(int(b7, 2))
    par = None
    if len(b) == 8:
        par = "even" if b.count("1") % 2 == 0 else "odd"
    return {"char": ch, "code": int(b7, 2), "parity": par}


def min_bits(k):
    """Minimum bits for a binary code of k distinct items: smallest m with 2^m >= k (= ceil(log2 k))."""
    k = int(k)
    if k < 1:
        raise ValueError("k must be >= 1")
    m = 0
    while (1 << m) < k:
        m += 1
    steps = [f"Need 2^m >= {k}: " + ", ".join(f"2^{i} = {1 << i}" for i in range(max(0, m - 1), m + 1))]
    steps.append(f"Answer: m = ⌈log2 {k}⌉ = {m} bits" + (f" ({(1 << m) - k} combinations unused)" if (1 << m) - k else ""))
    return {"answer": m, "steps": steps, "text": "\n".join(steps)}


def register_report(bits):
    """Quiz 2 / Mano 1.8: one register read as BCD, excess-3, unsigned, signed-magnitude, signed-1's, signed-2's
    (and ASCII + parity when 8 bits). Returns dict name -> {"answer": str|None, "steps": [...]}."""
    b = _bits(bits)
    out = {}
    for code in ("bcd", "excess3"):
        if len(b) % 4 == 0:
            d = code_decode(b, code)
            if d["answer"] is None:
                ans = f"not valid {CODE_NAMES[code]} (" + "; ".join(d["problems"]) + ")"
            else:
                ans = "".join(d["digits"])
            out[CODE_NAMES[code]] = {"answer": ans, "valid": d["answer"] is not None, "steps": d["steps"]}
    it = interpret(b)
    for rep in ("unsigned", "signed-2's-complement", "signed-magnitude", "signed-1's-complement"):
        r = it[rep]
        txt = r["text"]
        if rep != "unsigned" and r["value"] == 0 and b[0] == "1":
            txt = f"{MINUS}0"
        out[rep] = {"answer": txt, "value": r["value"], "steps": r["steps"]}
    if len(b) == 8:
        a = ascii_decode(b)
        out["ASCII"] = {"answer": repr(a["char"]), "steps": [f"low 7 bits {b[1:]} = {a['code']} = {a['char']!r}; "
                                                             f"MSB {b[0]} gives {a['parity']} parity"]}
    return out


def register_text(bits):
    rep = register_report(bits)
    lines = [f"Register {bits}:"]
    for k, v in rep.items():
        lines.append(f"  {k}: {v['answer']}")
        for s in v["steps"]:
            lines.append("      " + s)
    return "\n".join(lines)


# ---------------------------------------------------------------- generated questions

GEN_KINDS = {
    "conv": "base conversion (Mano 1.3-1.4), Quiz 1 style",
    "comp": "(r-1)'s and r's complements (Mano 1.5)",
    "sub": "subtraction with complements (Mano 1.5, Examples 1.5-1.8)",
    "signed": "a negative number in signed-magnitude / 1's / 2's complement (Mano 1.6)",
    "register": "8-bit register as BCD / unsigned / signed-2's / signed-magnitude (Quiz 2 Q1-4)",
    "regfill": "fill an 8-bit register with -(k)10 in signed-2's-complement (Quiz 2 Q5)",
    "ascii": "4-letter string in 8-bit ASCII, parity bit in the MSB, even and odd (Quiz 3 Q1-2)",
    "range": "ranges of unsigned / signed n-bit registers (Quiz 3 Q3-4)",
    "minbits": "minimum number of bits for a code of k items (Quiz 3 Q5)",
    "add4": "4-bit additions, signed-2's-complement and unsigned, with overflow (Quiz 4 Q1-4)",
    "bcd": "BCD encode / decode / BCD addition (Mano 1.7)",
    "gray": "binary <-> Gray code (Table 1.6)",
    "excess3": "excess-3 code and register readings (Table 1.5, old finals)",
}

TOPIC_OF = {"conv": "numbers", "comp": "numbers", "sub": "numbers", "signed": "signed", "register": "codes",
            "regfill": "signed", "ascii": "codes", "range": "signed", "minbits": "codes", "add4": "signed",
            "bcd": "codes", "gray": "codes", "excess3": "codes"}


def _part(pid, prompt, kind, answer, check=None, config=None, points=1, rubric=None):
    p = {"id": pid, "prompt": prompt, "points": points, "answer_kind": kind,
         "config": config or {}, "answer": answer}
    if check:
        p["check"] = check
    if rubric:
        p["rubric"] = rubric
    return p


def _question(kind, seed, prompt, parts, answer_md, qtype="numbers", difficulty=1, tags=None, figures=None,
              source="generated"):
    return {"id": f"gen:{kind}:{seed}", "topic": TOPIC_OF.get(kind, "numbers"), "type": qtype,
            "points": sum(p.get("points", 1) for p in parts), "difficulty": difficulty, "source": source,
            "tags": tags or [kind], "prompt": prompt, "figures": figures or [], "parts": parts,
            "answer": answer_md, "rubric": ["full credit: every part correct with work shown",
                                            "partial: correct method with an arithmetic slip"]}


def _num_part(pid, prompt, text, accept=None, normalize="number", label=None, points=1, extra=None):
    acc = [text] + [a for a in (accept or []) if a != text]
    chk = {"text_any": acc, "normalize": normalize}
    if extra:
        chk.update(extra)
    return _part(pid, prompt, "number", {"text": text}, chk, {"label": label or "", "unit": ""}, points)


WORDS4 = ["BITS", "BYTE", "GATE", "CODE", "WIRE", "BOOL", "MASK", "HALF", "FULL", "DATA", "LOGO", "NAND", "XNOR",
          "CHIP", "BUSY", "DUAL", "ZERO", "ONES", "SIGN", "TRUE", "FLIP", "EDGE", "CLKS"]
SETS = [("the four seasons: Fall, Winter, Spring, Summer", 4),
        ("the twelve months of the year: January, February, ... , December", 12),
        ("the seven days of the week", 7), ("the 26 letters of the English alphabet", 26),
        ("the ten decimal digits 0-9", 10), ("the 52 cards of a standard deck", 52),
        ("the 50 states of the USA", 50), ("the 24 hours of a day", 24), ("the 60 minutes of an hour", 60),
        ("the 8 planets of the solar system", 8), ("the 5 boroughs of New York City", 5),
        ("the 100 senators of the US Senate", 100), ("the 128 ASCII characters", 128),
        ("the 3 primary colours", 3), ("the 31 days of a month", 31)]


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
    """Model answer text (step by step) for a generated id 'gen:<kind>:<seed>'."""
    parts = gen_id.split(":")
    if len(parts) != 3 or parts[0] != "gen":
        raise ValueError(f"not a generated id: {gen_id}")
    q = generate(parts[1], int(parts[2]))
    return f"{q['id']}\n{q['prompt']}\n\n{q['answer']}"


def _gen_conv(rng, seed):
    mode = rng.choice(["d2b", "d2b", "d2o", "d2h", "b2d", "b2o", "b2h", "h2b", "o2b", "r2d", "h2d", "o2d"])
    if mode in ("d2b", "d2o", "d2h"):
        to = {"d2b": 2, "d2o": 8, "d2h": 16}[mode]
        ip = rng.randint(20, 255 if to == 2 else 999)
        denom = {2: 16, 8: 64, 16: 256}[to] if to != 2 else rng.choice([4, 8, 16])
        fr = Fraction(rng.randrange(1, denom), denom) if rng.random() < 0.7 else Fraction(0)
        num = dec_str(ip + fr)
        frm = 10
    elif mode == "r2d":
        frm, to = rng.choice([3, 4, 5, 6, 7]), 10
        num = int_to_base(rng.randint(30, 600), frm)
        if rng.random() < 0.5:
            num += "." + DIGITS[rng.randrange(1, frm)]
    elif mode in ("b2d", "b2o", "b2h"):
        frm, to = 2, {"b2d": 10, "b2o": 8, "b2h": 16}[mode]
        num = format(rng.randint(40, 4095), "b") + ("." + format(rng.randrange(1, 16), "04b").rstrip("0")
                                                    if rng.random() < 0.6 else "")
    elif mode == "h2b":
        frm, to = 16, 2
        num = format(rng.randint(0x100, 0xFFF), "X") + ("." + rng.choice(DIGITS[1:]) if rng.random() < 0.5 else "")
    elif mode == "o2b":
        frm, to = 8, 2
        num = format(rng.randint(64, 511), "o") + ("." + str(rng.randint(1, 7)) if rng.random() < 0.5 else "")
    elif mode == "h2d":
        frm, to = 16, 10
        num = format(rng.randint(0x20, 0xFFF), "X")
    else:
        frm, to = 8, 10
        num = format(rng.randint(64, 4095), "o")
    r = convert(num, frm, to)
    prompt = f"Convert {paren(num, frm)} to base {to}. Show your work."
    part = _num_part("a", prompt, r["answer"], normalize="base", label=f"{paren(num, frm)} =",
                     extra={"base": to})
    return _question("conv", seed, prompt, [part], "```\n" + r["text"] + "\n```", tags=["conversion", mode])


def _gen_comp(rng, seed):
    base = rng.choice([2, 2, 2, 10, 10, 8, 16])
    n = rng.choice([6, 7, 8]) if base == 2 else rng.choice([4, 5, 6])
    digits = "".join(DIGITS[rng.randrange(base)] for _ in range(n))
    if base == 2 and rng.random() < 0.4:
        digits = digits[:-2] + "00"
    if int(digits, base) == 0:
        digits = digits[:-1] + "1"
    r1 = complement(digits, base, "r-1")
    r2 = complement(digits, base, "r")
    n1, n2 = comp_name(base, "r-1"), comp_name(base, "r")
    prompt = f"Find the {n1} complement and the {n2} complement of the base-{base} number {digits}."
    parts = [_num_part("a", f"{n1} complement of {digits}", r1["answer"], normalize="bits", label=f"{n1} complement ="),
             _num_part("b", f"{n2} complement of {digits}", r2["answer"], normalize="bits", label=f"{n2} complement =")]
    return _question("comp", seed, prompt, parts, "```\n" + r1["text"] + "\n\n" + r2["text"] + "\n```",
                     tags=["complement", f"base{base}"])


def _gen_sub(rng, seed):
    base = rng.choice([2, 2, 10])
    kind = rng.choice(["r", "r", "r-1"])
    n = 7 if base == 2 else 5
    x, y = rng.randrange(base ** (n - 1), base ** n), rng.randrange(base ** (n - 2), base ** n)
    if x == y:
        y -= 1
    M = int_to_base(x, base).rjust(n, "0")
    N = int_to_base(y, base)
    r = subtract_with_complement(M, N, base, kind)
    name = comp_name(base, kind)
    prompt = f"Using {name} complement, perform the subtraction {M} − {N} (base {base}). Show the end carry handling."
    ans = r["answer"]
    acc = [ans, ans.lstrip("-").lstrip("0") and ("-" if ans.startswith("-") else "") + (ans.lstrip("-").lstrip("0") or "0")]
    part = _num_part("a", prompt, ans, accept=acc, normalize="base", label=f"{M} − {N} =", extra={"base": base})
    return _question("sub", seed, prompt, [part], "```\n" + r["text"] + "\n```", tags=["subtraction", name])


def _gen_signed(rng, seed):
    n = 8
    v = -rng.randint(2, 127)
    prompt = (f"Represent {MINUS}{-v} with {n} bits in (a) signed-magnitude, (b) signed-1's-complement and "
              f"(c) signed-2's-complement representation.")
    parts, lines = [], []
    for pid, rep in zip("abc", ("sm", "1s", "2s")):
        e = encode_signed(v, n, rep)
        name = _rep(rep)
        parts.append(_part(pid, f"{name}", "bits", {"registers": [e["bits"]]}, {"registers": [e["bits"]]},
                           {"registers": [{"label": name, "width": n}], "labels": True}))
        lines.append(f"{name}: {e['bits']}\n   " + "\n   ".join(e["steps"]))
    return _question("signed", seed, prompt, parts, "```\n" + "\n".join(lines) + "\n```", tags=["signed"])


BCD_INVALID_WORDS = ["invalid", "not valid", "isn't valid", "is not valid", "not a valid", "not bcd", "undefined",
                     "meaningless", "no meaning", "not possible", "cannot", "can't", "n/a", "none", "error",
                     "not a bcd", "not representable", "impossible"]


def _gen_register(rng, seed):
    if rng.random() < 0.5:
        hi = rng.choice([10, 11, 12, 13, 14, 15])
        lo = rng.randrange(16)
    else:
        hi, lo = rng.randrange(10), rng.randrange(10)
        if rng.random() < 0.5:
            hi = rng.choice([8, 9])
    bits = format(hi, "04b") + format(lo, "04b")
    rep = register_report(bits)
    prompt = (f"The state of an 8-bit register is {bits}\nWhat is its content if it represents...")
    parts = []
    bcd = rep["BCD"]
    if bcd["valid"]:
        parts.append(_num_part("a", "Two decimal digits in BCD?", bcd["answer"], accept=[bcd["answer"].lstrip("0") or "0"]))
    else:
        parts.append(_part("a", "Two decimal digits in BCD?", "text", {"text": "Not valid BCD: " + bcd["answer"][len("not valid BCD ("):-1]},
                           {"text_any": BCD_INVALID_WORDS, "normalize": "keywords"}, {"lines": 2}))
    parts.append(_num_part("b", "An unsigned binary number?", rep["unsigned"]["answer"]))
    parts.append(_num_part("c", "A signed-2's-complement binary number?", rep["signed-2's-complement"]["answer"]))
    sm = rep["signed-magnitude"]["answer"]
    parts.append(_num_part("d", "A signed-magnitude binary number?", sm, accept=["0", "-0"] if sm.endswith("0") and len(sm) <= 2 else None))
    ans = ["```", f"Register {bits}"]
    labels = [("a) BCD", "BCD"), ("b) unsigned", "unsigned"), ("c) signed-2's-complement", "signed-2's-complement"),
              ("d) signed-magnitude", "signed-magnitude")]
    for lab, key in labels:
        ans.append(f"{lab}: {rep[key]['answer']}")
        ans += ["     " + s for s in rep[key]["steps"]]
    ans.append("```")
    return _question("register", seed, prompt, parts, "\n".join(ans), qtype="numbers", tags=["register", "bcd", "signed"],
                     figures=[{"kind": "register", "registers": [{"label": "", "bits": bits}], "show_index": False}])


def _gen_regfill(rng, seed):
    k = rng.randint(17, 127)
    e = encode_signed(-k, 8, "2s")
    prompt = (f"Suppose an 8-bit register is being used to represent a signed 2's complement binary number. "
              f"Fill in the register below such that the contents equal {MINUS}({k})₁₀.")
    part = _part("a", prompt, "bits", {"registers": [e["bits"]]}, {"registers": [e["bits"]]},
                 {"registers": [{"label": "", "width": 8}], "labels": False}, points=2)
    return _question("regfill", seed, prompt, [part], "```\n" + "\n".join(e["steps"]) + f"\nAnswer: {e['bits']}\n```",
                     tags=["signed", "2s"])


def _gen_ascii(rng, seed):
    word = rng.choice(WORDS4)
    codes = [ord(c) for c in word]
    given = "; ".join(f"{c}={o}" for c, o in zip(word, codes)) + ";"
    prompt = (f"Suppose we want to use four 8-bit registers to store the string: **{word}**\n"
              f"Write the string using an 8-bit ASCII code with the MSB as the parity bit.\n{given}")
    parts, ans = [], []
    for pid, par in (("a", "even"), ("b", "odd")):
        r = ascii_parity(word, par, codes)
        cfg = {"registers": [{"label": c, "width": 8} for c in word], "labels": True}
        parts.append(_part(pid, f"Using {par} parity:", "bits", {"registers": r["answer"]},
                           {"registers": r["answer"]}, cfg, points=2))
        ans.append(r["text"])
    return _question("ascii", seed, prompt, parts, "```\n" + "\n\n".join(ans) + "\n```", qtype="numbers",
                     tags=["ascii", "parity"])


def _gen_range(rng, seed):
    nu = rng.choice([8, 16, 32, 64])
    ns = rng.choice([8, 16, 32, 64])
    ru, rs = range_text(nu, False), range_text(ns, True)
    prompt = "Register ranges."
    parts = [_part("a", f"What range of **unsigned** values can be represented using a {nu}-bit register?", "text",
                   {"text": f"{ru['power']} = {ru['answer']}"},
                   {"text_any": ru["accept"], "normalize": "range"}, {"lines": 1}),
             _part("b", f"What range of **signed** values can be represented using a {ns}-bit register?", "text",
                   {"text": f"{rs['power']} = {rs['answer']}"},
                   {"text_any": rs["accept"], "normalize": "range"}, {"lines": 1})]
    return _question("range", seed, prompt, parts, "```\n" + ru["text"] + "\n" + rs["text"] + "\n```",
                     tags=["range"])


def _gen_minbits(rng, seed):
    what, k = rng.choice(SETS)
    r = min_bits(k)
    prompt = f"What is the minimum number of bits for a binary code representing {what}?"
    part = _num_part("a", prompt, str(r["answer"]), accept=[f"{r['answer']} bits"])
    return _question("minbits", seed, prompt, [part], "```\n" + r["text"] + "\n```", tags=["codes", "minbits"])


def _signed_tok(v):
    return f"(+{v})" if v >= 0 else f"({MINUS}{-v})"


def _gen_add4(rng, seed):
    # Quiz 4 pattern: signed without overflow, signed with overflow, unsigned with overflow, unsigned without
    items = []
    while True:
        a, b = rng.randint(-8, 7), rng.randint(-8, 7)
        if (a < 0) != (b < 0) and a and b:
            items.append(("s", a, b))
            break
    while True:
        a, b = rng.randint(-8, 7), rng.randint(-8, 7)
        if not -8 <= a + b <= 7:
            items.append(("s", a, b))
            break
    while True:
        a, b = rng.randint(1, 15), rng.randint(1, 15)
        if a + b > 15 and (a > 7 or b > 7):
            items.append(("u", a, b))
            break
    while True:
        a, b = rng.randint(1, 15), rng.randint(1, 15)
        if a + b <= 15:
            items.append(("u", a, b))
            break
    prompt = ("For all problems, assume you can only use 4-bit registers. Given values are in base 10. "
              "Write your answers as binary numbers. For signed numbers, use signed-2's-complement representation.")
    parts, ans = [], []
    for i, (mode, a, b) in enumerate(items, 1):
        if mode == "s":
            label = f"{_signed_tok(a)} + {_signed_tok(b)} ="
            r = add(a, b, 4, signed=True)
        else:
            label = f"{a} + {b} ="
            r = add(str(a), str(b), 4, signed=None)
        parts.append(_num_part(f"{i}a", f"{i}. {label}", r["sum"], normalize="bits", label=label,
                               extra={"width": 4}))
        parts.append(_part(f"{i}b", f"{i}. Overflow? Yes/No", "choice", {"choice": "Yes" if r["overflow"] else "No"},
                           {"choice": "Yes" if r["overflow"] else "No"}, {"options": ["Yes", "No"], "label": "Overflow?"}))
        ans.append(f"{i}. {label}\n" + "\n".join("   " + s for s in r["steps"]))
    return _question("add4", seed, prompt, parts, "```\n" + "\n\n".join(ans) + "\n```", tags=["2s", "overflow"])


def _gen_bcd(rng, seed):
    n1 = rng.randint(10, 999)
    a, b = rng.randint(100, 899), rng.randint(100, 899)
    hi, lo = rng.randrange(10), rng.randrange(10)
    bits = format(hi, "04b") + format(lo, "04b") + format(rng.randrange(10), "04b")
    e = code_encode(n1, "bcd")
    s = bcd_add(a, b)
    d = code_decode(bits, "bcd")
    prompt = "BCD (binary-coded decimal), Mano 1.7."
    parts = [_num_part("a", f"Write ({n1})₁₀ in BCD.", e["answer"], normalize="bits", label=f"({n1})₁₀ ="),
             _num_part("b", f"Add {a} + {b} in BCD (show the binary sums and the +6 corrections). Give the BCD sum.",
                       s["answer"], normalize="bits", label="BCD sum ="),
             _num_part("c", f"What decimal number does the BCD pattern {' '.join(d['groups'])} represent?",
                       "".join(d["digits"]), accept=[d["answer"]])]
    return _question("bcd", seed, prompt, parts,
                     "```\n" + e["text"] + "\n\n" + s["text"] + "\n\n" + d["text"] + "\n```", tags=["bcd"])


def _gen_gray(rng, seed):
    n = rng.choice([4, 5, 6])
    b = format(rng.randrange(1, 1 << n), f"0{n}b")
    g = format(rng.randrange(1, 1 << n), f"0{n}b")
    r1, r2 = binary_to_gray(b), gray_to_binary(g)
    prompt = "Gray code (Table 1.6)."
    parts = [_num_part("a", f"Convert the binary number {b} to Gray code.", r1["answer"], normalize="bits", label="Gray ="),
             _num_part("b", f"The Gray code word {g} stands for which binary number?", r2["answer"], normalize="bits",
                       label="binary =")]
    return _question("gray", seed, prompt, parts, "```\n" + r1["text"] + "\n\n" + r2["text"] + "\n```", tags=["gray"])


def _gen_excess3(rng, seed):
    n1 = rng.randint(10, 999)
    hi, lo = rng.randrange(16), rng.randrange(16)
    bits = format(hi, "04b") + format(lo, "04b")
    e = code_encode(n1, "excess3")
    rep = register_report(bits)
    prompt = f"Excess-3 code (Table 1.5). Consider an 8-bit register containing the bit sequence {bits}."
    parts = [_num_part("a", f"Write ({n1})₁₀ in excess-3 code.", e["answer"], normalize="bits", label=f"({n1})₁₀ =")]
    for pid, key, q in (("b", "BCD", "What decimal number does the register represent in BCD?"),
                        ("c", "excess-3", "What decimal number does the register represent in excess-3 code?")):
        r = rep[key]
        if r["valid"]:
            parts.append(_num_part(pid, q, r["answer"], accept=[r["answer"].lstrip("0") or "0"]))
        else:
            parts.append(_part(pid, q, "text", {"text": r["answer"]}, {"text_any": BCD_INVALID_WORDS,
                                                                       "normalize": "keywords"}, {"lines": 2}))
    for pid, key in (("d", "signed-magnitude"), ("e", "signed-1's-complement"), ("f", "signed-2's-complement")):
        parts.append(_num_part(pid, f"What decimal number does it represent as a {key} binary number?",
                               rep[key]["answer"]))
    ans = [e["text"], ""] + [f"{k}: {rep[k]['answer']}\n   " + "\n   ".join(rep[k]["steps"])
                             for k in ("BCD", "excess-3", "signed-magnitude", "signed-1's-complement",
                                       "signed-2's-complement")]
    return _question("excess3", seed, prompt, parts, "```\n" + "\n".join(ans) + "\n```", tags=["excess3", "register"],
                     difficulty=2, source="generated")


# ---------------------------------------------------------------- CLI

def _print(x):
    print(x["text"] if isinstance(x, dict) and "text" in x else x)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="numsys.py", description=CLI_HELP,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd")
    p = sp.add_parser("conv"); p.add_argument("number"); p.add_argument("--from", dest="frm", type=int, default=10)
    p.add_argument("--to", type=int, default=2); p.add_argument("--max-frac", type=int, default=8)
    p = sp.add_parser("comp"); p.add_argument("number"); p.add_argument("--base", type=int, default=2)
    p.add_argument("--kind", default="both"); p.add_argument("--digits", type=int)
    p = sp.add_parser("sub"); p.add_argument("m"); p.add_argument("n"); p.add_argument("--base", type=int, default=2)
    p.add_argument("--kind", default="r")
    p = sp.add_parser("signed"); p.add_argument("bits")
    p = sp.add_parser("encode"); p.add_argument("value"); p.add_argument("--bits", type=int, default=8)
    p.add_argument("--rep", default="all")
    p = sp.add_parser("add"); p.add_argument("a"); p.add_argument("b"); p.add_argument("--bits", type=int, default=4)
    p.add_argument("--sub", action="store_true"); g = p.add_mutually_exclusive_group()
    g.add_argument("--signed", dest="signed", action="store_const", const=True)
    g.add_argument("--unsigned", dest="signed", action="store_const", const=False)
    p = sp.add_parser("range"); p.add_argument("n", type=int); g = p.add_mutually_exclusive_group()
    g.add_argument("--signed", dest="which", action="store_const", const="signed")
    g.add_argument("--unsigned", dest="which", action="store_const", const="unsigned")
    p = sp.add_parser("register"); p.add_argument("bits")
    p = sp.add_parser("bcd"); p.add_argument("value"); g = p.add_mutually_exclusive_group()
    g.add_argument("--encode", dest="mode", action="store_const", const="encode")
    g.add_argument("--decode", dest="mode", action="store_const", const="decode")
    p = sp.add_parser("bcdadd"); p.add_argument("a"); p.add_argument("b")
    for c in ("excess3", "2421", "84-2-1"):
        p = sp.add_parser(c); p.add_argument("value")
    p = sp.add_parser("gray"); p.add_argument("bits"); p.add_argument("--to-binary", action="store_true")
    p = sp.add_parser("ascii"); p.add_argument("text"); p.add_argument("--parity", default="even")
    p.add_argument("--codes")
    p = sp.add_parser("minbits"); p.add_argument("k", type=int)
    p = sp.add_parser("gen"); p.add_argument("kind"); p.add_argument("--seed", type=int); p.add_argument("--json", action="store_true")
    p = sp.add_parser("solve"); p.add_argument("gen_id")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "conv":
            _print(convert(a.number, a.frm, a.to, a.max_frac))
        elif a.cmd == "comp":
            kinds = ["r-1", "r"] if a.kind == "both" else [a.kind]
            for k in kinds:
                _print(complement(a.number, a.base, k, a.digits))
                print()
        elif a.cmd == "sub":
            _print(subtract_with_complement(a.m, a.n, a.base, a.kind))
        elif a.cmd == "signed":
            for k, v in interpret(a.bits).items():
                print(f"{k}: {v['text']}")
                for s in v["steps"]:
                    print("    " + s)
        elif a.cmd == "encode":
            reps = ["sm", "1s", "2s"] if a.rep == "all" else [a.rep]
            for r in reps:
                try:
                    e = encode_signed(int(a.value.replace(MINUS, "-")), a.bits, r)
                    print(f"{_rep(r)}: {e['bits']}")
                    for s in e["steps"]:
                        print("    " + s)
                except ValueError as ex:
                    print(f"{_rep(r)}: {ex}")
        elif a.cmd == "add":
            _print(add(a.a, a.b, a.bits, a.signed, a.sub))
        elif a.cmd == "range":
            if a.which in (None, "unsigned"):
                print(range_text(a.n, False)["text"])
            if a.which in (None, "signed"):
                print(range_text(a.n, True)["text"])
        elif a.cmd == "register":
            print(register_text(a.bits))
        elif a.cmd == "bcd":
            v = a.value.replace(" ", "")
            looks_bits = set(v) <= {"0", "1"} and len(v) >= 4 and len(v) % 4 == 0
            if a.mode == "decode" or (a.mode is None and looks_bits):
                _print(code_decode(v, "bcd"))
            else:
                _print(code_encode(v, "bcd"))
        elif a.cmd == "bcdadd":
            _print(bcd_add(a.a, a.b))
        elif a.cmd in ("excess3", "2421", "84-2-1"):
            v = a.value.replace(" ", "")
            if set(v) <= {"0", "1"} and len(v) % 4 == 0 and len(v) >= 4:
                _print(code_decode(v, a.cmd))
            else:
                _print(code_encode(v, a.cmd))
        elif a.cmd == "gray":
            _print(gray_to_binary(a.bits) if a.to_binary else binary_to_gray(a.bits))
        elif a.cmd == "ascii":
            codes = [int(x) for x in a.codes.split(",")] if a.codes else None
            _print(ascii_parity(a.text, a.parity, codes))
        elif a.cmd == "minbits":
            _print(min_bits(a.k))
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
