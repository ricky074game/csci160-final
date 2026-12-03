// node tools/board/test/sim.test.js   - unit tests for sim.js against hand-computed truth tables
'use strict';
var path = require('path');
var S = require(path.join(__dirname, '..', 'sim.js'));
var failures = 0, passes = 0;
function eq(a, b, msg) {
  var A = JSON.stringify(a), B = JSON.stringify(b);
  if (A !== B) { failures++; console.log('FAIL ' + msg + '\n   got      ' + A + '\n   expected ' + B); } else passes++;
}
function ok(c, msg) { if (!c) { failures++; console.log('FAIL ' + msg); } else passes++; }
function IN(n) { return { id: n, type: 'IN', name: n }; }
function OUT(n) { return { id: n, type: 'OUT', name: n }; }
function W(a, b) { return { from: a, to: b }; }
function col(tt, name) { var k = tt.outputs.indexOf(name); return tt.rows.map(function (r) { return r[k]; }).join(''); }

// ---- half adder from gates
var ha = { components: [IN('x'), IN('y'), { id: 'g1', type: 'XOR' }, { id: 'g2', type: 'AND' }, OUT('S'), OUT('C')],
  wires: [W('x.out', 'g1.in0'), W('y.out', 'g1.in1'), W('x.out', 'g2.in0'), W('y.out', 'g2.in1'), W('g1.out', 'S.in'), W('g2.out', 'C.in')] };
var t = S.truthTable(ha);
eq(t.inputs, ['x', 'y'], 'HA inputs');
eq(col(t, 'S'), '0110', 'HA sum'); eq(col(t, 'C'), '0001', 'HA carry');
eq(S.check(ha), [], 'HA no issues');

// ---- HA block
var hab = { components: [IN('a'), IN('b'), { id: 'h', type: 'HA' }, OUT('S'), OUT('C')],
  wires: [W('a.out', 'h.a'), W('b.out', 'h.b'), W('h.s', 'S.in'), W('h.c', 'C.in')] };
t = S.truthTable(hab); eq(col(t, 'S') + col(t, 'C'), '0110' + '0001', 'HA block');

// ---- full adder from two half adders (gates) and an OR
var fa = { components: [IN('x'), IN('y'), IN('z'),
  { id: 'x1', type: 'XOR' }, { id: 'a1', type: 'AND' }, { id: 'x2', type: 'XOR' }, { id: 'a2', type: 'AND' }, { id: 'o', type: 'OR' }, OUT('S'), OUT('C')],
  wires: [W('x.out', 'x1.in0'), W('y.out', 'x1.in1'), W('x.out', 'a1.in0'), W('y.out', 'a1.in1'),
    W('x1.out', 'x2.in0'), W('z.out', 'x2.in1'), W('x1.out', 'a2.in0'), W('z.out', 'a2.in1'),
    W('a1.out', 'o.in0'), W('a2.out', 'o.in1'), W('x2.out', 'S.in'), W('o.out', 'C.in')] };
t = S.truthTable(fa);
eq(col(t, 'S'), '01101001', 'FA sum (Mano Table 4.4)'); eq(col(t, 'C'), '00010111', 'FA carry');
// FA block, 3-input XOR, majority
var fab = { components: [IN('x'), IN('y'), IN('z'), { id: 'f', type: 'FA' }, OUT('S'), OUT('C')],
  wires: [W('x.out', 'f.a'), W('y.out', 'f.b'), W('z.out', 'f.cin'), W('f.s', 'S.in'), W('f.cout', 'C.in')] };
t = S.truthTable(fab); eq(col(t, 'S') + '|' + col(t, 'C'), '01101001|00010111', 'FA block');
var x3 = { components: [IN('x'), IN('y'), IN('z'), { id: 'g', type: 'XOR', n: 3 }, OUT('F')],
  wires: [W('x.out', 'g.in0'), W('y.out', 'g.in1'), W('z.out', 'g.in2'), W('g.out', 'F.in')] };
