/* sim.js - netlist simulator for the Logic Board (browser global `LogicSim`, also a node module).
 *
 * Values are 0, 1, 'X' (unknown / floating) and 'Z' (high impedance, three-state outputs only).
 * Netlist schema: docs/ARCHITECTURE.md ("NETLIST"). Nets are built with union-find over the
 * wires, so fan-out (one output, many wires) and three-state buses (several TRI outputs wired
 * together) both work.
 *
 *   LogicSim.pins(comp)                       -> {inputs:[...], outputs:[...]}
 *   LogicSim.evaluate(netlist, inputs, state) -> {outputs, pins, nets, state, errors}
 *   LogicSim.truthTable(netlist, {inputs, outputs}) -> {inputs, outputs, rows:[[out...]], ins:[[in...]], errors}
 *   LogicSim.check(netlist)                   -> [{level, msg, pin?, comp?}]
 *   LogicSim.parseExpr(text) / evalExpr(ast, env) / exprTable(text, vars) / exprVars(text)
 */
(function (root) {
  'use strict';

  var GATES = { AND: 1, OR: 1, NAND: 1, NOR: 1, XOR: 1, XNOR: 1 };
  var FLOPS = { DFF: 1, TFF: 1, JKFF: 1 };
  var LATCHES = { SRLATCH: 1, DLATCH: 1 };
  var TYPES = ['IN', 'OUT', 'CONST', 'AND', 'OR', 'NAND', 'NOR', 'XOR', 'XNOR', 'NOT', 'BUF', 'TRI',
    'HA', 'FA', 'MUX', 'DEC', 'ENC', 'ADD4', 'DFF', 'TFF', 'JKFF', 'SRLATCH', 'DLATCH'];

  function int(v, d) { var n = parseInt(v, 10); return isNaN(n) ? d : n; }
  function gateN(c) { var n = int(c.n, 2); return Math.max(1, Math.min(8, n)); }
  function muxSize(c) { var s = int(c.size, 4); return (s === 2 || s === 4 || s === 8 || s === 16) ? s : 4; }
  function selBits(size) { var b = 0; while ((1 << b) < size) b++; return b; }
  function decN(c) { var n = int(c.n, 2); return Math.max(1, Math.min(4, n)); }
  function decEnable(c) { var e = c.enable; if (e === true) return 'high'; return (e === 'high' || e === 'low') ? e : 'none'; }
  function encN(c) { return int(c.n, 4) === 8 ? 8 : 4; }
  function muxHasEn(c) { return c.en === true || c.en === 'high' || c.enable === 'high' || c.enable === true; }

  function pins(c) {
    var t = String(c.type || '').toUpperCase(), i, a = [], o = [];
    if (GATES[t]) { for (i = 0; i < gateN(c); i++) a.push('in' + i); return { inputs: a, outputs: ['out'] }; }
    switch (t) {
      case 'IN': case 'CONST': return { inputs: [], outputs: ['out'] };
      case 'OUT': return { inputs: ['in'], outputs: [] };
      case 'NOT': case 'BUF': return { inputs: ['in'], outputs: ['out'] };
      case 'TRI': return { inputs: ['in', 'en'], outputs: ['out'] };
      case 'HA': return { inputs: ['a', 'b'], outputs: ['s', 'c'] };
      case 'FA': return { inputs: ['a', 'b', 'cin'], outputs: ['s', 'cout'] };
      case 'MUX': {
        var s = muxSize(c), k = selBits(s);
        for (i = 0; i < s; i++) a.push('i' + i);
        for (i = 0; i < k; i++) a.push('s' + i);
        if (muxHasEn(c)) a.push('en');
        return { inputs: a, outputs: ['y'] };
      }
      case 'DEC': {
        var n = decN(c);
        for (i = 0; i < n; i++) a.push('a' + i);
        if (decEnable(c) !== 'none') a.push('en');
        for (i = 0; i < (1 << n); i++) o.push('d' + i);
        return { inputs: a, outputs: o };
      }
      case 'ENC': {
        var m = encN(c);
        for (i = 0; i < m; i++) a.push('d' + i);
        return { inputs: a, outputs: m === 8 ? ['x', 'y', 'z', 'v'] : ['x', 'y', 'v'] };
      }
      case 'ADD4':
        return { inputs: ['a0', 'a1', 'a2', 'a3', 'b0', 'b1', 'b2', 'b3', 'cin'], outputs: ['s0', 's1', 's2', 's3', 'cout'] };
      case 'DFF': return { inputs: ['d', 'clk'], outputs: ['q', 'qn'] };
      case 'TFF': return { inputs: ['t', 'clk'], outputs: ['q', 'qn'] };
      case 'JKFF': return { inputs: ['j', 'k', 'clk'], outputs: ['q', 'qn'] };
      case 'SRLATCH': return { inputs: ['s', 'r'], outputs: ['q', 'qn'] };
      case 'DLATCH': return { inputs: ['d', 'en'], outputs: ['q', 'qn'] };
    }
    return { inputs: [], outputs: [] };
  }

  // ---------------------------------------------------------------- 3-valued helpers
  function not3(a) { return a === 0 ? 1 : a === 1 ? 0 : 'X'; }
  function and3(list) { var unk = false; for (var i = 0; i < list.length; i++) { if (list[i] === 0) return 0; if (list[i] !== 1) unk = true; } return unk ? 'X' : 1; }
  function or3(list) { var unk = false; for (var i = 0; i < list.length; i++) { if (list[i] === 1) return 1; if (list[i] !== 0) unk = true; } return unk ? 'X' : 0; }
  function xor3(list) { var p = 0; for (var i = 0; i < list.length; i++) { if (list[i] !== 0 && list[i] !== 1) return 'X'; p ^= list[i]; } return p; }
  function known(list) { for (var i = 0; i < list.length; i++) if (list[i] !== 0 && list[i] !== 1) return false; return true; }
  function toBit(v) {
    if (v === 1 || v === '1' || v === true) return 1;
    if (v === 0 || v === '0' || v === false) return 0;
    return 'X';
  }

  // ---------------------------------------------------------------- netlist preparation
  function splitRef(ref) {
    ref = String(ref || '');
    var k = ref.lastIndexOf('.');
    if (k < 0) return { id: ref, pin: null };
    return { id: ref.slice(0, k), pin: ref.slice(k + 1) };
  }

  function prepare(netlist) {
    var comps = (netlist && netlist.components) || [];
    var wires = (netlist && netlist.wires) || [];
    var byId = {}, errors = [], parent = {}, pinDir = {}, i;
    function find(x) { while (parent[x] !== x) { parent[x] = parent[parent[x]]; x = parent[x]; } return x; }
    function union(a, b) { a = find(a); b = find(b); if (a !== b) parent[a] = b; }
    comps.forEach(function (c) {
      if (!c || c.id === undefined) return;
      if (byId[c.id]) errors.push({ level: 'error', msg: 'duplicate component id ' + c.id, comp: c.id });
      byId[c.id] = c;
      var t = String(c.type || '').toUpperCase();
      if (TYPES.indexOf(t) < 0) errors.push({ level: 'error', msg: 'unknown component type ' + c.type + ' (' + c.id + ')', comp: c.id });
      var p = pins(c);
      p.inputs.forEach(function (n) { var key = c.id + '.' + n; parent[key] = key; pinDir[key] = 'in'; });
      p.outputs.forEach(function (n) { var key = c.id + '.' + n; parent[key] = key; pinDir[key] = 'out'; });
    });
    function resolve(ref) {
      var r = splitRef(ref), c = byId[r.id];
      if (!c) { errors.push({ level: 'error', msg: 'wire refers to unknown component "' + r.id + '"' }); return null; }
      var p = pins(c), pin = r.pin;
      if (pin === null) { // bare id: the single output (or input) pin
        if (p.outputs.length === 1) pin = p.outputs[0]; else if (p.inputs.length === 1) pin = p.inputs[0];
      }
      // tolerate MUX en on a MUX not declared with en (treat as present)
      var key = r.id + '.' + pin;
      if (!(key in parent)) {
        if (String(c.type).toUpperCase() === 'MUX' && pin === 'en') { parent[key] = key; pinDir[key] = 'in'; return key; }
        errors.push({ level: 'error', msg: 'unknown pin ' + ref, comp: r.id }); return null;
      }
      return key;
    }
    wires.forEach(function (w) {
      var a = resolve(w.from), b = resolve(w.to);
      if (a && b) union(a, b);
    });
    var nets = {}, netOf = {};
    Object.keys(parent).forEach(function (key) {
      var r = find(key);
      if (!nets[r]) nets[r] = { id: r, drivers: [], readers: [], wired: false };
      netOf[key] = nets[r];
      if (pinDir[key] === 'out') nets[r].drivers.push(key); else nets[r].readers.push(key);
    });
    // mark which pins have at least one wire
    var wired = {};
    wires.forEach(function (w) {
      [w.from, w.to].forEach(function (ref) {
        var r = splitRef(ref); if (byId[r.id]) {
          var pin = r.pin; if (pin === null) { var p = pins(byId[r.id]); pin = p.outputs.length === 1 ? p.outputs[0] : p.inputs[0]; }
          wired[r.id + '.' + pin] = true;
        }
      });
    });
    var list = [];
    for (i = 0; i < comps.length; i++) if (comps[i] && byId[comps[i].id] === comps[i]) list.push(comps[i]);
    return { comps: list, byId: byId, nets: nets, netOf: netOf, pinDir: pinDir, wired: wired, errors: errors };
  }

  function inputName(c) { return c.name !== undefined && c.name !== '' ? String(c.name) : String(c.id); }

  // ---------------------------------------------------------------- evaluation
  function evaluate(netlist, inputs, state, prep) {
    prep = prep || prepare(netlist);
    inputs = inputs || {};
    state = state || {};
    var st = { ff: {}, latch: {} };
    // copy state so callers can keep the previous one
    Object.keys(state.ff || {}).forEach(function (k) { var s = state.ff[k]; st.ff[k] = { q: s.q, clk: s.clk, ins: s.ins }; });
    Object.keys(state.latch || {}).forEach(function (k) { st.latch[k] = { q: state.latch[k].q }; });
    var out = {}, errors = prep.errors.slice(), conflictNets = {}, warnSet = {};
    function warn(e) { var k = e.msg; if (!warnSet[k]) { warnSet[k] = 1; errors.push(e); } }

    prep.comps.forEach(function (c) {
      var p = pins(c);
      p.outputs.forEach(function (n) { out[c.id + '.' + n] = String(c.type).toUpperCase() === 'TRI' ? 'Z' : 'X'; });
      var t = String(c.type).toUpperCase();
      if (FLOPS[t] && !st.ff[c.id]) st.ff[c.id] = { q: toBit(c.init) === 1 ? 1 : 0 };
      if (LATCHES[t] && !st.latch[c.id]) st.latch[c.id] = { q: toBit(c.init) === 1 ? 1 : 0 };
    });

    function netValue(net) {
      if (!net) return 'Z';
      var vals = [], i;
      for (i = 0; i < net.drivers.length; i++) { var v = out[net.drivers[i]]; if (v !== 'Z') vals.push(v); }
      if (!vals.length) return 'Z';
      if (vals.length === 1) return vals[0];
      conflictNets[net.id] = true;
      for (i = 1; i < vals.length; i++) if (vals[i] !== vals[0]) return 'X';
      return vals[0] === 'X' ? 'X' : vals[0];
    }
    function rd(c, pin) {
      var key = c.id + '.' + pin, net = prep.netOf[key];
      if (!net || !prep.wired[key] && net.drivers.length === 0) return 'X';
      var v = netValue(net);
      return v === 'Z' ? 'X' : v;
    }
    function connected(c, pin) { var net = prep.netOf[c.id + '.' + pin]; return !!(net && net.drivers.length); }
    function set(c, pin, v) { var key = c.id + '.' + pin; if (out[key] !== v) { out[key] = v; return true; } return false; }

    function evalComp(c) {
      var t = String(c.type).toUpperCase(), ch = false, i, ins;
      if (GATES[t]) {
        var n = gateN(c), neg = c.invert || c.neg || [];
        ins = [];
        for (i = 0; i < n; i++) { var v = rd(c, 'in' + i); ins.push(neg.indexOf(i) >= 0 ? not3(v) : v); }
        var r = t === 'AND' || t === 'NAND' ? and3(ins) : t === 'OR' || t === 'NOR' ? or3(ins) : xor3(ins);
        if (t === 'NAND' || t === 'NOR' || t === 'XNOR') r = not3(r);
        return set(c, 'out', r);
      }
      switch (t) {
        case 'IN': {
          var nm = inputName(c), val = nm in inputs ? inputs[nm] : (c.id in inputs ? inputs[c.id] : c.value);
          return set(c, 'out', toBit(val === undefined ? 0 : val));
        }
        case 'CONST': return set(c, 'out', toBit(c.value) === 1 ? 1 : 0);
        case 'OUT': return false;
        case 'NOT': return set(c, 'out', not3(rd(c, 'in')));
        case 'BUF': return set(c, 'out', toBit(rd(c, 'in')));
        case 'TRI': {
          var en = rd(c, 'en'), act = c.active === 'low' ? 0 : 1, x = rd(c, 'in');
          if (en === 'X') return set(c, 'out', 'X');
          return set(c, 'out', en === act ? x : 'Z');
        }
        case 'HA': {
          var a = rd(c, 'a'), b = rd(c, 'b');
          ch = set(c, 's', xor3([a, b])); return set(c, 'c', and3([a, b])) || ch;
        }
        case 'FA': {
          var fa = rd(c, 'a'), fb = rd(c, 'b'), fc = rd(c, 'cin'), hx = xor3([fa, fb]);
          ch = set(c, 's', xor3([hx, fc]));
          return set(c, 'cout', or3([and3([fa, fb]), and3([fc, hx])])) || ch;
        }
        case 'MUX': {
          var size = muxSize(c), k = selBits(size), sel = 0, unknown = false;
          for (i = 0; i < k; i++) { var sv = rd(c, 's' + i); if (sv === 'X') unknown = true; else sel |= sv << i; }
          if (connected(c, 'en')) { var me = rd(c, 'en'); if (me === 0) return set(c, 'y', 0); if (me === 'X') return set(c, 'y', 'X'); }
          if (unknown) {
            // all candidates equal -> still known
            var vals = []; for (i = 0; i < size; i++) vals.push(rd(c, 'i' + i));
            var first = vals[0], same = vals.every(function (v) { return v === first; });
            return set(c, 'y', same ? first : 'X');
          }
          return set(c, 'y', rd(c, 'i' + sel));
        }
        case 'DEC': {
          var dn = decN(c), mode = decEnable(c), active = true, addr = 0, bad = false;
          if (mode !== 'none') {
            var e = rd(c, 'en');
            if (e === 'X') bad = true; else active = mode === 'high' ? e === 1 : e === 0;
          }
          for (i = 0; i < dn; i++) { var av = rd(c, 'a' + i); if (av === 'X') bad = true; else addr |= av << i; }
          for (i = 0; i < (1 << dn); i++) {
            var dv = bad ? 'X' : (active && i === addr ? 1 : 0);
            if (!bad && !active) dv = 0;
            ch = set(c, 'd' + i, dv) || ch;
          }
          return ch;
        }
        case 'ENC': {
          var m = encN(c); ins = [];
          for (i = 0; i < m; i++) ins.push(rd(c, 'd' + i));
          var names = m === 8 ? ['x', 'y', 'z'] : ['x', 'y'], bits = names.length;
          if (!known(ins)) {
            names.forEach(function (nm2) { ch = set(c, nm2, 'X') || ch; });
            return set(c, 'v', or3(ins)) || ch;
          }
          var hi = -1; for (i = m - 1; i >= 0; i--) if (ins[i] === 1) { hi = i; break; }
          var code = hi < 0 ? 0 : hi;
          for (i = 0; i < bits; i++) ch = set(c, names[i], (code >> (bits - 1 - i)) & 1) || ch;
          return set(c, 'v', hi < 0 ? 0 : 1) || ch;
        }
        case 'ADD4': {
          var A = [], B = [];
          for (i = 0; i < 4; i++) { A.push(rd(c, 'a' + i)); B.push(rd(c, 'b' + i)); }
          var cin = rd(c, 'cin');
          if (!known(A.concat(B, [cin]))) {
            for (i = 0; i < 4; i++) ch = set(c, 's' + i, 'X') || ch;
            return set(c, 'cout', 'X') || ch;
          }
          var av2 = 0, bv = 0; for (i = 0; i < 4; i++) { av2 |= A[i] << i; bv |= B[i] << i; }
          var sum = av2 + bv + cin;
          for (i = 0; i < 4; i++) ch = set(c, 's' + i, (sum >> i) & 1) || ch;
          return set(c, 'cout', (sum >> 4) & 1) || ch;
        }
        case 'DFF': case 'TFF': case 'JKFF': {
          var q = st.ff[c.id].q;
          ch = set(c, 'q', q); return set(c, 'qn', not3(q)) || ch;
        }
        case 'SRLATCH': {
          var s = rd(c, 's'), rr = rd(c, 'r'), L = st.latch[c.id];
          if (s === 'X' || rr === 'X') { if (!(s === 0 && rr === 0)) { ch = set(c, 'q', 'X'); return set(c, 'qn', 'X') || ch; } }
          if (s === 1 && rr === 1) { warn({ level: 'warn', msg: 'SR latch ' + c.id + ': S = R = 1 (forbidden)', comp: c.id }); ch = set(c, 'q', 0); return set(c, 'qn', 0) || ch; }
          if (s === 1) L.q = 1; else if (rr === 1) L.q = 0;
          ch = set(c, 'q', L.q); return set(c, 'qn', not3(L.q)) || ch;
        }
        case 'DLATCH': {
          var dd = rd(c, 'd'), de = rd(c, 'en'), DL = st.latch[c.id];
          if (de === 1) DL.q = dd; else if (de === 'X') DL.q = 'X';
          ch = set(c, 'q', DL.q); return set(c, 'qn', not3(DL.q)) || ch;
        }
      }
      return false;
    }

    var maxIter = prep.comps.length * 2 + 20, settledOk = true;
    function settle() {
      for (var it = 0; it < maxIter; it++) {
        var changed = false;
        for (var j = 0; j < prep.comps.length; j++) if (evalComp(prep.comps[j])) changed = true;
        if (!changed) return true;
      }
      return false;
    }
    function ffInputs(c) {
      var t = String(c.type).toUpperCase();
      if (t === 'DFF') return { d: rd(c, 'd') };
      if (t === 'TFF') return { t: rd(c, 't') };
      return { j: rd(c, 'j'), k: rd(c, 'k') };
    }
    function nextQ(c, q, ins) {
      var t = String(c.type).toUpperCase();
      if (!ins) return q;
      if (t === 'DFF') return ins.d;
      if (t === 'TFF') return ins.t === 1 ? not3(q) : ins.t === 0 ? q : 'X';
      var j = ins.j, k = ins.k;
      if (j === 'X' || k === 'X') return 'X';
      if (j === 0 && k === 0) return q;
      if (j === 1 && k === 0) return 1;
      if (j === 0 && k === 1) return 0;
      return not3(q);
    }
    var flops = prep.comps.filter(function (c) { return FLOPS[String(c.type).toUpperCase()]; });
    for (var round = 0; round < 16; round++) {
      if (!settle()) settledOk = false;
      var edges = [];
      flops.forEach(function (c) {
        var clk = rd(c, 'clk'), s = st.ff[c.id], prev = s.clk;
        if ((prev === 0 || prev === 1) && (clk === 0 || clk === 1) && prev !== clk) {
          var rising = prev === 0 && clk === 1;
          if ((c.edge === 'neg') ? !rising : rising) edges.push(c);
        }
        s.clk = clk;
      });
      if (!edges.length) break;
      edges.forEach(function (c) { var s = st.ff[c.id]; s.q = nextQ(c, s.q, s.ins); });
    }
    flops.forEach(function (c) { st.ff[c.id].ins = ffInputs(c); st.ff[c.id].clk = rd(c, 'clk'); });
    if (!settledOk) warn({ level: 'error', msg: 'the circuit does not settle (combinational loop / oscillation)' });
    var res = { outputs: {}, pins: {}, nets: {}, state: st, errors: errors };
    Object.keys(out).forEach(function (k) { res.pins[k] = out[k]; });
    Object.keys(prep.netOf).forEach(function (key) {
      var v = netValue(prep.netOf[key]);
      res.nets[key] = v;
      if (prep.pinDir[key] === 'in') res.pins[key] = v;
    });
    prep.comps.forEach(function (c) {
      if (String(c.type).toUpperCase() === 'OUT') {
        var net = prep.netOf[c.id + '.in'], v = netValue(net);
        res.outputs[inputName(c)] = v === 'Z' && !(net && net.drivers.length) ? 'X' : v;
      }
    });
    Object.keys(conflictNets).forEach(function (nid) {
      var net = prep.nets[nid];
      var allTri = net.drivers.every(function (d) { var c = prep.byId[splitRef(d).id]; return String(c.type).toUpperCase() === 'TRI'; });
      warn({ level: 'error', msg: (allTri ? 'bus conflict: more than one three-state buffer enabled on ' : 'several outputs drive the same wire: ') + net.drivers.join(', ') });
    });

    return res;
  }

  function inputList(netlist) {
    // several IN components with the same name are ONE signal (textbook figures repeat A, B, C at each gate)
    var seen = {}, out = [];
    ((netlist && netlist.components) || []).forEach(function (c) {
      if (String(c.type).toUpperCase() !== 'IN') return;
      var nm = inputName(c); if (!seen[nm]) { seen[nm] = 1; out.push(nm); }
    });
    return out;
  }
  function outputList(netlist) {
    return ((netlist && netlist.components) || []).filter(function (c) { return String(c.type).toUpperCase() === 'OUT'; }).map(inputName);
  }

  function truthTable(netlist, opts) {
    opts = opts || {};
    var prep = prepare(netlist);
    var ins = (opts.inputs && opts.inputs.length) ? opts.inputs.slice() : inputList(netlist);
    var outs = (opts.outputs && opts.outputs.length) ? opts.outputs.slice() : outputList(netlist);
    var n = ins.length, rows = [], inRows = [], errs = {}, errors = [];
    if (n > 12) return { inputs: ins, outputs: outs, rows: [], ins: [], errors: [{ level: 'error', msg: 'too many inputs' }] };
    for (var m = 0; m < (1 << n); m++) {
      var env = {}, inRow = [];
      for (var i = 0; i < n; i++) { var b = (m >> (n - 1 - i)) & 1; env[ins[i]] = b; inRow.push(String(b)); }
      var r = evaluate(netlist, env, null, prep);
      rows.push(outs.map(function (o) { var v = r.outputs[o]; return v === undefined ? 'X' : String(v); }));
      inRows.push(inRow);
      r.errors.forEach(function (e) { if (!errs[e.msg]) { errs[e.msg] = 1; errors.push(e); } });
    }
    return { inputs: ins, outputs: outs, rows: rows, ins: inRows, errors: errors };
  }

  // ---------------------------------------------------------------- static checks
  function check(netlist) {
    var prep = prepare(netlist), issues = prep.errors.slice(), names = {};
    prep.comps.forEach(function (c) {
      var t = String(c.type).toUpperCase(), p = pins(c);
      if (t === 'OUT') {
        var nm = t + ':' + inputName(c);
        if (names[nm]) issues.push({ level: 'warn', msg: 'two outputs are both named ' + inputName(c), comp: c.id });
        names[nm] = 1;
      }
      p.inputs.forEach(function (pin) {
        var key = c.id + '.' + pin, net = prep.netOf[key];
        if (t === 'MUX' && pin === 'en') return;
        if (!net || net.drivers.length === 0) {
          issues.push({ level: 'error', msg: (t === 'OUT' ? 'output ' + inputName(c) + ' is not connected' : 'floating input ' + key), comp: c.id, pin: key });
        }
      });
    });
    Object.keys(prep.nets).forEach(function (k) {
      var net = prep.nets[k];
      if (net.drivers.length > 1) {
        var allTri = net.drivers.every(function (d) { return String(prep.byId[splitRef(d).id].type).toUpperCase() === 'TRI'; });
        if (!allTri) issues.push({ level: 'error', msg: 'several outputs are wired together: ' + net.drivers.join(', ') });
      }
    });
    // combinational loops (latches and flip-flops break loops)
    var adj = {}, color = {}, loop = null;
    prep.comps.forEach(function (c) { adj[c.id] = []; });
    Object.keys(prep.nets).forEach(function (k) {
      var net = prep.nets[k];
      net.drivers.forEach(function (d) {
        var dc = splitRef(d).id;
        net.readers.forEach(function (r) { adj[dc].push(splitRef(r).id); });
      });
    });
    function seq(id) { var t = String(prep.byId[id].type).toUpperCase(); return FLOPS[t] || LATCHES[t]; }
    function dfs(u, stack) {
      color[u] = 1; stack.push(u);
      for (var i = 0; i < adj[u].length && !loop; i++) {
        var v = adj[u][i];
        if (seq(v)) continue;
        if (color[v] === 1) { loop = stack.slice(stack.indexOf(v)).concat([v]); return; }
        if (!color[v]) dfs(v, stack);
      }
      stack.pop(); color[u] = 2;
    }
    prep.comps.forEach(function (c) { if (!color[c.id] && !loop) dfs(c.id, []); });
    if (loop) issues.push({ level: 'error', msg: 'combinational loop: ' + loop.join(' -> ') });
    return issues;
  }

  // ---------------------------------------------------------------- Boolean expressions
  // OR (+ |) < XOR (⊕ ^) / XNOR (⊙) < AND (juxtaposition · * & ∧) < complement (postfix ' ′ ’, prefix ~ ! ¬)
  function tokenize(s) {
    var toks = [], i = 0;
    s = String(s).replace(/̅/g, "'");
    while (i < s.length) {
      var ch = s[i];
      if (/\s/.test(ch)) { i++; continue; }
      if (/[A-Za-z]/.test(ch)) {
        var j = i + 1; while (j < s.length && /[0-9]/.test(s[j])) j++;
        toks.push({ t: 'var', v: s.slice(i, j) }); i = j; continue;
      }
      if (ch === '0' || ch === '1') { toks.push({ t: 'const', v: +ch }); i++; continue; }
      if ("'′’`".indexOf(ch) >= 0) { toks.push({ t: 'prime' }); i++; continue; }
      if ('+|∨'.indexOf(ch) >= 0) { toks.push({ t: 'or' }); i++; continue; }
      if ('⊕^'.indexOf(ch) >= 0) { toks.push({ t: 'xor' }); i++; continue; }
      if (ch === '⊙') { toks.push({ t: 'xnor' }); i++; continue; }
      if ('·*&∧.'.indexOf(ch) >= 0) { toks.push({ t: 'and' }); i++; continue; }
      if ('~!¬'.indexOf(ch) >= 0) { toks.push({ t: 'not' }); i++; continue; }
      if (ch === '(' || ch === '[') { toks.push({ t: '(' }); i++; continue; }
      if (ch === ')' || ch === ']') { toks.push({ t: ')' }); i++; continue; }
      throw new Error('unexpected character "' + ch + '"');
    }
    return toks;
  }
  function parseExpr(text) {
    var s = String(text || '').trim();
    var eq = s.indexOf('=');
    if (eq >= 0) s = s.slice(eq + 1);
    var toks = tokenize(s), p = 0;
    if (!toks.length) throw new Error('empty expression');
    function peek() { return toks[p]; }
    function orE() { var a = xorE(); while (peek() && peek().t === 'or') { p++; a = { op: 'or', a: a, b: xorE() }; } return a; }
    function xorE() {
      var a = andE();
      while (peek() && (peek().t === 'xor' || peek().t === 'xnor')) { var op = toks[p++].t; a = { op: op, a: a, b: andE() }; }
      return a;
    }
    function startsFactor(tk) { return tk && (tk.t === 'var' || tk.t === 'const' || tk.t === '(' || tk.t === 'not'); }
    function andE() {
      var a = unary();
      while (peek() && (peek().t === 'and' || startsFactor(peek()))) { if (peek().t === 'and') p++; a = { op: 'and', a: a, b: unary() }; }
      return a;
    }
    function unary() {
      if (peek() && peek().t === 'not') { p++; return { op: 'not', a: unary() }; }
      var a = atom();
      while (peek() && peek().t === 'prime') { p++; a = { op: 'not', a: a }; }
      return a;
    }
    function atom() {
      var tk = toks[p++];
      if (!tk) throw new Error('expression ends too early');
      if (tk.t === 'var') return { op: 'var', name: tk.v };
      if (tk.t === 'const') return { op: 'const', v: tk.v };
      if (tk.t === '(') { var e = orE(); if (!peek() || peek().t !== ')') throw new Error('missing )'); p++; return e; }
      throw new Error('unexpected ' + (tk.t === ')' ? ')' : tk.t));
    }
    var e = orE();
    if (p < toks.length) throw new Error('unexpected ' + toks[p].t + ' at token ' + (p + 1));
    return e;
  }
  function evalExpr(e, env) {
    switch (e.op) {
      case 'var': return env[e.name] ? 1 : 0;
      case 'const': return e.v;
      case 'not': return 1 - evalExpr(e.a, env);
      case 'and': return evalExpr(e.a, env) & evalExpr(e.b, env);
      case 'or': return evalExpr(e.a, env) | evalExpr(e.b, env);
      case 'xor': return evalExpr(e.a, env) ^ evalExpr(e.b, env);
      case 'xnor': return 1 - (evalExpr(e.a, env) ^ evalExpr(e.b, env));
    }
    return 0;
  }
  function exprVars(text) {
    var seen = {}, list = [];
    (function walk(e) { if (!e) return; if (e.op === 'var' && !seen[e.name]) { seen[e.name] = 1; list.push(e.name); } walk(e.a); walk(e.b); })(parseExpr(text));
    return list;
  }
  function exprTable(text, vars) {
    var ast = parseExpr(text), n = vars.length, res = [];
    for (var m = 0; m < (1 << n); m++) {
      var env = {}; for (var i = 0; i < n; i++) env[vars[i]] = (m >> (n - 1 - i)) & 1;
      res.push(evalExpr(ast, env));
    }
    return res;
  }

  var api = {
    TYPES: TYPES, GATES: GATES, FLOPS: FLOPS, LATCHES: LATCHES,
    pins: pins, prepare: prepare, evaluate: evaluate, truthTable: truthTable, check: check,
    inputList: inputList, outputList: outputList, inputName: inputName, splitRef: splitRef,
    muxSize: muxSize, selBits: selBits, decN: decN, decEnable: decEnable, encN: encN, gateN: gateN, muxHasEn: muxHasEn,
    parseExpr: parseExpr, evalExpr: evalExpr, exprVars: exprVars, exprTable: exprTable,
    and3: and3, or3: or3, xor3: xor3, not3: not3
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.LogicSim = api;
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