eq(col(S.truthTable(x3), 'F'), '01101001', '3-input XOR');

// ---- every gate type, 2 inputs
var gt = { AND: '0001', OR: '0111', NAND: '1110', NOR: '1000', XOR: '0110', XNOR: '1001' };
Object.keys(gt).forEach(function (g) {
  var n = { components: [IN('a'), IN('b'), { id: 'g', type: g }, OUT('F')], wires: [W('a.out', 'g.in0'), W('b.out', 'g.in1'), W('g.out', 'F.in')] };
  eq(col(S.truthTable(n), 'F'), gt[g], g);
});
// negated input bubble (Mano P4.16 style)
var ng = { components: [IN('a'), IN('b'), { id: 'g', type: 'AND', neg: [1] }, OUT('F')], wires: [W('a.out', 'g.in0'), W('b.out', 'g.in1'), W('g.out', 'F.in')] };
eq(col(S.truthTable(ng), 'F'), '0010', 'AND with inverted input 1');

var inv = { components: [IN('a'), IN('b'), { id: 'g', type: 'AND', invert: [0] }, OUT('F')], wires: [W('a.out', 'g.in0'), W('b.out', 'g.in1'), W('g.out', 'F.in')] };
eq(col(S.truthTable(inv), 'F'), '0100', 'AND with invert:[0] bubble');
// repeated IN components with one name are one signal
var rep = { components: [{ id: 'A1', type: 'IN', name: 'A' }, { id: 'B1', type: 'IN', name: 'B' }, { id: 'A2', type: 'IN', name: 'A' }, { id: 'g', type: 'AND' }, { id: 'h', type: 'OR' }, OUT('F'), OUT('G')],
  wires: [W('A1.out', 'g.in0'), W('B1.out', 'g.in1'), W('A2.out', 'h.in0'), W('B1.out', 'h.in1'), W('g.out', 'F.in'), W('h.out', 'G.in')] };
t = S.truthTable(rep); eq(t.inputs, ['A', 'B'], 'repeated IN names -> one input'); eq(col(t, 'F') + col(t, 'G'), '0001' + '0111', 'repeated IN values');
eq(S.check(rep), [], 'repeated IN names allowed');

// ---- quiz 5: (z(x+y)')^x
var q5 = { components: [IN('x'), IN('y'), IN('z'), { id: 'o', type: 'OR' }, { id: 'n', type: 'NOT' }, { id: 'a', type: 'AND' }, { id: 'e', type: 'XOR' }, OUT('F')],
  wires: [W('x.out', 'o.in0'), W('y.out', 'o.in1'), W('o.out', 'n.in'), W('z.out', 'a.in0'), W('n.out', 'a.in1'), W('a.out', 'e.in0'), W('x.out', 'e.in1'), W('e.out', 'F.in')] };
eq(col(S.truthTable(q5), 'F'), S.exprTable("(z(x+y)')^x", ['x', 'y', 'z']).join(''), 'quiz5 circuit = expression');
eq(S.exprTable("(z(x+y)')⊕x", ['x', 'y', 'z']).join(''), '01001111', 'quiz5 expression by hand');

// ---- 4x1 MUX: Y = I[s1 s0]
var mux = { components: [IN('s1'), IN('s0'), IN('i0'), IN('i1'), IN('i2'), IN('i3'), { id: 'm', type: 'MUX', size: 4 }, OUT('Y')],
  wires: [W('s1.out', 'm.s1'), W('s0.out', 'm.s0'), W('i0.out', 'm.i0'), W('i1.out', 'm.i1'), W('i2.out', 'm.i2'), W('i3.out', 'm.i3'), W('m.y', 'Y.in')] };
t = S.truthTable(mux);
var exp = '';
for (var m = 0; m < 64; m++) { var sel = m >> 4, data = m & 15; exp += (data >> (3 - sel)) & 1; }
eq(col(t, 'Y'), exp, '4x1 MUX');
// MUX with enable (active high)
var muxe = JSON.parse(JSON.stringify(mux)); muxe.components.splice(0, 0, IN('E')); muxe.components[7].en = true; muxe.wires.push(W('E.out', 'm.en'));
t = S.truthTable(muxe); var ye = col(t, 'Y');
eq(ye.slice(0, 64), new Array(65).join('0'), 'MUX disabled -> 0'); eq(ye.slice(64), exp, 'MUX enabled');
// MUX function implementation (Mano 4.11): F(x,y,z) = Σ(1,2,6,7) with 4x1 MUX, data z, z', 0, 1
var muxf = { components: [IN('x'), IN('y'), IN('z'), { id: 'nz', type: 'NOT' }, { id: 'c0', type: 'CONST', value: 0 }, { id: 'c1', type: 'CONST', value: 1 }, { id: 'm', type: 'MUX', size: 4 }, OUT('F')],
  wires: [W('x.out', 'm.s1'), W('y.out', 'm.s0'), W('z.out', 'm.i0'), W('z.out', 'nz.in'), W('nz.out', 'm.i1'), W('c0.out', 'm.i2'), W('c1.out', 'm.i3'), W('m.y', 'F.in')] };
eq(col(S.truthTable(muxf), 'F'), '01100011', 'MUX implements Σ(1,2,6,7)');

// ---- 2x4 decoder with enable
['none', 'high', 'low'].forEach(function (mode) {
  var dec = { components: [IN('E'), IN('A'), IN('B'), { id: 'd', type: 'DEC', n: 2, enable: mode }, OUT('D0'), OUT('D1'), OUT('D2'), OUT('D3')],
    wires: [W('A.out', 'd.a1'), W('B.out', 'd.a0'), W('d.d0', 'D0.in'), W('d.d1', 'D1.in'), W('d.d2', 'D2.in'), W('d.d3', 'D3.in')] };
  if (mode !== 'none') dec.wires.push(W('E.out', 'd.en'));
  var tt = S.truthTable(dec), got = tt.rows.map(function (r) { return r.join(''); }).join(' ');
  var on = '1000 0100 0010 0001', off = '0000 0000 0000 0000';
  var expd = mode === 'none' ? on + ' ' + on : mode === 'high' ? off + ' ' + on : on + ' ' + off;
  eq(got, expd, '2x4 decoder enable=' + mode);
});
// 3x8 decoder
var d3 = { components: [IN('x'), IN('y'), IN('z'), { id: 'd', type: 'DEC', n: 3 }, OUT('F')], wires: [W('x.out', 'd.a2'), W('y.out', 'd.a1'), W('z.out', 'd.a0'), W('d.d5', 'F.in')] };
eq(col(S.truthTable(d3), 'F'), '00000100', '3x8 decoder d5');

// ---- 4-input priority encoder (Mano Table 4.8; D3 highest)
var enc = { components: [IN('D0'), IN('D1'), IN('D2'), IN('D3'), { id: 'e', type: 'ENC', n: 4 }, OUT('x'), OUT('y'), OUT('V')],
  wires: [W('D0.out', 'e.d0'), W('D1.out', 'e.d1'), W('D2.out', 'e.d2'), W('D3.out', 'e.d3'), W('e.x', 'x.in'), W('e.y', 'y.in'), W('e.v', 'V.in')] };
t = S.truthTable(enc);
var bad = 0;
t.ins.forEach(function (row, i) {
  var d = row.map(Number), hi = d[3] ? 3 : d[2] ? 2 : d[1] ? 1 : d[0] ? 0 : -1;
  var e2 = hi < 0 ? '000' : '' + (hi >> 1) + (hi & 1) + '1';
  if (t.rows[i].join('') !== e2) { bad++; console.log('  enc row', row.join(''), t.rows[i].join(''), 'want', e2); }
});
eq(bad, 0, 'priority encoder rows');
eq(t.rows[1].join(''), '111', 'enc D3=1 only -> 11 1 (row 0001 = D0..D3 order)');

// ---- tri-state bus: two TRIs on one line
var bus = { components: [IN('A'), IN('B'), IN('S'), { id: 'n', type: 'NOT' }, { id: 't1', type: 'TRI' }, { id: 't2', type: 'TRI' }, OUT('Y')],
  wires: [W('S.out', 'n.in'), W('A.out', 't1.in'), W('n.out', 't1.en'), W('B.out', 't2.in'), W('S.out', 't2.en'), W('t1.out', 'Y.in'), W('t2.out', 'Y.in')] };
t = S.truthTable(bus, { inputs: ['S', 'A', 'B'] });
eq(col(t, 'Y'), '00110101', 'tri-state 2:1 bus (S=0 -> A, S=1 -> B)');
eq(t.errors, [], 'tri bus no conflicts');
eq(S.check(bus).filter(function (i) { return i.level === 'error'; }), [], 'tri bus check clean');
// conflict: both enabled
var bus2 = JSON.parse(JSON.stringify(bus)); bus2.wires[2] = W('S.out', 't1.en');
t = S.truthTable(bus2, { inputs: ['S', 'A', 'B'] });
ok(t.errors.some(function (e) { return /conflict/.test(e.msg); }), 'tri conflict reported');
eq(col(t, 'Y').slice(4), '0XX1', 'tri conflict values');
// all disabled -> Z
var r = S.evaluate({ components: [IN('A'), { id: 't', type: 'TRI', active: 'low' }, IN('E'), OUT('Y')], wires: [W('A.out', 't.in'), W('E.out', 't.en'), W('t.out', 'Y.in')] }, { A: 1, E: 1 });
eq(r.outputs.Y, 'Z', 'active-low TRI disabled -> Z');
r = S.evaluate({ components: [IN('A'), { id: 't', type: 'TRI', active: 'low' }, IN('E'), OUT('Y')], wires: [W('A.out', 't.in'), W('E.out', 't.en'), W('t.out', 'Y.in')] }, { A: 1, E: 0 });
eq(r.outputs.Y, 1, 'active-low TRI enabled');

// ---- ADD4
var add = { components: [{ id: 'u', type: 'ADD4' }], wires: [] };
['a', 'b'].forEach(function (p) { for (var i = 0; i < 4; i++) { add.components.push(IN(p.toUpperCase() + i)); add.wires.push(W(p.toUpperCase() + i + '.out', 'u.' + p + i)); } });
add.components.push(IN('C0')); add.wires.push(W('C0.out', 'u.cin'));
for (var i2 = 0; i2 < 4; i2++) { add.components.push(OUT('S' + i2)); add.wires.push(W('u.s' + i2, 'S' + i2 + '.in')); }
add.components.push(OUT('C4')); add.wires.push(W('u.cout', 'C4.in'));
// 1101 + 1011 = 11000
r = S.evaluate(add, { A0: 1, A1: 0, A2: 1, A3: 1, B0: 1, B1: 1, B2: 0, B3: 1, C0: 0 });
eq([r.outputs.C4, r.outputs.S3, r.outputs.S2, r.outputs.S1, r.outputs.S0].join(''), '11000', 'ADD4 1101+1011');

// ---- floating input + loop detection
var fl = { components: [IN('a'), { id: 'g', type: 'AND' }, OUT('F')], wires: [W('a.out', 'g.in0'), W('g.out', 'F.in')] };
ok(S.check(fl).some(function (i) { return /floating input g.in1/.test(i.msg); }), 'floating detected');
eq(col(S.truthTable(fl), 'F'), '0X', 'floating input -> X when other is 1');
var lp = { components: [IN('a'), { id: 'g', type: 'NOR' }, { id: 'h', type: 'NOT' }, OUT('F')], wires: [W('a.out', 'g.in0'), W('h.out', 'g.in1'), W('g.out', 'h.in'), W('g.out', 'F.in')] };
ok(S.check(lp).some(function (i) { return /loop/.test(i.msg); }), 'loop detected');

// ---- flip-flops (clock stepping)
var tff = { components: [IN('clk'), { id: 'c1', type: 'CONST', value: 1 }, { id: 'f', type: 'TFF' }, OUT('Q')],
  wires: [W('c1.out', 'f.t'), W('clk.out', 'f.clk'), W('f.q', 'Q.in')] };
var st = null, seq = '';
for (var k = 0; k < 4; k++) {
  r = S.evaluate(tff, { clk: 0 }, st); st = r.state;
  r = S.evaluate(tff, { clk: 1 }, st); st = r.state; seq += r.outputs.Q;
}
eq(seq, '1010', 'T flip-flop toggles on rising edges');
var dff = { components: [IN('D'), IN('clk'), { id: 'f', type: 'DFF', edge: 'neg' }, OUT('Q')], wires: [W('D.out', 'f.d'), W('clk.out', 'f.clk'), W('f.q', 'Q.in')] };
st = S.evaluate(dff, { D: 1, clk: 1 }).state;
r = S.evaluate(dff, { D: 1, clk: 1 }, st); eq(r.outputs.Q, 0, 'DFF holds without edge');
r = S.evaluate(dff, { D: 1, clk: 0 }, r.state); eq(r.outputs.Q, 1, 'DFF neg edge captures D');
var jk = { components: [IN('J'), IN('K'), IN('clk'), { id: 'f', type: 'JKFF' }, OUT('Q')], wires: [W('J.out', 'f.j'), W('K.out', 'f.k'), W('clk.out', 'f.clk'), W('f.q', 'Q.in')] };
st = null; seq = '';
[[1, 0], [0, 0], [1, 1], [1, 1], [0, 1]].forEach(function (jkv) {
  r = S.evaluate(jk, { J: jkv[0], K: jkv[1], clk: 0 }, st); r = S.evaluate(jk, { J: jkv[0], K: jkv[1], clk: 1 }, r.state); st = r.state; seq += r.outputs.Q;
});
eq(seq, '11010', 'JK set, hold, toggle, toggle, reset');
// SR latch from NOR gates (feedback through gates) and the block
var srl = { components: [IN('S'), IN('R'), { id: 'l', type: 'SRLATCH' }, OUT('Q')], wires: [W('S.out', 'l.s'), W('R.out', 'l.r'), W('l.q', 'Q.in')] };
r = S.evaluate(srl, { S: 1, R: 0 }); r = S.evaluate(srl, { S: 0, R: 0 }, r.state); eq(r.outputs.Q, 1, 'SR latch holds 1');
r = S.evaluate(srl, { S: 0, R: 1 }, r.state); eq(r.outputs.Q, 0, 'SR latch reset');

// ---- expressions
eq(S.exprTable("x'z + x'y", ['x', 'y', 'z']).join(''), '01110000', "x'z+x'y");
eq(S.exprTable('xy+xz+yz', ['x', 'y', 'z']).join(''), '00010111', 'majority');
eq(S.exprTable('A ⊕ B ⊕ C', ['A', 'B', 'C']).join(''), '01101001', 'xor chain');
eq(S.exprTable('F = (x+y)(x′+z)', ['x', 'y', 'z']).join(''), '00110101', 'POS with F = and ′');
eq(S.exprVars('w x′ + y z1'), ['w', 'x', 'y', 'z1'], 'vars');
var threw = false; try { S.parseExpr('x+'); } catch (e) { threw = true; } ok(threw, 'syntax error throws');

console.log((failures ? 'FAILED ' + failures : 'OK') + ' (' + passes + ' passed)');
process.exit(failures ? 1 : 0);
