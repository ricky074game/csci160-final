/* render.js - read-only figure renderer for the Logic Board and the study notes (global `LogicRender`).
 *
 *   LogicRender.render(figureSpec, containerEl, opts) -> <svg>   (appends to containerEl if given)
 *   LogicRender.renderAll(root)    renders every [data-figure] element and every <code class="language-figure">
 *   LogicRender.toPNG(spec, opts)  -> Promise<dataURL>  (SVG -> canvas -> PNG, white background)
 *   LogicRender.figuresToPNG(list, opts) -> Promise<dataURL> (stacked vertically)
 *
 * Figure kinds (docs/ARCHITECTURE.md): circuit, kmap, truthtable, timing, statediagram, register, sevenseg,
 * table, image. Every figure may carry "caption" and "ink" (pen strokes in figure coordinates).
 * Geometry helpers (compGeom, layoutCircuit, wirePoints, junctions, kmapLayout ...) are pure and are also
 * used by the board editors; they work under node for tests (no DOM needed).
 */
(function (root) {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var Sim = root.LogicSim || (typeof require === 'function' ? (function () { try { return require('./sim.js'); } catch (e) { return null; } })() : null);

  var COL = {
    ink: '#1c1c1c', fill: '#e2effa', wire: '#1c1c1c', rule: '#3b8fd9', edge: '#4a9fe0', faint: '#8a96a3',
    on: '#16a34a', off: '#1e3a8a', unk: '#9ca3af', z: '#f59e0b', bad: '#dc2626', sel: '#2563eb'
  };
  var SERIF = "'STIX Two Text','Latin Modern Roman','CMU Serif','Times New Roman','Liberation Serif','Nimbus Roman','DejaVu Serif',Times,serif";
  var SANS = "'Helvetica Neue','Liberation Sans','DejaVu Sans',Arial,sans-serif";
  var GROUP_COLORS = ['#e53935', '#1e88e5', '#43a047', '#fb8c00', '#8e24aa', '#00897b', '#d81b60', '#6d4c41', '#3949ab', '#c0ca33'];
  var GRAY = [0, 1, 3, 2];

  // ------------------------------------------------------------------ small DOM helpers
  function el(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    if (attrs) for (var k in attrs) if (attrs[k] !== undefined && attrs[k] !== null) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function rd(v) { return Math.round(v * 100) / 100; }
  function prettify(s) { return String(s === undefined || s === null ? '' : s).replace(/'/g, '′'); }
  function charW(ch) {
    if (/[il1.,:;'′|!()\[\] ]/.test(ch)) return 0.3;
    if (/[mwMW]/.test(ch)) return 0.8;
    if (/[A-Z0-9]/.test(ch)) return 0.62;
    return 0.52;
  }
  function textW(s, size) { s = prettify(s); var w = 0; for (var i = 0; i < s.length; i++) w += charW(s[i]); return w * size; }

  // math-style text: italic letters, digits after a letter (or its primes) become subscripts, ' -> ′
  function mathRuns(s) {
    s = String(s === undefined || s === null ? '' : s);
    var runs = [], i = 0, inIdent = false;
    function push(t, st) { var last = runs[runs.length - 1]; if (last && last.st === st) last.t += t; else runs.push({ t: t, st: st }); }
    while (i < s.length) {
      var ch = s[i];
      if (/[A-Za-z]/.test(ch)) { push(ch, 'i'); inIdent = true; }
      else if (ch === "'" || ch === '′') { push('′', 'n'); }
      else if (/[0-9]/.test(ch) && inIdent) { push(ch, 's'); }
      else if (ch === '_' && inIdent && /[0-9A-Za-z]/.test(s[i + 1] || '')) { i++; while (i < s.length && /[0-9A-Za-z]/.test(s[i])) { push(s[i], 's'); i++; } continue; }
      else { push(ch, 'n'); inIdent = false; }
      i++;
    }
    return runs;
  }
  function mathTextW(s, size) {
    var w = 0; mathRuns(s).forEach(function (r) { w += textW(r.t, r.st === 's' ? size * 0.72 : size); });
    return w;
  }
  function text(parent, x, y, s, o) {
    o = o || {};
    var size = o.size || 14;
    var t = el('text', {
      x: rd(x), y: rd(y), 'font-family': o.family || SERIF, 'font-size': size, fill: o.fill || COL.ink,
      'text-anchor': o.anchor || 'start', 'font-weight': o.weight, 'font-style': o.italic ? 'italic' : undefined,
      'dominant-baseline': o.baseline, 'letter-spacing': o.spacing
    }, parent);
    if (o.math === false || o.plain) { t.textContent = prettify(s); return t; }
    var runs = mathRuns(s), shift = 0;
    if (runs.length === 1 && runs[0].st !== 's') {
      t.textContent = runs[0].t; if (runs[0].st === 'i') t.setAttribute('font-style', 'italic'); return t;
    }
    runs.forEach(function (r) {
      var sp = el('tspan', {}, t);
      sp.textContent = r.t;
      if (r.st === 'i') sp.setAttribute('font-style', 'italic');
      if (r.st === 's') {
        sp.setAttribute('font-size', rd(size * 0.72));
        if (shift === 0) { sp.setAttribute('dy', rd(size * 0.3)); shift = 1; }
      } else if (shift) { sp.setAttribute('dy', rd(-size * 0.3)); shift = 0; }
    });
    return t;
  }

  // ------------------------------------------------------------------ component geometry
  function int(v, d) { var n = parseInt(v, 10); return isNaN(n) ? d : n; }
  function T(c) { return String(c.type || '').toUpperCase(); }
  var GATE = { AND: 1, OR: 1, NAND: 1, NOR: 1, XOR: 1, XNOR: 1 };
  function gateN(c) { return Math.max(1, Math.min(8, int(c.n, 2))); }
  function gateDims(n) {
    var H = 20 * Math.max(n, 2), S = Math.min(H, 60);
    return { H: H, S: S, W: S <= 40 ? 70 : 80, BW: S <= 40 ? 42 : 52 };
  }
  function muxSize(c) { var s = int(c.size, 4); return (s === 2 || s === 4 || s === 8 || s === 16) ? s : 4; }
  function selBits(s) { var b = 0; while ((1 << b) < s) b++; return b; }
  function muxHasEn(c) { return c.en === true || c.en === 'high' || c.enable === 'high' || c.enable === true; }
  function decN(c) { return Math.max(1, Math.min(4, int(c.n, 2))); }
  function decEnable(c) { var e = c.enable; if (e === true) return 'high'; return (e === 'high' || e === 'low') ? e : 'none'; }
  function encN(c) { return int(c.n, 4) === 8 ? 8 : 4; }

  function compGeom(c) {
    var t = T(c), pins = {}, w = 40, h = 20, i, label = null;
    function P(name, x, y, side, dir) { pins[name] = { x: x, y: y, side: side, dir: dir }; }
    if (GATE[t]) {
      var n = gateN(c), d = gateDims(n);
      w = d.W; h = d.H;
      if (n === 1) P('in0', 0, h / 2, 'L', 'in');
      else for (i = 0; i < n; i++) P('in' + i, 0, 10 + 20 * i, 'L', 'in');
      P('out', w, h / 2, 'R', 'out');
      return { w: w, h: h, pins: pins, gate: d };
    }
    if (c.orient === 'down') {
      // Mano's vertical style (Figs 4.9, 4.13): inputs come from the top, sums leave at the bottom, carries run right to left
      if (t === 'IN') { P('out', 10, 40, 'B', 'out'); return { w: 20, h: 40, pins: pins, down: true }; }
      if (t === 'OUT') { P('in', 10, 0, 'T', 'in'); return { w: 20, h: 40, pins: pins, down: true }; }
      if (t === 'FA') { P('b', 30, 0, 'T', 'in'); P('a', 50, 0, 'T', 'in'); P('cin', 80, 40, 'R', 'in'); P('cout', 0, 40, 'L', 'out'); P('s', 40, 80, 'B', 'out'); return { w: 80, h: 80, pins: pins, down: true }; }
      if (t === 'HA') { P('b', 30, 0, 'T', 'in'); P('a', 50, 0, 'T', 'in'); P('c', 0, 40, 'L', 'out'); P('s', 40, 80, 'B', 'out'); return { w: 80, h: 80, pins: pins, down: true }; }
    }
    switch (t) {
      case 'IN': P('out', 40, 10, 'R', 'out'); break;
      case 'CONST': P('out', 40, 10, 'R', 'out'); break;
      case 'OUT': P('in', 0, 10, 'L', 'in'); break;
      case 'NOT': case 'BUF': w = 50; P('in', 0, 10, 'L', 'in'); P('out', 50, 10, 'R', 'out'); break;
      case 'TRI': w = 50; h = 40; P('in', 0, 20, 'L', 'in'); P('en', 20, 0, 'T', 'in'); P('out', 50, 20, 'R', 'out'); break;
      case 'HA': w = 80; h = 80; P('a', 0, 30, 'L', 'in'); P('b', 0, 50, 'L', 'in'); P('s', 80, 30, 'R', 'out'); P('c', 80, 50, 'R', 'out'); break;
      case 'FA': w = 80; h = 100; P('a', 0, 30, 'L', 'in'); P('b', 0, 50, 'L', 'in'); P('cin', 0, 70, 'L', 'in'); P('s', 80, 30, 'R', 'out'); P('cout', 80, 70, 'R', 'out'); break;
      case 'MUX': {
        var s = muxSize(c), k = selBits(s), bodyH = 20 * (s + 1);
        w = Math.max(80, 20 * (k + 2)); h = bodyH + 20;
        for (i = 0; i < s; i++) P('i' + i, 0, 30 + 20 * i, 'L', 'in');
        for (i = 0; i < k; i++) P('s' + i, k === 1 ? 40 : 30 + 20 * (k - 1 - i), h, 'B', 'in');
        if (muxHasEn(c)) P('en', w / 2, 0, 'T', 'in');
        P('y', w, 10 + bodyH / 2, 'R', 'out');
        return { w: w, h: h, pins: pins, bodyH: bodyH };
      }
      case 'DEC': {
        var dn = decN(c), N = 1 << dn, bH = 20 * (N + 1);
        w = 110; h = bH + 20;
        for (i = 0; i < dn; i++) P('a' + (dn - 1 - i), 0, 30 + 20 * i, 'L', 'in');
        if (decEnable(c) !== 'none') P('en', 0, 10 + bH - 20, 'L', 'in');
        for (i = 0; i < N; i++) P('d' + i, w, 30 + 20 * i, 'R', 'out');
        return { w: w, h: h, pins: pins, bodyH: bH };
      }
      case 'ENC': {
        var m = encN(c), eH = 20 * (m + 1), names = m === 8 ? ['x', 'y', 'z'] : ['x', 'y'];
        w = 110; h = eH + 20;
        for (i = 0; i < m; i++) P('d' + i, 0, 30 + 20 * i, 'L', 'in');
        names.forEach(function (nm, j) { P(nm, w, 30 + 20 * j, 'R', 'out'); });
        P('v', w, 10 + eH - 20, 'R', 'out');
        return { w: w, h: h, pins: pins, bodyH: eH };
      }
      case 'ADD4': {
        w = 90; h = 220;
        for (i = 0; i < 4; i++) { P('a' + i, 0, 30 + 20 * i, 'L', 'in'); P('b' + i, 0, 110 + 20 * i, 'L', 'in'); P('s' + i, w, 30 + 20 * i, 'R', 'out'); }
        P('cin', 0, 190, 'L', 'in'); P('cout', w, 190, 'R', 'out');
        return { w: w, h: h, pins: pins, bodyH: 200 };
      }
      case 'DFF': case 'TFF': case 'SRLATCH': case 'DLATCH': {
        w = 80; h = 80;
        var ins = t === 'DFF' ? ['d', 'clk'] : t === 'TFF' ? ['t', 'clk'] : t === 'SRLATCH' ? ['s', 'r'] : ['d', 'en'];
        P(ins[0], 0, 30, 'L', 'in'); P(ins[1], 0, 50, 'L', 'in'); P('q', w, 30, 'R', 'out'); P('qn', w, 50, 'R', 'out');
        break;
      }
      case 'JKFF': w = 80; h = 100; P('j', 0, 30, 'L', 'in'); P('clk', 0, 50, 'L', 'in'); P('k', 0, 70, 'L', 'in'); P('q', w, 30, 'R', 'out'); P('qn', w, 70, 'R', 'out'); break;
      default: w = 60; h = 40;
    }
    return { w: w, h: h, pins: pins };
  }
  function pinNames(c) {
    var g = compGeom(c), r = { inputs: [], outputs: [] };
    Object.keys(g.pins).forEach(function (k) { (g.pins[k].dir === 'in' ? r.inputs : r.outputs).push(k); });
    return r;
  }
  function defaultPin(c, preferOut) {
    var p = pinNames(c);
    if (preferOut && p.outputs.length) return p.outputs[0];
    if (p.inputs.length === 1 && !p.outputs.length) return p.inputs[0];
    return p.outputs[0] || p.inputs[0];
  }
  function splitRef(ref) { ref = String(ref || ''); var k = ref.lastIndexOf('.'); return k < 0 ? { id: ref, pin: null } : { id: ref.slice(0, k), pin: ref.slice(k + 1) }; }
  function pinAbs(c, pin) {
    var g = compGeom(c), p = g.pins[pin];
    if (!p) return null;
    return { x: (+c.x || 0) + p.x, y: (+c.y || 0) + p.y, side: p.side, dir: p.dir, key: c.id + '.' + pin, comp: c.id, pin: pin };
  }
  function byIdMap(net) { var m = {}; (net.components || []).forEach(function (c) { m[c.id] = c; }); return m; }
  // returns {src, dst} pin positions (src = driving side) or null
  function resolveWire(w, byId) {
    var a = splitRef(w.from), b = splitRef(w.to), ca = byId[a.id], cb = byId[b.id];
    if (!ca || !cb) return null;
    var pa = pinAbs(ca, a.pin === null ? defaultPin(ca, true) : a.pin);
    var pb = pinAbs(cb, b.pin === null ? defaultPin(cb, false) : b.pin);
    if (!pa || !pb) return null;
    if (pa.dir === 'in' && pb.dir === 'out') return { src: pb, dst: pa, reversed: true };
    return { src: pa, dst: pb, reversed: false };
  }

  // ------------------------------------------------------------------ orthogonal routing
  function simplify(pts) {
    var out = [];
    pts.forEach(function (p) {
      var q = out[out.length - 1];
      if (q && Math.abs(q[0] - p[0]) < 0.01 && Math.abs(q[1] - p[1]) < 0.01) return;
      out.push([p[0], p[1]]);
    });
    for (var i = out.length - 2; i >= 1; i--) {
      var a = out[i - 1], b = out[i], c = out[i + 1];
      if ((Math.abs(a[0] - b[0]) < 0.01 && Math.abs(b[0] - c[0]) < 0.01 && (b[1] - a[1]) * (c[1] - b[1]) >= 0) ||
          (Math.abs(a[1] - b[1]) < 0.01 && Math.abs(b[1] - c[1]) < 0.01 && (b[0] - a[0]) * (c[0] - b[0]) >= 0)) out.splice(i, 1);
    }
    return out;
  }
  function snap10(v) { return Math.round(v / 10) * 10; }
  // default route from an output pin to an input pin; hint = preferred x of the vertical segment
  function autoRoute(s, d, hint) {
    var S = [s.x, s.y], D = [d.x, d.y];
    if (d.side === 'B' || d.side === 'T') {
      var below = d.side === 'B';
      if ((below && s.y >= d.y) || (!below && s.y <= d.y)) return simplify([S, [d.x, s.y], D]);
      var ly = below ? d.y + 20 : d.y - 20, mx = hint !== undefined ? hint : snap10((s.x + d.x) / 2);
      if (mx >= d.x - 10 && mx <= d.x + 10) mx = d.x - 20;
      return simplify([S, [mx, s.y], [mx, ly], [d.x, ly], D]);
    }
    if (Math.abs(s.y - d.y) < 0.01 && d.x >= s.x) return [S, D];
    if (d.x >= s.x + 20) {
      var m = hint !== undefined ? hint : snap10((s.x + d.x) / 2);
      m = Math.max(s.x + 10, Math.min(d.x - 10, m));
      return simplify([S, [m, s.y], [m, d.y], D]);
    }
    // backwards: loop around below
    var yb = Math.max(s.y, d.y) + 40;
    return simplify([S, [s.x + 20, s.y], [s.x + 20, yb], [d.x - 20, yb], [d.x - 20, d.y], D]);
  }
  function orthoJoin(pts, firstH, lastH) {
    // insert elbows so that every segment is horizontal or vertical
    var out = [pts[0]];
    for (var i = 1; i < pts.length; i++) {
      var a = out[out.length - 1], b = pts[i];
      if (Math.abs(a[0] - b[0]) > 0.01 && Math.abs(a[1] - b[1]) > 0.01) {
        var last = i === pts.length - 1;
        if (last && lastH) out.push([a[0], b[1]]);
        else if (last && !lastH) out.push([b[0], a[1]]);
        else if (i === 1 && firstH) out.push([b[0], a[1]]);
        else out.push([b[0], a[1]]);
      }
      out.push(b);
    }
    return simplify(out);
  }
  // full point list of a wire (absolute coordinates), driver end first
  function wirePoints(w, byId, hint) {
    var r = resolveWire(w, byId);
    if (!r) return null;
    var pts = (w.points || []).map(function (p) { return [+p[0], +p[1]]; });
    if (r.reversed) pts.reverse();
    var S = [r.src.x, r.src.y], D = [r.dst.x, r.dst.y];
    var lastH = r.dst.side === 'L' || r.dst.side === 'R';
    if (w.tap && pts.length) return { pts: orthoJoin(pts.concat([D]), true, lastH), src: r.src, dst: r.dst, tap: true };
    if (!pts.length) return { pts: autoRoute(r.src, r.dst, hint), src: r.src, dst: r.dst };
    return { pts: orthoJoin([S].concat(pts, [D]), true, lastH), src: r.src, dst: r.dst };
  }

  // junction dots: points where 3 or more wire pieces of the same net meet
  function junctions(paths) {
    var byNet = {}, dots = [];
    paths.forEach(function (p) { if (p && p.pts) (byNet[p.net] = byNet[p.net] || []).push(p); });
    Object.keys(byNet).forEach(function (net) {
      var segs = [], pts = {}, k;
      function key(x, y) { return Math.round(x * 2) / 2 + ',' + Math.round(y * 2) / 2; }
      byNet[net].forEach(function (p) {
        for (var i = 0; i + 1 < p.pts.length; i++) {
          var a = p.pts[i], b = p.pts[i + 1];
          if (Math.abs(a[0] - b[0]) > 0.01 && Math.abs(a[1] - b[1]) > 0.01) continue; // diagonal: ignore
          segs.push([a, b]); pts[key(a[0], a[1])] = a; pts[key(b[0], b[1])] = b;
        }
      });
      var pieces = {}, deg = {};
      segs.forEach(function (s) {
        var a = s[0], b = s[1], horiz = Math.abs(a[1] - b[1]) < 0.01, lo, hi, cuts = [];
        if (horiz) { lo = Math.min(a[0], b[0]); hi = Math.max(a[0], b[0]); } else { lo = Math.min(a[1], b[1]); hi = Math.max(a[1], b[1]); }
        if (hi - lo < 0.01) return;
        cuts.push(lo, hi);
        for (k in pts) {
          var p = pts[k];
          if (horiz && Math.abs(p[1] - a[1]) < 0.01 && p[0] > lo + 0.01 && p[0] < hi - 0.01) cuts.push(p[0]);
          if (!horiz && Math.abs(p[0] - a[0]) < 0.01 && p[1] > lo + 0.01 && p[1] < hi - 0.01) cuts.push(p[1]);
        }
        cuts.sort(function (u, v) { return u - v; });
        for (var j = 0; j + 1 < cuts.length; j++) {
          if (cuts[j + 1] - cuts[j] < 0.01) continue;
          var p1 = horiz ? key(cuts[j], a[1]) : key(a[0], cuts[j]), p2 = horiz ? key(cuts[j + 1], a[1]) : key(a[0], cuts[j + 1]);
          var pk = p1 + '|' + p2;
          if (pieces[pk]) continue;
          pieces[pk] = 1; deg[p1] = (deg[p1] || 0) + 1; deg[p2] = (deg[p2] || 0) + 1;
        }
      });
      for (k in deg) if (deg[k] >= 3) { var xy = k.split(','); dots.push([+xy[0], +xy[1], net]); }
    });
    return dots;
  }

  // ------------------------------------------------------------------ circuit auto-layout
  function hasPositions(net) {
    var cs = net.components || [];
    return cs.length > 0 && cs.every(function (c) { return isFinite(parseFloat(c.x)) && isFinite(parseFloat(c.y)); });
  }
  function layoutCircuit(netIn) {
    var net = JSON.parse(JSON.stringify(netIn));
    var comps = net.components || [], wires = net.wires || [];
    var byId = byIdMap(net), geo = {};
    comps.forEach(function (c) { geo[c.id] = compGeom(c); c.x = 0; c.y = 0; });
    // edges (driver -> reader)
    var edges = [];
    wires.forEach(function (w) {
      var r = resolveWire(w, byId);
      if (!r || r.src.dir !== 'out' || r.dst.dir !== 'in') return;
      edges.push({ w: w, s: r.src.comp, sp: r.src.pin, d: r.dst.comp, dp: r.dst.pin, key: r.src.key });
      w.from = r.src.key; w.to = r.dst.key; delete w.points; delete w.tap;
    });
    // ranks: longest path, cycles broken by DFS
    var preds = {}, rank = {}, state = {};
    comps.forEach(function (c) { preds[c.id] = []; });
    edges.forEach(function (e) { if (e.s !== e.d) preds[e.d].push(e.s); });
    function rk(id) {
      if (rank[id] !== undefined) return rank[id];
      var t = T(byId[id]);
      if (t === 'IN' || t === 'CONST') return (rank[id] = 0);
      if (state[id] === 1) return 0;
      state[id] = 1;
      var r = 0;
      preds[id].forEach(function (p) { if (state[p] === 1) return; r = Math.max(r, rk(p) + 1); });
      if (!preds[id].length) r = 1;
      state[id] = 2;
      return (rank[id] = Math.max(1, r));
    }
    var maxR = 0;
    comps.forEach(function (c) { if (T(c) !== 'OUT') { rk(c.id); maxR = Math.max(maxR, rank[c.id]); } });
    comps.forEach(function (c) { if (T(c) === 'OUT') rank[c.id] = maxR + 1; });
    // constants sit just before their first reader
    comps.forEach(function (c) {
      if (T(c) !== 'CONST') return;
      var m = Infinity; edges.forEach(function (e) { if (e.s === c.id) m = Math.min(m, rank[e.d]); });
      if (m !== Infinity) rank[c.id] = Math.max(0, m - 1);
    });
    var R = maxR + 1;
    // control inputs (MUX select/enable, DEC enable) fed straight from an input or constant are drawn the Mano way:
    // the source sits below everything and its wire runs underneath, then up (or in) to the pin
    var ctrlSrc = {};
    edges.forEach(function (e) {
      var dt = T(byId[e.d]), side = geo[e.d].pins[e.dp].side;
      e.ctrlPin = (dt === 'MUX' && (side === 'B' || side === 'T')) || (dt === 'DEC' && e.dp === 'en');
    });
    comps.forEach(function (c) {
      var t = T(c); if (t !== 'IN' && t !== 'CONST') return;
      var mine = edges.filter(function (e) { return e.s === c.id; });
      if (mine.length && mine.every(function (e) { return e.ctrlPin; })) { ctrlSrc[c.id] = true; mine.forEach(function (e) { e.ctrl = true; }); }
    });
    // nodes per rank; dummy lane nodes for long edges (shared per driving pin)
    var ranks = [], nodes = {}, i, r;
    for (r = 0; r <= R; r++) ranks.push([]);
    comps.forEach(function (c) {
      var g = geo[c.id], top = 0, bottom = 0;
      Object.keys(g.pins).forEach(function (pn) {
        var p = g.pins[pn];
        if (p.side === 'B') bottom = Math.max(bottom, 10 * (1 + selIndex(c, pn)) + 10);
        if (p.side === 'T') top = Math.max(top, 30);
      });
      var n = { id: c.id, comp: c, rank: rank[c.id], top: top, h: g.h, bottom: bottom, y: 0 };
      nodes[c.id] = n;
      if (!ctrlSrc[c.id]) ranks[n.rank].push(n);
    });
    edges.forEach(function (e) {
      e.chain = [nodes[e.s]];
      if (e.ctrl) return;
      if (rank[e.d] <= rank[e.s]) { e.back = true; return; }
      for (var q = rank[e.s] + 1; q < rank[e.d]; q++) {
        var id = '~' + e.key + '@' + q;
        if (!nodes[id]) { nodes[id] = { id: id, dummy: true, key: e.key, rank: q, top: 0, h: 0, bottom: 0, y: 0 }; ranks[q].push(nodes[id]); }
        e.chain.push(nodes[id]);
      }
      e.chain.push(nodes[e.d]);
    });
    function selIndex(c, pn) { var g = compGeom(c), list = Object.keys(g.pins).filter(function (k) { return g.pins[k].side === 'B'; }); list.sort(function (a, b) { return g.pins[a].x - g.pins[b].x; }); return list.indexOf(pn); }
    function pinOff(n, pn) { return n.dummy ? 0 : n.top + geo[n.id].pins[pn].y; }
    // y of the point where an edge enters node n (chain index j) / leaves it
    function entryY(e, j) {
      var n = e.chain[j];
      if (n.dummy) return n.y;
      var p = geo[n.id].pins[e.dp];
      if (p.side === 'B') return n.y + n.top + p.y + 10 * (1 + selIndex(n.comp, e.dp));
      if (p.side === 'T') return n.y + n.top - 20;
      return n.y + n.top + p.y;
    }
    function exitY(e, j) { var n = e.chain[j]; return n.dummy ? n.y : n.y + pinOff(n, e.sp); }
    var inc = {}, out = {};
    Object.keys(nodes).forEach(function (k) { inc[k] = []; out[k] = []; });
    edges.forEach(function (e) {
      if (e.back || e.ctrl) return;
      for (var j = 0; j + 1 < e.chain.length; j++) { inc[e.chain[j + 1].id].push({ e: e, j: j + 1 }); out[e.chain[j].id].push({ e: e, j: j }); }
    });
    function gap(a, b) {
      if (a.dummy && b.dummy) return a.key === b.key ? 0 : 10;
      if (a.dummy || b.dummy) return 20;
      var ta = T(a.comp), tb = T(b.comp);
      if ((ta === 'IN' || ta === 'CONST') && (tb === 'IN' || tb === 'CONST')) return 20;
      if (ta === 'OUT' && tb === 'OUT') return 20;
      return 30;
    }
    function hh(n) { return n.top + n.h + n.bottom; }
    // isotonic placement (pool adjacent violators): minimize sum w*(y - desired)^2 keeping order + gaps
    function place(list, desired, weight) {
      var off = [], o = 0;
      for (var q = 0; q < list.length; q++) { if (q > 0) o += hh(list[q - 1]) + gap(list[q - 1], list[q]); off.push(o); }
      var blocks = [];
      for (q = 0; q < list.length; q++) {
        var b = { sum: (desired[q] - off[q]) * weight[q], w: weight[q], n: 1 };
        blocks.push(b);
        while (blocks.length > 1) {
          var A = blocks[blocks.length - 2], B = blocks[blocks.length - 1];
          if (A.sum / A.w <= B.sum / B.w) break;
          A.sum += B.sum; A.w += B.w; A.n += B.n; blocks.pop();
        }
      }
      var idx = 0;
      blocks.forEach(function (bk) { var z = bk.sum / bk.w; for (var u = 0; u < bk.n; u++) { list[idx].y = snap10(z + off[idx]); idx++; } });
      // fix rounding overlaps
      for (q = 1; q < list.length; q++) { var minY = list[q - 1].y + hh(list[q - 1]) + gap(list[q - 1], list[q]); if (list[q].y < minY) list[q].y = minY; }
    }
    // initial: rank 0 stacked in given order
    var y0 = 0;
    ranks[0].sort(function (a, b) { return comps.indexOf(a.comp) - comps.indexOf(b.comp); });
    ranks[0].forEach(function (n, q) { if (q) y0 += gap(ranks[0][q - 1], n); n.y = y0; y0 += hh(n); });
    function forward(sortIt) {
      for (var q = 1; q <= R; q++) {
        var list = ranks[q];
        list.forEach(function (n, ix) {
          var ys = [];
          inc[n.id].forEach(function (it) { ys.push(exitY(it.e, it.j - 1) - (entryY(it.e, it.j) - n.y)); });
          // a node with no inputs (a constant) lines up with what it feeds instead
          if (!ys.length) out[n.id].forEach(function (it) { ys.push(entryY(it.e, it.j + 1) - (exitY(it.e, it.j) - n.y)); });
          n.des = ys.length ? ys.reduce(function (a, b) { return a + b; }, 0) / ys.length : n.y;
          n.ix = ix;
        });
        if (sortIt) {
          // ties (e.g. a signal and its complement leaving the same input) go in the order of what they feed
          list.forEach(function (n) {
            var ds = out[n.id].map(function (it) { return entryY(it.e, it.j + 1); });
            n.down = ds.length ? ds.reduce(function (a, b) { return a + b; }, 0) / ds.length : 0;
          });
          list.sort(function (a, b) {
            var d = (a.des + hh(a) / 2) - (b.des + hh(b) / 2);
            return (Math.abs(d) > 5 ? d : 0) || a.down - b.down || a.ix - b.ix;
          });
        }
        place(list, list.map(function (n) { return n.des; }), list.map(function (n) { return n.dummy ? 0.5 : 1; }));
      }
    }
    function backward(from) {
      for (var q = from; q >= 0; q--) {
        var list = ranks[q];
        list.forEach(function (n) {
          var ys = [];
          out[n.id].forEach(function (it) { ys.push(entryY(it.e, it.j + 1) - (exitY(it.e, it.j) - n.y)); });
          n.des = ys.length ? ys.reduce(function (a, b) { return a + b; }, 0) / ys.length : n.y;
        });
        place(list, list.map(function (n) { return n.des; }), list.map(function () { return 1; }));
      }
    }
    forward(true); backward(0); forward(true); backward(0); forward(false);
    // commutative gates: order input pins by source height to avoid crossings
    comps.forEach(function (c) {
      if (!GATE[T(c)] || (c.neg && c.neg.length) || (c.invert && c.invert.length)) return;
      var ins = [];
      edges.forEach(function (e) { if (!e.back && e.d === c.id) ins.push(e); });
      if (ins.length < 2) return;
      var used = ins.map(function (e) { return e.dp; }).sort(function (a, b) { return int(a.slice(2), 0) - int(b.slice(2), 0); });
      ins.sort(function (a, b) { return exitY(a, a.chain.length - 2) - exitY(b, b.chain.length - 2); });
      ins.forEach(function (e, q) { e.dp = used[q]; e.w.to = c.id + '.' + used[q]; });
    });
    forward(false); backward(0); forward(false);
    // control sources: stacked under everything, the one feeding the leftmost pin on top (no crossings)
    var floorY = 0;
    Object.keys(nodes).forEach(function (k) { var n = nodes[k]; if (!n.dummy && !ctrlSrc[k]) floorY = Math.max(floorY, n.y + hh(n)); });
    var ctrlList = Object.keys(ctrlSrc).map(function (k) { return nodes[k]; });
    function ctrlKey(n) {
      var best = Infinity;
      edges.forEach(function (e) {
        if (e.s !== n.id) return;
        var d = nodes[e.d], p = geo[e.d].pins[e.dp];
        best = Math.min(best, (d.y + 1) * 1e-6 + (rank[e.d] * 1000 + p.x) * (p.side === 'B' ? 1 : 0.999) - (p.side === 'L' ? 500 : 0));
      });
      return best;
    }
    ctrlList.sort(function (a, b) { return ctrlKey(a) - ctrlKey(b) || comps.indexOf(a.comp) - comps.indexOf(b.comp); });
    ctrlList.forEach(function (n, q) { n.y = snap10(floorY + 20 + 30 * q); });
    // x: column widths, channels with tracks
    var colX = [0], colW = [];
    for (r = 0; r <= R; r++) colW.push(Math.max(0, Math.max.apply(null, ranks[r].map(function (n) { return n.dummy ? 0 : geo[n.id].w; }).concat([0]))));
    var channels = [];
    for (r = 0; r < R; r++) {
      var segs = {};
      edges.forEach(function (e) {
        if (e.back || e.ctrl) return;
        for (var j = 0; j + 1 < e.chain.length; j++) {
          if (e.chain[j].rank !== r) continue;
          var sg = segs[e.key] || (segs[e.key] = { key: e.key, sy: exitY(e, j), ys: [] });
          sg.ys.push(entryY(e, j + 1));
        }
      });
      var list = Object.keys(segs).map(function (k) { return segs[k]; }).filter(function (sg) {
        sg.lo = Math.min.apply(null, sg.ys.concat([sg.sy])); sg.hi = Math.max.apply(null, sg.ys.concat([sg.sy]));
        return sg.hi - sg.lo > 0.01;
      });
      list.forEach(function (sg) {
        var down = 0; sg.ys.forEach(function (y) { down += y > sg.sy ? 1 : -1; });
        sg.down = down >= 0;
      });
      var downs = list.filter(function (s) { return s.down; }).sort(function (a, b) { return a.sy - b.sy; });
      var ups = list.filter(function (s) { return !s.down; }).sort(function (a, b) { return b.sy - a.sy; });
      var tracks = [];
      downs.concat(ups).forEach(function (sg) {
        for (var t = 0; ; t++) {
          if (!tracks[t]) tracks[t] = [];
          var clash = tracks[t].some(function (o) { return !(sg.hi + 10 <= o.lo || o.hi + 10 <= sg.lo); });
          if (!clash) { tracks[t].push(sg); sg.track = t; break; }
        }
      });
      channels.push({ segs: segs, n: tracks.length });
      colX.push(colX[r] + colW[r] + 30 + 10 * Math.max(1, tracks.length));
    }
    for (r = 0; r <= R; r++) ranks[r].forEach(function (n) { if (!n.dummy) { n.comp.x = colX[r]; n.comp.y = n.y + n.top; } });
    ctrlList.forEach(function (n) { n.comp.x = colX[n.rank]; n.comp.y = n.y + n.top; });
    // OUT pins and IN pins: keep wires short (OUT right after the widest column is fine)
    function trackX(r, t) { return colX[r + 1] - 20 - 10 * t; }
    var maxY = 0;
    comps.forEach(function (c) { maxY = Math.max(maxY, c.y + geo[c.id].h); });
    var backN = 0, ctrlIn = {};
    function blocked(x0, y0, x1, y1, except) {
      var lx = Math.min(x0, x1), hx = Math.max(x0, x1), ly = Math.min(y0, y1), hy = Math.max(y0, y1);
      return comps.some(function (c) {
        if (c.id === except || ctrlSrc[c.id]) return false;
        var b = { x0: c.x, y0: c.y, x1: c.x + geo[c.id].w, y1: c.y + geo[c.id].h };
        return lx < b.x1 - 1 && hx > b.x0 + 1 && ly < b.y1 - 1 && hy > b.y0 + 1;
      });
    }
    edges.forEach(function (e) {
      var pts = [];
      if (e.ctrl) {
        var cs = pinAbs(byId[e.s], e.sp), cd = pinAbs(byId[e.d], e.dp), dc = byId[e.d], cp;
        if (cd.side === 'B') cp = [[cd.x, cs.y]];
        else if (cd.side === 'L') {
          var kk = ctrlIn[e.d] = (ctrlIn[e.d] || 0) + 1, xl = cd.x - 10 * kk;
          cp = [[xl, cs.y], [xl, cd.y]];
        } else { // MUX enable on top: run underneath, up the left side, over the top
          var xt = dc.x - 20, yt = dc.y - 20;
          cp = [[xt, cs.y], [xt, yt], [cd.x, yt]];
        }
        var prev = [cs.x, cs.y], ok = true;
        cp.concat([[cd.x, cd.y]]).forEach(function (q) { if (blocked(prev[0], prev[1], q[0], q[1], null)) ok = false; prev = q; });
        if (ok) e.w.points = cp; // else: the obstacle-avoiding router finds a way
        return;
      }
      if (e.back) {
        var s = pinAbs(byId[e.s], e.sp), d = pinAbs(byId[e.d], e.dp), yb = maxY + 30 + 10 * backN++;
        pts = [[s.x + 10 + 10 * backN, s.y], [s.x + 10 + 10 * backN, yb], [d.x - 10 - 10 * backN, yb], [d.x - 10 - 10 * backN, d.y]];
        e.w.points = pts; return;
      }
      for (var j = 0; j + 1 < e.chain.length; j++) {
        var rr = e.chain[j].rank, sg = channels[rr].segs[e.key], ya = exitY(e, j), yb2 = entryY(e, j + 1);
        if (sg && sg.track !== undefined && Math.abs(ya - yb2) > 0.01) { var tx = trackX(rr, sg.track); pts.push([tx, ya], [tx, yb2]); }
        else if (sg && sg.track !== undefined && sg.ys.length > 1) { /* straight member of a fan-out */ }
      }
      var dn = e.chain[e.chain.length - 1], dp = geo[dn.id].pins[e.dp];
      if (dp.side === 'B' || dp.side === 'T') { var ly = entryY(e, e.chain.length - 1); pts.push([dn.comp.x + dp.x, ly]); }
      if (pts.length) e.w.points = pts;
    });
    net.layout = { auto: true };
    return net;
  }

  // ------------------------------------------------------------------ component drawing
  function pathAttrs(extra) {
    var a = { fill: COL.fill, stroke: COL.ink, 'stroke-width': 1.3, 'stroke-linejoin': 'round' };
    for (var k in extra) a[k] = extra[k];
    return a;
  }
  function bubble(g, cx, cy, st) { el('circle', { cx: rd(cx), cy: rd(cy), r: 3.5, fill: '#fff', stroke: st || COL.ink, 'stroke-width': 1.2 }, g); }
  function line(g, x1, y1, x2, y2, st, sw) { return el('line', { x1: rd(x1), y1: rd(y1), x2: rd(x2), y2: rd(y2), stroke: st || COL.wire, 'stroke-width': sw || 1.2, 'stroke-linecap': 'square' }, g); }
  function orBackX(x0, k, yt, S, y) { var t = (y - yt) / S; if (t < 0 || t > 1) return x0; return x0 + 2 * t * (1 - t) * k; }

  function drawGate(g, c, geom, o) {
    var t = T(c), d = geom.gate, n = gateN(c), H = d.H, S = d.S, yt = (H - S) / 2, yb = yt + S, ym = H / 2;
    var inv = t === 'NAND' || t === 'NOR' || t === 'XNOR', isOr = t === 'OR' || t === 'NOR' || t === 'XOR' || t === 'XNOR';
    var isX = t === 'XOR' || t === 'XNOR', x0 = 10, x1 = 10 + d.BW, neg = c.invert || c.neg || [];
    var k = S * 0.26, bx = isX ? x0 + 7 : x0;
    var stroke = o.stroke || COL.ink;
    // input stubs
    for (var i = 0; i < n; i++) {
      var py = n === 1 ? ym : 10 + 20 * i, ex = isOr ? orBackX(x0, k, yt, S, py) : x0;
      if (neg.indexOf(i) >= 0) { line(g, 0, py, ex - 7, py, o.pinStroke && o.pinStroke['in' + i]); bubble(g, ex - 3.5, py, stroke); }
      else line(g, 0, py, ex, py, o.pinStroke && o.pinStroke['in' + i]);
    }
    if (yt > 0) { line(g, x0, 0 + 10, x0, yt, stroke, 1.3); line(g, x0, yb, x0, H - 10, stroke, 1.3); }
    var p;
    if (isOr) {
      var w = x1 - bx;
      p = 'M' + bx + ',' + yt + ' C' + rd(bx + 0.5 * w) + ',' + yt + ' ' + rd(bx + 0.86 * w) + ',' + rd(yt + 0.16 * S) + ' ' + x1 + ',' + ym +
        ' C' + rd(bx + 0.86 * w) + ',' + rd(yb - 0.16 * S) + ' ' + rd(bx + 0.5 * w) + ',' + yb + ' ' + bx + ',' + yb +
        ' Q' + rd(bx + k) + ',' + ym + ' ' + bx + ',' + yt + ' Z';
      el('path', pathAttrs({ d: p, stroke: stroke, fill: o.fill || COL.fill }), g);
      if (isX) el('path', { d: 'M' + x0 + ',' + yt + ' Q' + rd(x0 + k) + ',' + ym + ' ' + x0 + ',' + yb, fill: 'none', stroke: stroke, 'stroke-width': 1.3 }, g);
    } else {
      var rr = S / 2;
      p = 'M' + x0 + ',' + yt + ' H' + (x1 - rr) + ' A' + rr + ',' + rr + ' 0 0 1 ' + (x1 - rr) + ',' + yb + ' H' + x0 + ' Z';
      el('path', pathAttrs({ d: p, stroke: stroke, fill: o.fill || COL.fill }), g);
    }
    if (inv) { bubble(g, x1 + 3.5, ym, stroke); line(g, x1 + 7, ym, d.W, ym, o.pinStroke && o.pinStroke.out); }
    else line(g, x1, ym, d.W, ym, o.pinStroke && o.pinStroke.out);
    if (c.label) text(g, x1 + 4, ym - 6, c.label, { size: 13 });
  }

  function blockBox(g, x0, y0, x1, y1, o) {
    return el('rect', pathAttrs({ x: x0, y: y0, width: x1 - x0, height: y1 - y0, stroke: o.stroke || COL.ink, fill: o.fill || COL.fill }), g);
  }
  function pinLabel(g, x, y, s, anchor) { text(g, x, y + 4, s, { size: 11, anchor: anchor }); }
  function stubs(g, geom, o, bodyL, bodyR) {
    Object.keys(geom.pins).forEach(function (pn) {
      var p = geom.pins[pn], st = o.pinStroke && o.pinStroke[pn];
      if (p.side === 'L') line(g, p.x, p.y, bodyL, p.y, st);
      else if (p.side === 'R') line(g, bodyR, p.y, p.x, p.y, st);
      else if (p.side === 'T') line(g, p.x, p.y, p.x, 10, st);
      else if (p.side === 'B') line(g, p.x, geom.h - 10, p.x, p.y, st);
    });
  }
  var BLOCK_PIN_LABELS = {
    HA: { a: 'A', b: 'B', s: 'S', c: 'C' }, FA: { a: 'A', b: 'B', cin: 'C_in', s: 'S', cout: 'C_out' },
    DFF: { d: 'D', q: 'Q', qn: "Q'" }, TFF: { t: 'T', q: 'Q', qn: "Q'" }, JKFF: { j: 'J', k: 'K', q: 'Q', qn: "Q'" },
    SRLATCH: { s: 'S', r: 'R', q: 'Q', qn: "Q'" }, DLATCH: { d: 'D', en: 'En', q: 'Q', qn: "Q'" }
  };

  function drawComp(parent, c, o) {
    o = o || {};
    var t = T(c), geom = compGeom(c);
    var g = el('g', { transform: 'translate(' + rd(+c.x || 0) + ',' + rd(+c.y || 0) + ')', 'data-id': c.id }, parent);
    var stroke = o.stroke || COL.ink;
    if (GATE[t]) { drawGate(g, c, geom, o); return g; }
    switch (t) {
      case 'IN': {
        if (geom.down) { line(g, 10, 20, 10, 40, o.pinStroke && o.pinStroke.out); text(g, 10, 15, c.name !== undefined ? c.name : c.id, { size: 15, anchor: 'middle' }); break; }
        line(g, 20, 10, 40, 10, o.pinStroke && o.pinStroke.out);
        text(g, 16, 15, c.name !== undefined ? c.name : c.id, { size: 15, anchor: 'end' });
        break;
      }
      case 'OUT': {
        if (geom.down) {
          line(g, 10, 0, 10, 22, o.pinStroke && o.pinStroke['in']);
          el('path', { d: 'M6,15 L10,23 L14,15 Z', fill: COL.ink }, g);
          text(g, 10, 38, c.name !== undefined ? c.name : c.id, { size: 15, anchor: 'middle' });
          break;
        }
        line(g, 0, 10, 20, 10, o.pinStroke && o.pinStroke['in']);
        text(g, 24, 15, c.name !== undefined ? c.name : c.id, { size: 15 });
        break;
      }
      case 'CONST': {
        el('rect', { x: 4, y: 1, width: 18, height: 18, rx: 2, fill: '#fff', stroke: stroke, 'stroke-width': 1.1 }, g);
        text(g, 13, 15, String(+c.value ? 1 : 0), { size: 14, anchor: 'middle', plain: true });
        line(g, 22, 10, 40, 10, o.pinStroke && o.pinStroke.out);
        break;
      }
      case 'NOT': case 'BUF': {
        line(g, 0, 10, 10, 10, o.pinStroke && o.pinStroke['in']);
        el('path', pathAttrs({ d: 'M10,-1 L34,10 L10,21 Z', stroke: stroke, fill: o.fill || COL.fill }), g);
        if (t === 'NOT') { bubble(g, 37.5, 10, stroke); line(g, 41, 10, 50, 10, o.pinStroke && o.pinStroke.out); }
        else line(g, 34, 10, 50, 10, o.pinStroke && o.pinStroke.out);
        if (c.label) text(g, 36, 1, c.label, { size: 13 });
        break;
      }
      case 'TRI': {
        line(g, 0, 20, 10, 20, o.pinStroke && o.pinStroke['in']);
        el('path', pathAttrs({ d: 'M10,8 L36,20 L10,32 Z', stroke: stroke, fill: o.fill || COL.fill }), g);
        var yTop = 8 + 12 * (10 / 26);
        if (c.active === 'low') { line(g, 20, 0, 20, yTop - 7, o.pinStroke && o.pinStroke.en); bubble(g, 20, yTop - 3.5, stroke); }
        else line(g, 20, 0, 20, yTop, o.pinStroke && o.pinStroke.en);
        line(g, 36, 20, 50, 20, o.pinStroke && o.pinStroke.out);
        if (c.label) text(g, 38, 12, c.label, { size: 13 });
        break;
      }
      case 'HA': case 'FA': case 'DFF': case 'TFF': case 'JKFF': case 'SRLATCH': case 'DLATCH': {
        blockBox(g, 10, 10, geom.w - 10, geom.h - 10, o);
        stubs(g, geom, o, 10, geom.w - 10);
        var labs = BLOCK_PIN_LABELS[t];
        Object.keys(geom.pins).forEach(function (pn) {
          var p = geom.pins[pn];
          if (pn === 'clk') {
            el('path', { d: 'M10,' + (p.y - 6) + ' L19,' + p.y + ' L10,' + (p.y + 6), fill: 'none', stroke: stroke, 'stroke-width': 1.2 }, g);
            if (c.edge === 'neg') { line(g, 0, p.y, 3, p.y); bubble(g, 6.5, p.y, stroke); }
            return;
          }
          if (labs && labs[pn]) {
            if (p.side === 'T') text(g, p.x, 24, labs[pn], { size: 11, anchor: 'middle' });
            else if (p.side === 'B') text(g, p.x, geom.h - 14, labs[pn], { size: 11, anchor: 'middle' });
            else pinLabel(g, p.side === 'L' ? 14 : geom.w - 14, p.y, labs[pn], p.side === 'L' ? 'start' : 'end');
          }
        });
        var title = t === 'HA' || t === 'FA' ? t : (t === 'SRLATCH' ? 'SR' : t === 'DLATCH' ? 'D latch' : '');
        if (title) text(g, geom.w / 2, geom.h / 2 + (geom.down ? 6 : 5), title, { size: t === 'DLATCH' ? 11 : 15, anchor: 'middle', italic: true, plain: true });
        if (c.label) text(g, geom.w / 2, -2, c.label, { size: 13, anchor: 'middle' });
        break;
      }
      case 'MUX': {
        var bodyH = geom.bodyH, x0 = 10, x1 = geom.w - 10, y0 = 10, y1 = 10 + bodyH, ins = 16;
        el('path', pathAttrs({ d: 'M' + x0 + ',' + y0 + ' L' + x1 + ',' + (y0 + ins) + ' L' + x1 + ',' + (y1 - ins) + ' L' + x0 + ',' + y1 + ' Z', stroke: stroke, fill: o.fill || COL.fill }), g);
        Object.keys(geom.pins).forEach(function (pn) {
          var p = geom.pins[pn], st = o.pinStroke && o.pinStroke[pn];
          if (p.side === 'L') { line(g, 0, p.y, x0, p.y, st); pinLabel(g, 14, p.y, 'I' + pn.slice(1), 'start'); }
          else if (p.side === 'R') { line(g, x1, p.y, p.x, p.y, st); pinLabel(g, x1 - 4, p.y, 'Y', 'end'); }
          else if (p.side === 'B') {
            var ye = y1 - ins * (p.x - x0) / (x1 - x0);
            line(g, p.x, p.y, p.x, ye, st); text(g, p.x + 3, Math.max(ye + 11, p.y - 1), 'S' + pn.slice(1), { size: 10, anchor: 'start' });
          } else if (p.side === 'T') {
            var yt2 = y0 + ins * (p.x - x0) / (x1 - x0);
            line(g, p.x, 0, p.x, yt2, st); text(g, p.x, yt2 + 13, 'E', { size: 10, anchor: 'middle' });
          }
        });
        text(g, (x0 + x1) / 2 - 2, y0 + bodyH / 2 + 5, muxSize(c) + '×1', { size: 12, anchor: 'middle', plain: true, family: SERIF });
        text(g, (x0 + x1) / 2 - 2, y0 + bodyH / 2 + 19, 'MUX', { size: 10, anchor: 'middle', plain: true, family: SANS });
        if (c.label) text(g, geom.w / 2, -4, c.label, { size: 13, anchor: 'middle' });
        break;
      }
      case 'DEC': case 'ENC': case 'ADD4': {
        blockBox(g, 10, 10, geom.w - 10, geom.h - 10, o);
        stubs(g, geom, o, 10, geom.w - 10);
        Object.keys(geom.pins).forEach(function (pn) {
          var p = geom.pins[pn], lab;
          if (t === 'DEC') lab = pn === 'en' ? 'E' : pn.toUpperCase();
          else if (t === 'ENC') lab = pn === 'v' ? 'V' : pn.charAt(0) === 'd' ? 'D' + pn.slice(1) : pn;
          else lab = pn === 'cin' ? 'C_0' : pn === 'cout' ? 'C_4' : pn.toUpperCase();
          pinLabel(g, p.side === 'L' ? 14 : geom.w - 14, p.y, lab, p.side === 'L' ? 'start' : 'end');
          if (t === 'DEC' && pn === 'en' && decEnable(c) === 'low') { bubble(g, 6.5, p.y, stroke); }
        });
        var cap = t === 'DEC' ? decN(c) + '×' + (1 << decN(c)) : t === 'ENC' ? encN(c) + '×' + (encN(c) === 8 ? 3 : 2) : '4-bit';
        var cap2 = t === 'DEC' ? 'decoder' : t === 'ENC' ? 'priority' : 'adder';
        text(g, geom.w / 2 + 3, geom.h / 2, cap, { size: 12, anchor: 'middle', plain: true });
        text(g, geom.w / 2 + 3, geom.h / 2 + 14, cap2, { size: 10, anchor: 'middle', plain: true, family: SANS });
        if (c.label) text(g, geom.w / 2, 4, c.label, { size: 13, anchor: 'middle' });
        break;
      }
      default:
        el('rect', { x: 0, y: 0, width: geom.w, height: geom.h, fill: '#fee', stroke: COL.bad }, g);
        text(g, 4, 24, String(c.type), { size: 11, plain: true });
    }
    return g;
  }

  function compBounds(c) {
    var g = compGeom(c), x = +c.x || 0, y = +c.y || 0, b = { x0: x, y0: y - 4, x1: x + g.w, y1: y + g.h + 2 }, t = T(c);
    var nmw = (t === 'IN' || t === 'OUT') ? mathTextW(c.name !== undefined ? c.name : c.id, 15) : 0;
    if (g.down && (t === 'IN' || t === 'OUT')) { b.x0 = Math.min(x, x + 10 - nmw / 2); b.x1 = Math.max(x + 20, x + 10 + nmw / 2); }
    else if (t === 'IN') b.x0 = x + 14 - nmw;
    else if (t === 'OUT') b.x1 = x + 26 + nmw;
    if (c.label) { b.x1 = Math.max(b.x1, x + g.w + mathTextW(c.label, 13)); b.y0 -= 14; }
    return b;
  }

  // draw a whole netlist into group g; returns {paths, dots}
  function wireColor(v) { return v === 1 ? COL.on : v === 0 ? COL.off : v === 'Z' ? COL.z : COL.unk; }
  // ------------------------------------------------------------------ obstacle-avoiding router (A* on a 10px grid)
  var DIRS = [[1, 0], [0, 1], [-1, 0], [0, -1]]; // R D L U
  var SIDE_OUT = { R: 0, B: 1, L: 2, T: 3 }, SIDE_IN = { L: 0, T: 1, R: 2, B: 3 };
  function Heap() { this.a = []; }
  Heap.prototype.push = function (f, v) {
    var a = this.a; a.push([f, v]); var i = a.length - 1;
    while (i > 0) { var p = (i - 1) >> 1; if (a[p][0] <= a[i][0]) break; var t = a[p]; a[p] = a[i]; a[i] = t; i = p; }
  };
  Heap.prototype.pop = function () {
    var a = this.a, top = a[0], last = a.pop();
    if (a.length) {
      a[0] = last; var i = 0, n = a.length;
      for (;;) { var l = 2 * i + 1, r = l + 1, m = i; if (l < n && a[l][0] < a[m][0]) m = l; if (r < n && a[r][0] < a[m][0]) m = r; if (m === i) break; var t = a[m]; a[m] = a[i]; a[i] = t; i = m; }
    }
    return top;
  };
  function onGrid(v) { return Math.abs(v / 10 - Math.round(v / 10)) < 0.01; }
  function Router(net, byId) {
    var b = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
    (net.components || []).forEach(function (c) { var cb = compBounds(c); b.x0 = Math.min(b.x0, cb.x0); b.y0 = Math.min(b.y0, cb.y0); b.x1 = Math.max(b.x1, cb.x1); b.y1 = Math.max(b.y1, cb.y1); });
    (net.wires || []).forEach(function (w) { (w.points || []).forEach(function (q) { b.x0 = Math.min(b.x0, q[0]); b.y0 = Math.min(b.y0, q[1]); b.x1 = Math.max(b.x1, q[0]); b.y1 = Math.max(b.y1, q[1]); }); });
    this.gx0 = Math.floor(b.x0 / 10) - 8; this.gy0 = Math.floor(b.y0 / 10) - 8;
    this.W = Math.ceil(b.x1 / 10) + 8 - this.gx0 + 1; this.H = Math.ceil(b.y1 / 10) + 8 - this.gy0 + 1;
    var N = this.W * this.H;
    this.ok = N > 0 && N < 90000;
    if (!this.ok) return;
    this.block = new Uint8Array(N); this.hOwn = new Int32Array(N); this.vOwn = new Int32Array(N); this.kOwn = new Int32Array(N);
    this.netIds = {}; this.nNets = 0;
    var self = this;
    (net.components || []).forEach(function (c) {
      var g = compGeom(c), t = T(c), x0 = +c.x, x1 = +c.x + g.w, y0 = +c.y, y1 = +c.y + g.h;
      if (t === 'IN' || t === 'OUT') { var cb2 = compBounds(c); x0 = Math.max(cb2.x0, x0 - 200); x1 = cb2.x1; }
      for (var gx = Math.ceil(x0 / 10); gx <= Math.floor(x1 / 10); gx++) for (var gy = Math.ceil(y0 / 10); gy <= Math.floor(y1 / 10); gy++) self.mark(gx, gy);
    });
  }
  Router.prototype.idx = function (gx, gy) { var x = gx - this.gx0, y = gy - this.gy0; if (x < 0 || y < 0 || x >= this.W || y >= this.H) return -1; return y * this.W + x; };
  Router.prototype.mark = function (gx, gy) { var i = this.idx(gx, gy); if (i >= 0) this.block[i] = 1; };
  Router.prototype.netId = function (key) { if (!this.netIds[key]) this.netIds[key] = ++this.nNets; return this.netIds[key]; };
  Router.prototype.occupy = function (pts, key) {
    var id = this.netId(key), self = this;
    function own(arr, i) { if (i < 0) return; arr[i] = arr[i] === 0 || arr[i] === id ? id : -1; }
    for (var k = 0; k + 1 < pts.length; k++) {
      var a = pts[k], b = pts[k + 1];
      if (!onGrid(a[0]) || !onGrid(a[1]) || !onGrid(b[0]) || !onGrid(b[1])) continue;
      var ax = Math.round(a[0] / 10), ay = Math.round(a[1] / 10), bx = Math.round(b[0] / 10), by = Math.round(b[1] / 10);
      if (ay === by) for (var x = Math.min(ax, bx); x <= Math.max(ax, bx); x++) own(self.hOwn, self.idx(x, ay));
      else if (ax === bx) for (var y = Math.min(ay, by); y <= Math.max(ay, by); y++) own(self.vOwn, self.idx(ax, y));
    }
    pts.forEach(function (p) { if (onGrid(p[0]) && onGrid(p[1])) own(self.kOwn, self.idx(Math.round(p[0] / 10), Math.round(p[1] / 10))); });
  };
  Router.prototype.route = function (s, d, key) {
    if (!this.ok || !onGrid(s.x) || !onGrid(s.y) || !onGrid(d.x) || !onGrid(d.y)) return null;
    var id = this.netId(key), W = this.W, self = this;
    var sx = Math.round(s.x / 10), sy = Math.round(s.y / 10), tx = Math.round(d.x / 10), ty = Math.round(d.y / 10);
    var sdir = SIDE_OUT[s.side] !== undefined ? SIDE_OUT[s.side] : 0, tdir = SIDE_IN[d.side] !== undefined ? SIDE_IN[d.side] : 0;
    var si = this.idx(sx, sy), ti = this.idx(tx, ty);
    if (si < 0 || ti < 0) return null;
    var N = this.W * this.H, best = new Float64Array(N * 4), prev = new Int32Array(N * 4);
    best.fill(Infinity); prev.fill(-1);
    var heap = new Heap(), start = si * 4 + sdir, goal = ti * 4 + tdir;
    best[start] = 0; heap.push(0, start);
    var BEND = 3, budget = 200000;
    while (heap.a.length && budget-- > 0) {
      var top = heap.pop(), st = top[1], g = best[st];
      if (top[0] > g + Math.abs((st >> 2) % W - (ti % W)) + Math.abs(Math.floor((st >> 2) / W) - Math.floor(ti / W)) + 1e-9) continue;
      if (st === goal) break;
      var ci = st >> 2, cd = st & 3, cx = ci % W, cy = (ci - cx) / W;
      for (var nd = 0; nd < 4; nd++) {
        if (nd === ((cd + 2) & 3)) continue;
        if (st === start && nd !== sdir) continue;
        var nx = cx + DIRS[nd][0], ny = cy + DIRS[nd][1];
        if (nx < 0 || ny < 0 || nx >= W || ny >= this.H) continue;
        var ni = ny * W + nx;
        if (this.block[ni] && ni !== ti) continue;
        if (ni === ti && nd !== tdir) continue;
        var horiz = nd === 0 || nd === 2, own = horiz ? this.hOwn[ni] : this.vOwn[ni], cross = horiz ? this.vOwn[ni] : this.hOwn[ni];
        var cost = 1;
        if (own === id) cost = 0.25; else if (own !== 0) cost += 40;
        if (cross !== 0 && cross !== id) cost += 1.5;
        var k = this.kOwn[ni]; if (k !== 0 && k !== id) cost += 30;
        if (nd !== cd) cost += BEND;
        var ns = ni * 4 + nd, ng = g + cost;
        if (ng < best[ns]) {
          best[ns] = ng; prev[ns] = st;
          heap.push(ng + Math.abs(nx - (ti % W)) + Math.abs(ny - Math.floor(ti / W)), ns);
        }
      }
    }
    if (best[goal] === Infinity) return null;
    var cells = [], cur = goal;
    while (cur >= 0) { var c2 = cur >> 2; cells.push([((c2 % W) + this.gx0) * 10, (Math.floor(c2 / W) + this.gy0) * 10]); if (cur === start) break; cur = prev[cur]; }
    cells.reverse();
    cells[0] = [s.x, s.y]; cells[cells.length - 1] = [d.x, d.y];
    var pts = simplify(cells);
    self.occupy(pts, key);
    return pts;
  };

  var pathCache = { key: null, paths: null };
  function computePaths(net, opts) {
    opts = opts || {};
    var byId = byIdMap(net), paths = [];
    var ckey = null;
    if (!opts.fast) {
      try { ckey = JSON.stringify([net.components, net.wires]); } catch (e) { ckey = null; }
      if (ckey && pathCache.key === ckey) return pathCache.paths.map(function (p) { return p && { pts: p.pts.map(function (q) { return q.slice(); }), src: p.src, dst: p.dst, net: p.net, index: p.index, wire: net.wires[p.index], tap: p.tap }; });
    }
    var router = opts.fast ? null : new Router(net, byId), todo = [];
    // one key per electrical net (several tri-state drivers on one bus are one net: shared dots, shared lanes)
    // (the representative is always a driving pin, so editors can still start a branch wire from p.net)
    var parent = {}, drv = {};
    function find(k) { while (parent[k] && parent[k] !== k) { parent[k] = parent[parent[k]] || parent[k]; k = parent[k]; } return k; }
    (net.wires || []).forEach(function (w) { var r = resolveWire(w, byId); if (r) drv[r.src.key] = 1; });
    (net.wires || []).forEach(function (w) {
      var r = resolveWire(w, byId); if (!r) return;
      var a = find(r.src.key), b = find(r.dst.key);
      if (!parent[a]) parent[a] = a; if (!parent[b]) parent[b] = b;
      if (a === b) return;
      var keep = (drv[a] && !drv[b]) ? a : (drv[b] && !drv[a]) ? b : (a < b ? a : b);
      parent[keep === a ? b : a] = keep;
    });
    (net.wires || []).forEach(function (w, i) {
      var p = wirePoints(w, byId);
      if (!p) { paths.push(null); return; }
      p.net = find(p.src.key); p.index = i; p.wire = w;
      paths.push(p);
      if (!(w.points && w.points.length) && router && router.ok) todo.push(p);
      else if (router && router.ok) router.occupy(p.pts, p.net);
    });
    // reserve the short lead-in in front of every pin for its own net, so an earlier wire cannot block the approach
    var OFF = { L: [-1, 0], R: [1, 0], T: [0, -1], B: [0, 1] };
    todo.forEach(function (p) {
      [[p.dst, 2], [p.src, 1]].forEach(function (e) {
        var pin = e[0], d = OFF[pin.side]; if (!d) return;
        router.occupy([[pin.x, pin.y], [pin.x + d[0] * 10 * e[1], pin.y + d[1] * 10 * e[1]]], p.net);
      });
    });
    todo.sort(function (a, b) { return (Math.abs(a.src.x - a.dst.x) + Math.abs(a.src.y - a.dst.y)) - (Math.abs(b.src.x - b.dst.x) + Math.abs(b.src.y - b.dst.y)); });
    todo.forEach(function (p) {
      if (Math.abs(p.src.y - p.dst.y) < 0.01 && p.dst.x > p.src.x && p.dst.side === 'L') {
        // a straight run: keep it straight when nothing is in the way
        var clear = true, gy = Math.round(p.src.y / 10);
        if (onGrid(p.src.x) && onGrid(p.src.y) && onGrid(p.dst.x)) for (var gx = Math.round(p.src.x / 10) + 1; gx < Math.round(p.dst.x / 10); gx++) { var ii = router.idx(gx, gy); if (ii >= 0 && router.block[ii]) { clear = false; break; } }
        if (clear) { router.occupy(p.pts, p.net); return; }
      }
      var r = router.route(p.src, p.dst, p.net);
      if (r) p.pts = r; else router.occupy(p.pts, p.net);
    });
    // tap wires: start on the nearest point of another wire of the same net
    paths.forEach(function (p) {
      if (!p || !p.tap) return;
      var best = null, bd = Infinity, a = p.pts[0];
      paths.forEach(function (q) {
        if (!q || q === p || q.net !== p.net || q.tap) return;
        for (var i = 0; i + 1 < q.pts.length; i++) {
          var u = q.pts[i], v = q.pts[i + 1], cx = Math.max(Math.min(u[0], v[0]), Math.min(Math.max(u[0], v[0]), a[0])), cy = Math.max(Math.min(u[1], v[1]), Math.min(Math.max(u[1], v[1]), a[1]));
          var dd = Math.abs(cx - a[0]) + Math.abs(cy - a[1]);
          if (dd < bd) { bd = dd; best = [cx, cy]; }
        }
      });
      if (best && bd > 0.5) p.pts = orthoJoin([best].concat(p.pts), Math.abs(best[1] - a[1]) < 0.01, true);
      else if (!best) p.pts = orthoJoin([[p.src.x, p.src.y]].concat(p.pts), true, true); // the wire it branched from is gone
    });
    if (ckey) pathCache = { key: ckey, paths: paths.map(function (p) { return p && { pts: p.pts.map(function (q) { return q.slice(); }), src: p.src, dst: p.dst, net: p.net, index: p.index, tap: p.tap }; }) };
    return paths;
  }
  function pathD(pts) { return pts.map(function (p, i) { return (i ? 'L' : 'M') + rd(p[0]) + ',' + rd(p[1]); }).join(' '); }

  function labelKey(t) { return String(t).replace(/[\s′’]/g, '').replace(/'/g, '').toLowerCase().split('').sort().join(''); }
  function drawCircuit(g, net, o) {
    o = o || {};
    // a gate label repeated by a free note: keep the note unless it sits on top of the gate body, then keep the label
    var hiddenNotes = {};
    var dupNote = function (c) {
      var b = compBounds(c), k = labelKey(c.label), gm = compGeom(c), keepLabel = false, found = false;
      (net.notes || []).forEach(function (n, i) {
        if (labelKey(n.text) !== k || !(+n.x > b.x0 - 60 && +n.x < b.x1 + 60 && +n.y > b.y0 - 60 && +n.y < b.y1 + 60)) return;
        found = true;
        var nx0 = +n.x, nx1 = +n.x + mathTextW(n.text, n.size || 14), ny0 = +n.y - 12, ny1 = +n.y + 3;
        if (nx1 > +c.x + 4 && nx0 < +c.x + gm.w + 8 && ny1 > +c.y + 2 && ny0 < +c.y + gm.h - 2) { hiddenNotes[i] = true; keepLabel = true; }
      });
      return found && !keepLabel;
    };
    var paths = computePaths(net, { fast: o.fast }), vals = o.values;
    var wg = el('g', { 'class': 'wires' }, g);
    paths.forEach(function (p, i) {
      if (!p) return;
      var v = vals ? vals.nets[p.net] : undefined, color = vals ? wireColor(v) : COL.wire;
      var selected = o.selWires && o.selWires[i];
      if (o.editor) el('path', { d: pathD(p.pts), fill: 'none', stroke: 'transparent', 'stroke-width': 10, 'data-wire': i, 'class': 'wire-hit' }, wg);
      if (selected) el('path', { d: pathD(p.pts), fill: 'none', stroke: '#93c5fd', 'stroke-width': 6, 'stroke-linejoin': 'round', 'pointer-events': 'none' }, wg);
      el('path', { d: pathD(p.pts), fill: 'none', stroke: color, 'stroke-width': vals && v === 1 ? 2 : 1.3, 'stroke-linejoin': 'miter', 'stroke-dasharray': vals && (v === 'Z' || v === 'X') ? '4 3' : undefined, 'pointer-events': 'none', 'data-wire-line': i }, wg);
    });
    var cg = el('g', { 'class': 'comps' }, g);
    (net.components || []).forEach(function (c) {
      var co = { pinStroke: null };
      if (vals) {
        co.pinStroke = {};
        var gm = compGeom(c);
        Object.keys(gm.pins).forEach(function (pn) { co.pinStroke[pn] = wireColor(vals.nets[c.id + '.' + pn] !== undefined ? vals.nets[c.id + '.' + pn] : vals.pins[c.id + '.' + pn]); });
      }
      if (o.selected && o.selected[c.id]) { co.stroke = COL.sel; co.fill = '#cfe3ff'; }
      if (o.compOpts) { var extra = o.compOpts(c); for (var k in extra) co[k] = extra[k]; }
      if (c.label && dupNote(c)) { c = Object.assign({}, c); delete c.label; } // a free note already says it
      drawComp(cg, c, co);
    });
    var dots = junctions(paths.filter(Boolean));
    var dg = el('g', { 'class': 'dots', 'pointer-events': 'none' }, g);
    dots.forEach(function (d) {
      var color = vals ? wireColor(vals.nets[d[2]]) : COL.wire;
      el('circle', { cx: rd(d[0]), cy: rd(d[1]), r: 3, fill: color }, dg);
    });
    (net.notes || []).forEach(function (n, i) {
      if (hiddenNotes[i] && !o.editor) return;
      var t = text(g, +n.x || 0, +n.y || 0, n.text, { size: n.size || 14 });
      if (o.editor) { t.setAttribute('data-note', i); t.setAttribute('style', 'cursor:move'); if (o.selNotes && o.selNotes[i]) t.setAttribute('fill', COL.sel); }
    });
    return { paths: paths, dots: dots };
  }
  function circuitBounds(net, paths) {
    var b = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
    function add(x, y) { b.x0 = Math.min(b.x0, x); b.y0 = Math.min(b.y0, y); b.x1 = Math.max(b.x1, x); b.y1 = Math.max(b.y1, y); }
    (net.components || []).forEach(function (c) { var cb = compBounds(c); add(cb.x0, cb.y0); add(cb.x1, cb.y1); });
    (paths || []).forEach(function (p) { if (p) p.pts.forEach(function (q) { add(q[0], q[1]); }); });
    (net.notes || []).forEach(function (n) { add(+n.x, +n.y - 14); add(+n.x + mathTextW(n.text, n.size || 14), +n.y + 4); });
    inkPoints(net.ink).forEach(function (q) { add(q[0], q[1]); });
    if (b.x0 === Infinity) b = { x0: 0, y0: 0, x1: 200, y1: 100 };
    return b;
  }

  // ------------------------------------------------------------------ ink
  function inkStrokes(ink) {
    return (ink || []).map(function (s) {
      if (Array.isArray(s)) return { points: s, color: '#d32f2f', width: 2 };
      return { points: s.points || s.p || [], color: s.color || s.c || '#d32f2f', width: s.width || s.w || 2 };
    });
  }
  function inkPoints(ink) { var a = []; inkStrokes(ink).forEach(function (s) { a = a.concat(s.points); }); return a; }
  function drawInk(g, ink) {
    inkStrokes(ink).forEach(function (s) {
      if (!s.points.length) return;
      var pts = s.points.length === 1 ? [s.points[0], [s.points[0][0] + 0.1, s.points[0][1]]] : s.points;
      el('polyline', { points: pts.map(function (p) { return rd(p[0]) + ',' + rd(p[1]); }).join(' '), fill: 'none', stroke: s.color, 'stroke-width': s.width, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, g);
    });
  }

  // ------------------------------------------------------------------ K-map
  function kmapLayout(spec, o) {
    o = o || {};
    var vars = spec.vars || ['x', 'y', 'z'], nv = vars.length;
    var rows = nv === 4 ? 4 : 2, cols = nv === 2 ? 2 : 4;
    var cw = o.cw || 58, ch = o.ch || (spec.show_cell_terms ? 50 : 46);
    var ox = nv === 4 ? 92 : 70, oy = nv === 2 ? 58 : 66;
    function mAt(r, c) {
      if (nv === 2) return r * 2 + c;
      if (nv === 3) return r * 4 + GRAY[c];
      return GRAY[r] * 4 + GRAY[c];
    }
    var pos = {};
    for (var r = 0; r < rows; r++) for (var c = 0; c < cols; c++) pos[mAt(r, c)] = { r: r, c: c, x: ox + c * cw, y: oy + r * ch };
    var rowLab = nv === 4 ? ['00', '01', '11', '10'] : ['0', '1'];
    var colLab = nv === 2 ? ['0', '1'] : ['00', '01', '11', '10'];
    var rowVar = nv === 4 ? vars[0] + vars[1] : vars[0], colVar = nv === 2 ? vars[1] : nv === 3 ? vars[1] + vars[2] : vars[2] + vars[3];
    var w = ox + cols * cw + (nv === 4 ? 40 : 20), h = oy + rows * ch + (nv === 2 ? 14 : 40);
    return { vars: vars, nv: nv, rows: rows, cols: cols, cw: cw, ch: ch, ox: ox, oy: oy, mAt: mAt, pos: pos, rowLab: rowLab, colLab: colLab, rowVar: rowVar, colVar: colVar, w: w, h: h };
  }
  function cellTerm(m, vars) {
    var n = vars.length, s = '';
    for (var i = 0; i < n; i++) s += vars[i] + (((m >> (n - 1 - i)) & 1) ? '' : "'");
    return s;
  }
  function brace(g, x1, y1, x2, y2, dir) {
    // dir: 'up' | 'down' (horizontal brace) | 'left' | 'right' (vertical brace); tip points in dir
    var d, a = 5, horiz = dir === 'up' || dir === 'down', s = (dir === 'up' || dir === 'left') ? -1 : 1;
    if (horiz) {
      var mx = (x1 + x2) / 2, y = y1;
      d = 'M' + x1 + ',' + (y - s * 0) + ' q0,' + (s * a) + ' ' + a + ',' + (s * a) + ' H' + (mx - a) + ' q' + a + ',0 ' + a + ',' + (s * a) +
        ' q0,' + (-s * a) + ' ' + a + ',' + (-s * a) + ' H' + (x2 - a) + ' q' + a + ',0 ' + a + ',' + (-s * a);
    } else {
      var my = (y1 + y2) / 2, x = x1;
      d = 'M' + x + ',' + y1 + ' q' + (s * a) + ',0 ' + (s * a) + ',' + a + ' V' + (my - a) + ' q0,' + a + ' ' + (s * a) + ',' + a +
        ' q' + (-s * a) + ',0 ' + (-s * a) + ',' + a + ' V' + (y2 - a) + ' q0,' + a + ' ' + (-s * a) + ',' + a;
    }
    el('path', { d: d, fill: 'none', stroke: COL.ink, 'stroke-width': 0.9 }, g);
  }
  function cyclicRuns(idx, N) {
    // idx: sorted unique indices. returns [{a,b,openLow,openHigh}] or null if not cyclic-contiguous
    if (!idx.length) return null;
    if (idx.length === N) return [{ a: 0, b: N - 1 }];
    var contiguous = function (list) { for (var i = 1; i < list.length; i++) if (list[i] !== list[i - 1] + 1) return false; return true; };
    if (contiguous(idx)) return [{ a: idx[0], b: idx[idx.length - 1] }];
    // wrap: split at the gap
    var low = [], high = [], i;
    for (i = 0; i < idx.length && idx[i] === i; i++) low.push(idx[i]);
    high = idx.slice(low.length);
    if (!low.length || !contiguous(high) || high[high.length - 1] !== N - 1) return null;
    return [{ a: 0, b: low[low.length - 1], openLow: true }, { a: high[0], b: N - 1, openHigh: true }];
  }
  function groupShape(L, group) {
    var cells = {}, rs = {}, cs = {};
    group.forEach(function (m) { var p = L.pos[m]; if (p) { cells[p.r + ',' + p.c] = 1; rs[p.r] = 1; cs[p.c] = 1; } });
    var R = Object.keys(rs).map(Number).sort(function (a, b) { return a - b; }), C = Object.keys(cs).map(Number).sort(function (a, b) { return a - b; });
    var n = Object.keys(cells).length;
    var rect = R.length * C.length === n && n > 0;
    if (rect) R.forEach(function (r) { C.forEach(function (c) { if (!cells[r + ',' + c]) rect = false; }); });
    var rr = rect ? cyclicRuns(R, L.rows) : null, cc = rect ? cyclicRuns(C, L.cols) : null;
    var pow2 = n > 0 && (n & (n - 1)) === 0;
    return { cells: cells, n: n, rows: R, cols: C, rowRuns: rr, colRuns: cc, valid: !!(rr && cc) && pow2, rect: !!(rr && cc) };
  }
  function drawGroupPiece(g, L, rr, cc, inset, color, fillOp) {
    var x0 = L.ox + cc.a * L.cw + inset, x1 = L.ox + (cc.b + 1) * L.cw - inset;
    var y0 = L.oy + rr.a * L.ch + inset, y1 = L.oy + (rr.b + 1) * L.ch - inset;
    var ext = 9 + inset * 0.5;
    var open = { L: !!cc.openLow, R: !!cc.openHigh, T: !!rr.openLow, B: !!rr.openHigh };
    if (open.L) x0 = L.ox - ext; if (open.R) x1 = L.ox + L.cols * L.cw + ext;
    if (open.T) y0 = L.oy - ext; if (open.B) y1 = L.oy + L.rows * L.ch + ext;
    var rad = Math.min(14, (x1 - x0) / 2.2, (y1 - y0) / 2.2);
    // fill (clipped to the map)
    var fx0 = Math.max(x0, L.ox + 1), fx1 = Math.min(x1, L.ox + L.cols * L.cw - 1), fy0 = Math.max(y0, L.oy + 1), fy1 = Math.min(y1, L.oy + L.rows * L.ch - 1);
    if (fillOp) el('rect', { x: rd(fx0), y: rd(fy0), width: rd(fx1 - fx0), height: rd(fy1 - fy0), rx: open.L || open.R || open.T || open.B ? 2 : rd(rad), fill: color, 'fill-opacity': fillOp, stroke: 'none' }, g);
    var anyOpen = open.L || open.R || open.T || open.B, d;
    if (!anyOpen) {
      el('rect', { x: rd(x0), y: rd(y0), width: rd(x1 - x0), height: rd(y1 - y0), rx: rd(rad), fill: 'none', stroke: color, 'stroke-width': 2.2 }, g);
      return;
    }
    // sides in order top, right, bottom, left (clockwise); corners: TL, TR, BR, BL
    var sides = ['T', 'R', 'B', 'L'];
    var corner = { TR: [x1, y0], BR: [x1, y1], BL: [x0, y1], TL: [x0, y0] };
    var start = 0;
    for (var i = 0; i < 4; i++) if (!open[sides[i]] && open[sides[(i + 3) % 4]]) { start = i; break; }
    var seq = [];
    for (i = 0; i < 4; i++) { var s = sides[(start + i) % 4]; if (open[s]) break; seq.push(s); }
    // corner names after each side (clockwise): T->TR, R->BR, B->BL, L->TL; before: T->TL, R->TR, B->BR, L->BL
    var after = { T: 'TR', R: 'BR', B: 'BL', L: 'TL' }, before = { T: 'TL', R: 'TR', B: 'BR', L: 'BL' };
    function toward(p, q, dist) { var dx = q[0] - p[0], dy = q[1] - p[1], len = Math.sqrt(dx * dx + dy * dy) || 1; return [p[0] + dx / len * dist, p[1] + dy / len * dist]; }
    var first = corner[before[seq[0]]];
    d = 'M' + rd(first[0]) + ',' + rd(first[1]);
    seq.forEach(function (s, k) {
      var cEnd = corner[after[s]], cStart = corner[before[s]];
      if (k < seq.length - 1) {
        var nxt = corner[after[seq[k + 1]]];
        var p1 = toward(cEnd, cStart, rad), p2 = toward(cEnd, nxt, rad);
        d += ' L' + rd(p1[0]) + ',' + rd(p1[1]) + ' Q' + rd(cEnd[0]) + ',' + rd(cEnd[1]) + ' ' + rd(p2[0]) + ',' + rd(p2[1]);
      } else d += ' L' + rd(cEnd[0]) + ',' + rd(cEnd[1]);
    });
    el('path', { d: d, fill: 'none', stroke: color, 'stroke-width': 2.2, 'stroke-linecap': 'round' }, g);
  }
  function drawKmapGroups(g, L, groups, o) {
    o = o || {};
    (groups || []).forEach(function (grp, gi) {
      var color = (o.colors && o.colors[gi]) || GROUP_COLORS[gi % GROUP_COLORS.length];
      var inset = 4 + 4 * (gi % 4), sh = groupShape(L, grp), gg = el('g', { 'data-group': gi }, g);
      if (sh.rect) {
        sh.rowRuns.forEach(function (rr) { sh.colRuns.forEach(function (cc) { drawGroupPiece(gg, L, rr, cc, inset, color, o.fillOpacity === undefined ? 0.1 : o.fillOpacity); }); });
      } else {
        Object.keys(sh.cells).forEach(function (k) {
          var rc = k.split(',').map(Number), x = L.ox + rc[1] * L.cw + inset, y = L.oy + rc[0] * L.ch + inset;
          el('rect', { x: x, y: y, width: L.cw - 2 * inset, height: L.ch - 2 * inset, rx: 8, fill: color, 'fill-opacity': 0.08, stroke: color, 'stroke-width': 2, 'stroke-dasharray': '5 3' }, gg);
        });
      }
    });
  }
  function drawKmap(g, spec, o) {
    o = o || {};
    var L = kmapLayout(spec, o), nv = L.nv, cells = spec.cells || {}, vars = L.vars;
    if (nv < 2 || nv > 4) { text(g, 10, 20, 'K-map: 2 to 4 variables only', { plain: true }); return L; }
    var showM = spec.show_minterm_numbers !== false, braces = spec.braces !== false;
    var x1 = L.ox + L.cols * L.cw, y1 = L.oy + L.rows * L.ch;
    // corner diagonal + variable names
    line(g, L.ox - 34, L.oy - 30, L.ox, L.oy, COL.ink, 0.9);
    text(g, L.ox - 20, L.oy - 26, L.colVar, { size: 14, anchor: 'start' });
    text(g, L.ox - 26, L.oy - 6, L.rowVar, { size: 14, anchor: 'end' });
    L.colLab.forEach(function (s, c) { text(g, L.ox + (c + 0.5) * L.cw, L.oy - 7, s, { size: 13.5, anchor: 'middle', plain: true }); });
    L.rowLab.forEach(function (s, r) { text(g, L.ox - 8, L.oy + (r + 0.5) * L.ch + 5, s, { size: 13.5, anchor: 'end', plain: true }); });
    if (braces) {
      var bt = L.oy - 24, bb = y1 + 6;
      if (nv === 2) {
        brace(g, L.ox + L.cw, bt, x1, bt, 'up'); text(g, L.ox + 1.5 * L.cw, bt - 9, vars[1], { size: 14, anchor: 'middle' });
        var bl = L.ox - 28; brace(g, bl, L.oy + L.ch, bl, y1, 'left'); text(g, bl - 9, L.oy + 1.5 * L.ch + 5, vars[0], { size: 14, anchor: 'end' });
      } else {
        var vy = nv === 3 ? vars[1] : vars[2], vz = nv === 3 ? vars[2] : vars[3];
        brace(g, L.ox + 2 * L.cw, bt, x1, bt, 'up'); text(g, L.ox + 3 * L.cw, bt - 9, vy, { size: 14, anchor: 'middle' });
        brace(g, L.ox + L.cw, bb, L.ox + 3 * L.cw, bb, 'down'); text(g, L.ox + 2 * L.cw, bb + 20, vz, { size: 14, anchor: 'middle' });
        if (nv === 3) {
          var bl3 = L.ox - 26; brace(g, bl3, L.oy + L.ch, bl3, y1, 'left'); text(g, bl3 - 9, L.oy + 1.5 * L.ch + 5, vars[0], { size: 14, anchor: 'end' });
        } else {
          var bl4 = L.ox - 34; brace(g, bl4, L.oy + 2 * L.ch, bl4, y1, 'left'); text(g, bl4 - 9, L.oy + 3 * L.ch + 5, vars[0], { size: 14, anchor: 'end' });
          var br = x1 + 6; brace(g, br, L.oy + L.ch, br, L.oy + 3 * L.ch, 'right'); text(g, br + 10, L.oy + 2 * L.ch + 5, vars[1], { size: 14 });
        }
      }
    }
    // cells
    var cg = el('g', {}, g), mg = el('g', { 'pointer-events': 'none' }, g);
    for (var r = 0; r < L.rows; r++) for (var c = 0; c < L.cols; c++) {
      var m = L.mAt(r, c), x = L.ox + c * L.cw, y = L.oy + r * L.ch;
      var hl = o.highlight && o.highlight[m];
      el('rect', { x: x, y: y, width: L.cw, height: L.ch, fill: hl ? hl : '#fff', stroke: COL.ink, 'stroke-width': 1.1, 'data-m': m }, cg);
      if (showM) {
        var mt = el('text', { x: x + 3, y: y + 11, 'font-family': SERIF, 'font-size': 10, 'font-style': 'italic', fill: '#333', 'pointer-events': 'none' }, mg);
        mt.textContent = 'm';
        var sub = el('tspan', { 'font-size': 7.5, 'font-style': 'normal', dy: 2 }, mt); sub.textContent = String(m);
      }
      var v = cells[m] !== undefined ? cells[m] : cells[String(m)];
      if (v !== undefined && v !== null && v !== '') {
        var vs = String(v).toUpperCase() === 'X' ? 'X' : String(v);
        text(g, x + L.cw / 2, y + L.ch / 2 + (spec.show_cell_terms ? 1 : 7), vs, { size: 19, anchor: 'middle', plain: true, fill: vs === 'X' ? '#555' : COL.ink }).setAttribute('pointer-events', 'none');
      }
      if (spec.show_cell_terms) text(g, x + L.cw / 2, y + L.ch - 8, cellTerm(m, vars), { size: 13, anchor: 'middle' }).setAttribute('pointer-events', 'none');
    }
    var gg = el('g', { 'pointer-events': 'none' }, g);
    drawKmapGroups(gg, L, spec.groups, o);
    g.appendChild(mg); // minterm numbers stay readable on top of the loops
    return L;
  }
  function drawBlankKmapA(g, nv, x0, y0) {
    var rows = nv === 4 ? 4 : nv === 3 ? 2 : 2, cols = nv === 2 ? 2 : 4, cw = 48, ch = nv === 4 ? 52 : 46;
    for (var r = 0; r < rows; r++) for (var c = 0; c < cols; c++) {
      var m = nv === 2 ? r * 2 + c : nv === 3 ? r * 4 + GRAY[c] : GRAY[r] * 4 + GRAY[c];
      el('rect', { x: x0 + c * cw, y: y0 + r * ch, width: cw, height: ch, fill: '#fff', stroke: COL.ink, 'stroke-width': 1.1 }, g);
      text(g, x0 + (c + 0.5) * cw - 4, y0 + (r + 0.5) * ch + 5, 'm' + m, { size: 15, anchor: 'middle' });
    }
    return { w: cols * cw, h: rows * ch };
  }

  // ------------------------------------------------------------------ truth table
  function ttRows(spec) {
    var ins = spec.inputs || [], outs = spec.outputs || [], n = ins.length, rows = spec.rows;
    if ((!rows || !rows.length) && spec['function'] && Sim) {
      rows = [];
      var tables = outs.map(function (o) { try { return Sim.exprTable(spec['function'][o], ins); } catch (e) { return null; } });
      for (var m = 0; m < (1 << n); m++) rows.push(tables.map(function (t) { return t ? String(t[m]) : '?'; }));
    }
    return rows || [];
  }
  function ttLayout(spec) {
    var ins = spec.inputs || [], outs = spec.outputs || [];
    var colW = [], i;
    ins.forEach(function (s) { colW.push(Math.max(30, mathTextW(s, 15) + 16)); });
    outs.forEach(function (s) { colW.push(Math.max(30, mathTextW(s, 15) + 16)); });
    var gapX = 18, x = 10, xs = [];
    for (i = 0; i < colW.length; i++) { if (i === ins.length && ins.length) x += gapX; xs.push(x); x += colW[i]; }
    var top = spec.group_headers ? 26 : 8, headH = 28, rowH = 21;
    var nrows = Math.max(ttRows(spec).length, 1 << ins.length);
    return { xs: xs, colW: colW, w: x + 10, top: top, headH: headH, rowH: rowH, y0: top + headH + 6, nrows: nrows, nin: ins.length, h: top + headH + 6 + nrows * rowH + 10 };
  }
  function drawTruthTable(g, spec, o) {
    o = o || {};
    var ins = spec.inputs || [], outs = spec.outputs || [], L = ttLayout(spec), rows = ttRows(spec), n = ins.length;
    var names = ins.concat(outs), xr = L.w - 10;
    if (spec.group_headers) {
      if (n) { text(g, (L.xs[0] + L.xs[n - 1] + L.colW[n - 1]) / 2, 16, 'Inputs', { size: 13, anchor: 'middle', plain: true, family: SANS, weight: 'bold' }); line(g, L.xs[0], 22, L.xs[n - 1] + L.colW[n - 1], 22, COL.faint, 1); }
      if (outs.length) { text(g, (L.xs[n] + xr) / 2, 16, 'Outputs', { size: 13, anchor: 'middle', plain: true, family: SANS, weight: 'bold' }); line(g, L.xs[n], 22, xr, 22, COL.faint, 1); }
    }
    line(g, 10, L.top, xr, L.top, '#666', 1.2);
    names.forEach(function (s, i) {
      var t = text(g, L.xs[i] + L.colW[i] / 2, L.top + 20, s, { size: 15, anchor: 'middle', weight: 'bold' });
      if (o.editHeaders) { t.setAttribute('data-head', i); t.setAttribute('style', 'cursor:text'); }
    });
    line(g, 10, L.top + L.headH, xr, L.top + L.headH, COL.rule, 1.6);
    for (var m = 0; m < L.nrows; m++) {
      var y = L.y0 + m * L.rowH;
      for (var i = 0; i < n; i++) text(g, L.xs[i] + L.colW[i] / 2, y + 15, String((m >> (n - 1 - i)) & 1), { size: 15, anchor: 'middle', plain: true });
      for (var j = 0; j < outs.length; j++) {
        var v = rows[m] ? rows[m][j] : '', cx = L.xs[n + j], key = m + ',' + j;
        if (o.cursor && o.cursor === key) el('rect', { x: cx + 2, y: y + 1, width: L.colW[n + j] - 4, height: L.rowH - 2, rx: 3, fill: '#dbeafe', stroke: COL.sel, 'stroke-width': 1.2 }, g);
        if (o.editable) el('rect', { x: cx, y: y, width: L.colW[n + j], height: L.rowH, fill: 'transparent', 'data-cell': key, style: 'cursor:pointer' }, g);
        if (v !== undefined && v !== null && v !== '') text(g, cx + L.colW[n + j] / 2, y + 15, String(v).toUpperCase() === 'X' ? 'X' : String(v), { size: 15, anchor: 'middle', plain: true }).setAttribute('pointer-events', 'none');
        else if (o.editable) text(g, cx + L.colW[n + j] / 2, y + 15, '·', { size: 15, anchor: 'middle', plain: true, fill: '#bbb' }).setAttribute('pointer-events', 'none');
      }
    }
    var yb = L.y0 + L.nrows * L.rowH + 4;
    line(g, 10, yb, xr, yb, '#666', 1.2);
    return L;
  }

  // ------------------------------------------------------------------ timing diagram
  function timingLayout(spec) {
    var sig = spec.signals || [], slots = spec.slots || 0;
    sig.forEach(function (s) { slots = Math.max(slots, (s.wave || '').length); });
    if (spec.labels) slots = Math.max(slots, spec.labels.length);
    slots = Math.max(slots, 1);
    var nameW = 20 + Math.max.apply(null, sig.map(function (s) { return mathTextW(s.name, 15); }).concat([12]));
    var lab = spec.labels || [], maxLab = Math.max.apply(null, lab.map(function (l) { return String(l).length; }).concat([1]));
    var sw = spec.slot_width || Math.max(36, maxLab * 9 + 10), rh = 38;
    return { slots: slots, nameW: nameW, sw: sw, rh: rh, x0: nameW + 10, y0: 12, w: nameW + 10 + slots * sw + 14, h: 12 + sig.length * rh + (lab.length ? 26 : 8) };
  }
  function expandWave(w, n) {
    w = String(w || ''); var out = [], prev = '?';
    for (var i = 0; i < n; i++) { var ch = w[i]; if (ch === undefined) ch = '?'; if (ch === '.') ch = prev; out.push(ch); prev = ch; }
    return out;
  }
  function drawTiming(g, spec, o) {
    o = o || {};
    var L = timingLayout(spec), sig = spec.signals || [], i, k;
    var gy1 = L.y0 + sig.length * L.rh;
    for (k = 0; k <= L.slots; k++) {
      var x = L.x0 + k * L.sw;
      el('line', { x1: x, y1: L.y0 - 4, x2: x, y2: gy1, stroke: '#c5ced8', 'stroke-width': 0.8, 'stroke-dasharray': '3 3' }, g);
    }
    sig.forEach(function (s, r) {
      var top = L.y0 + r * L.rh, hi = top + 8, lo = top + L.rh - 10, wv = expandWave(s.wave, L.slots);
      text(g, L.nameW, (hi + lo) / 2 + 5, s.name, { size: 15, anchor: 'end' });
      if (o.rowBg && o.rowBg[r]) el('rect', { x: L.x0, y: top + 2, width: L.slots * L.sw, height: L.rh - 6, fill: o.rowBg[r], stroke: 'none' }, g);
      var d = '', prevY = null, color = s.color || (o.colors && o.colors[r]) || COL.ink;
      for (k = 0; k < L.slots; k++) {
        var x0 = L.x0 + k * L.sw, x1 = x0 + L.sw, ch = String(wv[k]).toLowerCase();
        if (s.clock) {
          var xm = (x0 + x1) / 2;
          d += (prevY === null ? 'M' + x0 + ',' + lo : ' L' + x0 + ',' + lo) + ' L' + x0 + ',' + hi + ' L' + xm + ',' + hi + ' L' + xm + ',' + lo + ' L' + x1 + ',' + lo;
          prevY = lo; continue;
        }
        if (ch === '0' || ch === '1' || ch === 'z') {
          var y = ch === '1' ? hi : ch === '0' ? lo : (hi + lo) / 2;
          if (prevY === null) d += ' M' + x0 + ',' + y; else d += ' L' + x0 + ',' + y;
          d += ' L' + x1 + ',' + y; prevY = y;
        } else if (ch === 'x') {
          el('path', { d: 'M' + x0 + ',' + hi + ' L' + x1 + ',' + hi + ' L' + x1 + ',' + lo + ' L' + x0 + ',' + lo + ' Z', fill: '#e5e7eb', stroke: color, 'stroke-width': 1.4 }, g);
          el('path', { d: 'M' + x0 + ',' + hi + ' L' + x1 + ',' + lo + ' M' + x0 + ',' + lo + ' L' + x1 + ',' + hi, stroke: '#9ca3af', 'stroke-width': 0.8 }, g);
          prevY = null;
        } else prevY = null;
      }
      if (d) el('path', { d: d.trim(), fill: 'none', stroke: color, 'stroke-width': 1.8, 'stroke-linejoin': 'miter' }, g);
      if (o.editable && o.editable[r]) {
        for (k = 0; k < L.slots; k++) el('rect', { x: L.x0 + k * L.sw, y: top, width: L.sw, height: L.rh - 2, fill: 'transparent', 'data-slot': r + ',' + k, style: 'cursor:crosshair' }, g);
      }
    });
    (spec.labels || []).forEach(function (l, k2) {
      text(g, L.x0 + (k2 + 0.5) * L.sw, gy1 + 16, String(l), { size: 12, anchor: 'middle', plain: true, family: SERIF });
    });
    return L;
  }

  // ------------------------------------------------------------------ state diagram
  function stateLayout(spec) {
    var states = (spec.states || []).map(function (s) { return typeof s === 'object' ? s : { id: String(s) }; });
    var n = states.length, R = Math.max(90, n * 30), have = states.every(function (s) { return isFinite(parseFloat(s.x)) && isFinite(parseFloat(s.y)); });
    var pos = {};
    if (have) states.forEach(function (s) { pos[s.id] = { x: +s.x, y: +s.y }; });
    else if (n === 4) {
      var sq = [[0, 0], [1, 0], [1, 1], [0, 1]];
      states.forEach(function (s, i) { pos[s.id] = { x: 70 + sq[i][0] * 190, y: 70 + sq[i][1] * 170 }; });
    } else {
      states.forEach(function (s, i) {
        var a = -Math.PI / 2 + 2 * Math.PI * i / Math.max(1, n);
        pos[s.id] = { x: 60 + R + R * Math.cos(a), y: 60 + R + R * Math.sin(a) };
      });
    }
    return { states: states, pos: pos };
  }
  function drawArrowHead(g, x, y, ang, color) {
    var a = 9, b = 4;
    var p1 = [x - a * Math.cos(ang) + b * Math.sin(ang), y - a * Math.sin(ang) - b * Math.cos(ang)];
    var p2 = [x - a * Math.cos(ang) - b * Math.sin(ang), y - a * Math.sin(ang) + b * Math.cos(ang)];
    el('path', { d: 'M' + rd(x) + ',' + rd(y) + ' L' + rd(p1[0]) + ',' + rd(p1[1]) + ' L' + rd(p2[0]) + ',' + rd(p2[1]) + ' Z', fill: color, stroke: color, 'stroke-width': 0.8 }, g);
  }
  function drawStateDiagram(g, spec, o) {
    o = o || {};
    var L = stateLayout(spec), pos = L.pos, r = spec.radius || 22, color = COL.edge;
    var cx = 0, cy = 0, n = 0;
    Object.keys(pos).forEach(function (k) { cx += pos[k].x; cy += pos[k].y; n++; });
    cx /= Math.max(1, n); cy /= Math.max(1, n);
    // merge parallel transitions
    var merged = {}, order = [];
    (spec.transitions || []).forEach(function (t, i) {
      var k = t.from + '\u0000' + t.to;
      if (!merged[k]) { merged[k] = { from: String(t.from), to: String(t.to), labels: [], idx: [] }; order.push(k); }
      if (t.label !== undefined && t.label !== '') merged[k].labels.push(String(t.label));
      merged[k].idx.push(i);
    });
    var eg = el('g', {}, g), labels = [];
    order.forEach(function (k) {
      var t = merged[k], a = pos[t.from], b = pos[t.to], lab = t.labels.join(', ');
      if (!a || !b) return;
      var sel = o.selTransition !== undefined && t.idx.indexOf(o.selTransition) >= 0, col = sel ? COL.sel : color;
      var hit = null;
      if (t.from === t.to) {
        var ang = Math.atan2(a.y - cy, a.x - cx); if (n < 2) ang = -Math.PI / 2;
        if (spec.loop_up !== false && n > 1 && Math.abs(Math.sin(ang)) > 0.35 && Math.sin(ang) < 0) ang = -Math.PI / 2;
        var s1 = ang - 0.45, s2 = ang + 0.45, p1 = [a.x + r * Math.cos(s1), a.y + r * Math.sin(s1)], p2 = [a.x + r * Math.cos(s2), a.y + r * Math.sin(s2)];
        var far = 3.1 * r, c1 = [a.x + far * Math.cos(ang - 0.6), a.y + far * Math.sin(ang - 0.6)], c2 = [a.x + far * Math.cos(ang + 0.6), a.y + far * Math.sin(ang + 0.6)];
        var d = 'M' + rd(p1[0]) + ',' + rd(p1[1]) + ' C' + rd(c1[0]) + ',' + rd(c1[1]) + ' ' + rd(c2[0]) + ',' + rd(c2[1]) + ' ' + rd(p2[0]) + ',' + rd(p2[1]);
        el('path', { d: d, fill: 'none', stroke: col, 'stroke-width': 1.3 }, eg);
        hit = el('path', { d: d, fill: 'none', stroke: 'transparent', 'stroke-width': 10 }, eg);
        drawArrowHead(eg, p2[0], p2[1], Math.atan2(p2[1] - c2[1], p2[0] - c2[0]), col);
        var lx = a.x + (far * 0.8 + 6) * Math.cos(ang), ly = a.y + (far * 0.8 + 6) * Math.sin(ang);
        labels.push({ x: lx + (Math.cos(ang) > 0.3 ? 4 : Math.cos(ang) < -0.3 ? -4 : 0), y: ly + 5 + (Math.sin(ang) > 0.3 ? 8 : 0), s: lab, anchor: Math.cos(ang) > 0.3 ? 'start' : Math.cos(ang) < -0.3 ? 'end' : 'middle', idx: t.idx[0] });
      } else {
        var dx = b.x - a.x, dy = b.y - a.y, len = Math.sqrt(dx * dx + dy * dy) || 1, ux = dx / len, uy = dy / len;
        var both = merged[t.to + '\u0000' + t.from], bend = both ? 0.22 * len : 0, nx = uy, ny = -ux; // normal (left of direction)
        if (both) { nx = -nx; ny = -ny; }
        var mx = (a.x + b.x) / 2 + nx * bend, my = (a.y + b.y) / 2 + ny * bend;
        var sa = Math.atan2(my - a.y, mx - a.x), ea = Math.atan2(my - b.y, mx - b.x);
        if (!both) { sa = Math.atan2(dy, dx); ea = Math.atan2(-dy, -dx); }
        var ps = [a.x + r * Math.cos(sa), a.y + r * Math.sin(sa)], pe = [b.x + r * Math.cos(ea), b.y + r * Math.sin(ea)];
        var d2, ha;
        if (both) {
          var qx = 2 * mx - (ps[0] + pe[0]) / 2, qy = 2 * my - (ps[1] + pe[1]) / 2;
          d2 = 'M' + rd(ps[0]) + ',' + rd(ps[1]) + ' Q' + rd(qx) + ',' + rd(qy) + ' ' + rd(pe[0]) + ',' + rd(pe[1]);
          ha = Math.atan2(pe[1] - qy, pe[0] - qx);
        } else { d2 = 'M' + rd(ps[0]) + ',' + rd(ps[1]) + ' L' + rd(pe[0]) + ',' + rd(pe[1]); ha = Math.atan2(dy, dx); }
        el('path', { d: d2, fill: 'none', stroke: col, 'stroke-width': 1.3 }, eg);
        hit = el('path', { d: d2, fill: 'none', stroke: 'transparent', 'stroke-width': 10 }, eg);
        drawArrowHead(eg, pe[0], pe[1], ha, col);
        // label: on the outer side of the curve, or the side away from the centre
        var lnx = nx, lny = ny;
        if (!both) { var midx = (a.x + b.x) / 2, midy = (a.y + b.y) / 2; if ((midx - cx) * lnx + (midy - cy) * lny < 0) { lnx = -lnx; lny = -lny; } if (Math.abs((midx - cx) * nx + (midy - cy) * ny) < 1) { lnx = Math.abs(nx) > 0.1 ? -Math.abs(nx) : nx; lny = ny; } }
        var off = 12, lx2 = mx + lnx * off, ly2 = my + lny * off + 4;
        labels.push({ x: lx2, y: ly2 + (lny > 0.5 ? 6 : 0), s: lab, anchor: lnx > 0.4 ? 'start' : lnx < -0.4 ? 'end' : 'middle', idx: t.idx[0] });
      }
      if (hit && o.editor) { hit.setAttribute('data-trans', t.idx[0]); hit.setAttribute('style', 'cursor:pointer'); }
    });
    if (spec.initial !== undefined && pos[spec.initial]) {
      var ip = pos[spec.initial];
      line(g, ip.x - r - 26, ip.y, ip.x - r - 2, ip.y, COL.ink, 1.3);
      drawArrowHead(g, ip.x - r - 1, ip.y, 0, COL.ink);
    }
    var sg = el('g', {}, g);
    L.states.forEach(function (s) {
      var p = pos[s.id], sel = o.selState === s.id;
      var c = el('circle', { cx: rd(p.x), cy: rd(p.y), r: r, fill: COL.fill, stroke: sel ? COL.sel : COL.ink, 'stroke-width': sel ? 2.4 : 1.3 }, sg);
      if (o.editor) { c.setAttribute('data-state', s.id); c.setAttribute('style', 'cursor:move'); }
      if (s.accept) el('circle', { cx: rd(p.x), cy: rd(p.y), r: r - 4, fill: 'none', stroke: COL.ink, 'stroke-width': 1 }, sg);
      text(sg, p.x, p.y + 5, s.label !== undefined ? s.label : s.id, { size: 14, anchor: 'middle', plain: true }).setAttribute('pointer-events', 'none');
    });
    labels.forEach(function (l) {
      if (!l.s) return;
      var t = text(g, l.x, l.y, l.s, { size: 13, anchor: l.anchor, plain: true });
      if (o.editor) { t.setAttribute('data-trans', l.idx); t.setAttribute('style', 'cursor:pointer'); }
    });
    return L;
  }

  // ------------------------------------------------------------------ register / sevenseg / table / image
  function drawRegister(g, spec, o) {
    o = o || {};
    var regs = spec.registers || [], bw = spec.box_width || 28, bh = 32, labW = 0, y = spec.show_index ? 20 : 6, maxX = 0;
    regs.forEach(function (r) { labW = Math.max(labW, mathTextW((r.label || '') + ' =', 15)); });
    var x0 = 10 + labW + (labW ? 10 : 0), cells = [];
    regs.forEach(function (r, ri) {
      var bits = String(r.bits || ''), w = r.width || bits.length || 8;
      if (r.label) text(g, x0 - 8, y + bh / 2 + 5, r.label + ' =', { size: 15, anchor: 'end' });
      for (var i = 0; i < w; i++) {
        var x = x0 + i * bw + (spec.nibble_gap && i >= 4 ? Math.floor(i / 4) * 6 : 0), cur = o.cursor === ri + ',' + i;
        el('rect', { x: x, y: y, width: bw, height: bh, fill: cur ? '#dbeafe' : '#fff', stroke: cur ? COL.sel : COL.ink, 'stroke-width': cur ? 1.8 : 1.1, 'data-bit': ri + ',' + i, style: o.editable ? 'cursor:pointer' : undefined }, g);
        var b = bits[i];
        if (b !== undefined && b !== ' ' && b !== '?') text(g, x + bw / 2, y + bh / 2 + 6, b, { size: 17, anchor: 'middle', plain: true }).setAttribute('pointer-events', 'none');
        if (spec.show_index && ri === 0) text(g, x + bw / 2, y - 6, String(w - 1 - i), { size: 10, anchor: 'middle', plain: true, fill: '#666' });
        maxX = Math.max(maxX, x + bw);
        cells.push({ r: ri, i: i, x: x, y: y });
      }
      y += bh + 14;
    });
    return { w: maxX + 10, h: y - 6, cells: cells };
  }
  var SEG_DIGITS = { 0: 'abcdef', 1: 'bc', 2: 'abdeg', 3: 'abcdg', 4: 'bcfg', 5: 'acdfg', 6: 'acdefg', 7: 'abc', 8: 'abcdefg', 9: 'abcdfg', a: 'abcefg', b: 'cdefg', c: 'adef', d: 'bcdeg', e: 'adefg', f: 'aefg' };
  function drawSevenSeg(g, spec) {
    var on = spec.segments !== undefined ? String(spec.segments) : (SEG_DIGITS[String(spec.digit).toLowerCase()] || '');
    var x = 20, y = 10, L = 44, t = 8;
    function hseg(cx, cy) { return 'M' + (cx) + ',' + cy + ' l' + t / 2 + ',' + (-t / 2) + ' h' + (L - t) + ' l' + t / 2 + ',' + t / 2 + ' l' + (-t / 2) + ',' + t / 2 + ' h' + (-(L - t)) + ' Z'; }
    function vseg(cx, cy) { return 'M' + cx + ',' + cy + ' l' + t / 2 + ',' + t / 2 + ' v' + (L - t) + ' l' + (-t / 2) + ',' + t / 2 + ' l' + (-t / 2) + ',' + (-t / 2) + ' v' + (-(L - t)) + ' Z'; }
    var segs = { a: hseg(x, y), g: hseg(x, y + L), d: hseg(x, y + 2 * L), f: vseg(x, y), b: vseg(x + L, y), e: vseg(x, y + L), c: vseg(x + L, y + L) };
    Object.keys(segs).forEach(function (s) {
      var lit = on.indexOf(s) >= 0;
      el('path', { d: segs[s], fill: lit ? '#d32f2f' : '#f1f1f1', stroke: lit ? '#9a1b1b' : '#d6d6d6', 'stroke-width': 1 }, g);
      if (spec.show_names) text(g, s === 'f' || s === 'e' ? x - 10 : s === 'b' || s === 'c' ? x + L + 10 : x + L / 2, (s === 'a' ? y - 6 : s === 'g' ? y + L - 6 : s === 'd' ? y + 2 * L + 18 : s === 'f' || s === 'b' ? y + L / 2 + 4 : y + 1.5 * L + 4), s, { size: 11, anchor: 'middle' });
    });
    return { w: x + L + 30, h: y + 2 * L + (spec.show_names ? 26 : 12) };
  }
  function drawTable(g, spec) {
    var header = spec.header || [], rows = spec.rows || [], ncol = Math.max(header.length, Math.max.apply(null, rows.map(function (r) { return r.length; }).concat([0])));
    var colW = [], i, size = 14;
    for (i = 0; i < ncol; i++) {
      var w = textW(header[i] || '', size) + 22;
      rows.forEach(function (r) { w = Math.max(w, textW(r[i] === undefined ? '' : String(r[i]), size) + 22); });
      colW.push(Math.max(36, w));
    }
    var xs = [], x = 10; for (i = 0; i < ncol; i++) { xs.push(x); x += colW[i]; }
    var top = 6, rowH = 22, headH = header.length ? 28 : 0;
    line(g, 10, top, x, top, '#666', 1.2);
    header.forEach(function (h, j) { text(g, xs[j] + colW[j] / 2, top + 19, h, { size: size, anchor: 'middle', weight: 'bold', math: spec.math === true }); });
    if (header.length) line(g, 10, top + headH, x, top + headH, COL.rule, 1.5);
    rows.forEach(function (r, ri) {
      var y = top + headH + 4 + ri * rowH;
      r.forEach(function (v, j) { text(g, xs[j] + colW[j] / 2, y + 15, v === undefined || v === null ? '' : String(v), { size: size, anchor: 'middle', math: spec.math === true, plain: spec.math !== true }); });
    });
    var yb = top + headH + 8 + rows.length * rowH;
    line(g, 10, yb, x, yb, '#666', 1.2);
    return { w: x + 10, h: yb + 6 };
  }

  // ------------------------------------------------------------------ main entry
  function svgRoot(container) {
    var svg = el('svg', { xmlns: NS, version: '1.1', 'class': 'logic-figure' });
    if (container) container.appendChild(svg);
    return svg;
  }
  function finish(svg, b, o, spec) {
    var pad = o.pad !== undefined ? o.pad : 12, capH = 0;
    if (spec.caption && o.caption !== false) {
      capH = 24;
      text(svg, (b.x0 + b.x1) / 2, b.y1 + pad + 14, spec.caption, { size: 13, anchor: 'middle', plain: !/^[A-Za-z]\w*$/.test(spec.caption) ? true : false, family: SERIF });
      var cw2 = textW(spec.caption, 13) + 10, mid = (b.x0 + b.x1) / 2;
      b.x0 = Math.min(b.x0, mid - cw2 / 2); b.x1 = Math.max(b.x1, mid + cw2 / 2);
    }
    var vx = b.x0 - pad, vy = b.y0 - pad, vw = b.x1 - b.x0 + 2 * pad, vh = b.y1 - b.y0 + 2 * pad + capH;
    svg.setAttribute('viewBox', rd(vx) + ' ' + rd(vy) + ' ' + rd(vw) + ' ' + rd(vh));
    var sc = o.scale || 1;
    svg.setAttribute('width', rd(vw * sc)); svg.setAttribute('height', rd(vh * sc));
    if (o.background !== false) {
      var bg = el('rect', { x: rd(vx), y: rd(vy), width: rd(vw), height: rd(vh), fill: o.background || '#fff' });
      svg.insertBefore(bg, svg.firstChild);
    }
    svg.__bounds = { x: vx, y: vy, w: vw, h: vh };
    return svg;
  }
  function render(spec, container, o) {
    o = o || {};
    if (typeof spec === 'string') spec = JSON.parse(spec);
    spec = spec || {};
    var svg = svgRoot(container), g = el('g', {}, svg), kind = spec.kind || (spec.components ? 'circuit' : ''), b, L;
    try {
      switch (kind) {
        case 'circuit': {
          var net = hasPositions(spec) ? spec : layoutCircuit(spec);
          var res = drawCircuit(g, net, { values: o.values });
          b = circuitBounds(net, res.paths);
          break;
        }
        case 'kmap': {
          if (spec.blank) {
            var nv = (spec.vars || ['x', 'y', 'z']).length, A = drawBlankKmapA(g, nv, 10, 50);
            text(g, 10 + A.w / 2, 50 + A.h + 30, '(a)', { size: 13, anchor: 'middle', plain: true });
            var gb = el('g', { transform: 'translate(' + (A.w + 50) + ',0)' }, g);
            var spec2 = {}; for (var k in spec) spec2[k] = spec[k];
            spec2.show_cell_terms = true; spec2.cells = spec.cells || {};
            L = drawKmap(gb, spec2, o);
            text(gb, L.ox + L.cols * L.cw / 2, L.h + 16, '(b)', { size: 13, anchor: 'middle', plain: true });
            b = { x0: 0, y0: 0, x1: A.w + 50 + L.w, y1: Math.max(L.h + 22, 50 + A.h + 34) };
          } else {
            L = drawKmap(g, spec, o);
            b = { x0: 0, y0: 0, x1: L.w, y1: L.h };
          }
          break;
        }
        case 'truthtable': L = drawTruthTable(g, spec, o); b = { x0: 0, y0: 0, x1: L.w, y1: L.h }; break;
        case 'timing': L = drawTiming(g, spec, o); b = { x0: 0, y0: 0, x1: L.w, y1: L.h }; break;
        case 'statediagram': {
          drawStateDiagram(g, spec, o);
          var bb = g.getBBox ? safeBBox(g, svg) : null;
          b = bb || { x0: 0, y0: 0, x1: 400, y1: 300 };
          break;
        }
        case 'register': L = drawRegister(g, spec, o); b = { x0: 0, y0: 0, x1: L.w, y1: L.h }; break;
        case 'sevenseg': L = drawSevenSeg(g, spec); b = { x0: 0, y0: 0, x1: L.w, y1: L.h }; break;
        case 'table': L = drawTable(g, spec); b = { x0: 0, y0: 0, x1: L.w, y1: L.h }; break;
        case 'image': {
          var iw = spec.width || 480, ih = spec.height || 320;
          el('image', { href: imageUrl(spec.src, o), x: 0, y: 0, width: iw, height: ih, preserveAspectRatio: 'xMidYMid meet' }, g);
          b = { x0: 0, y0: 0, x1: iw, y1: ih };
          break;
        }
        default:
          text(g, 0, 16, 'unknown figure kind: ' + kind, { plain: true, fill: COL.bad });
          b = { x0: 0, y0: 0, x1: 260, y1: 24 };
      }
    } catch (err) {
      while (g.firstChild) g.removeChild(g.firstChild);
      text(g, 0, 16, 'figure error: ' + (err && err.message), { plain: true, fill: COL.bad, size: 13 });
      b = { x0: 0, y0: 0, x1: 420, y1: 24 };
      if (typeof console !== 'undefined') console.error(err);
    }
    if (spec.ink && spec.ink.length && kind !== 'circuit') {
      inkPoints(spec.ink).forEach(function (q) { b.x0 = Math.min(b.x0, q[0]); b.y0 = Math.min(b.y0, q[1]); b.x1 = Math.max(b.x1, q[0]); b.y1 = Math.max(b.y1, q[1]); });
    }
    if (spec.ink && spec.ink.length) drawInk(el('g', { 'class': 'ink' }, svg), spec.ink);
    return finish(svg, b, o, spec);
  }
  function safeBBox(g, svg) {
    // getBBox needs the svg in the document; temporarily attach if necessary
    var attached = svg.isConnected, holder = null;
    if (!attached && typeof document !== 'undefined' && document.body) {
      holder = document.createElement('div'); holder.style.cssText = 'position:absolute;left:-9999px;top:0;visibility:hidden';
      document.body.appendChild(holder); holder.appendChild(svg);
    }
    var bb = null;
    try { var r = g.getBBox(); bb = { x0: r.x, y0: r.y, x1: r.x + r.width, y1: r.y + r.height }; } catch (e) { bb = null; }
    if (holder) { holder.removeChild(svg); holder.parentNode.removeChild(holder); }
    if (bb && bb.x1 - bb.x0 < 1) return null;
    return bb;
  }
  function imageUrl(src, o) {
    src = String(src || '');
    if (/^(data:|https?:|\/)/.test(src)) return src;
    return (o && o.base !== undefined ? o.base : '/repo/') + src;
  }

  function renderAll(rootEl) {
    rootEl = rootEl || document;
    var els = rootEl.querySelectorAll('[data-figure]');
    Array.prototype.forEach.call(els, function (e) {
      if (e.getAttribute('data-rendered')) return;
      e.setAttribute('data-rendered', '1');
      try { render(JSON.parse(e.getAttribute('data-figure')), e); } catch (err) { e.textContent = 'figure error: ' + err.message; }
    });
    var codes = rootEl.querySelectorAll('code.language-figure, pre.figure > code');
    Array.prototype.forEach.call(codes, function (c) {
      var pre = c.parentNode && c.parentNode.tagName === 'PRE' ? c.parentNode : c, div = document.createElement('div');
      div.className = 'figure';
      try { render(JSON.parse(c.textContent), div); pre.parentNode.replaceChild(div, pre); } catch (err) { div.textContent = 'figure error: ' + err.message; }
    });
  }

  // SVG -> PNG data URL
  function svgToPNG(svg, o) {
    o = o || {};
    var scale = o.scale || 2;
    var w = parseFloat(svg.getAttribute('width')) || 400, h = parseFloat(svg.getAttribute('height')) || 300;
    var clone = svg.cloneNode(true);
    clone.setAttribute('width', w); clone.setAttribute('height', h);
    var xml = new XMLSerializer().serializeToString(clone);
    if (xml.indexOf('xmlns="') < 0) xml = xml.replace('<svg', '<svg xmlns="' + NS + '"');
    var url = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(xml);
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () {
        var cv = document.createElement('canvas');
        cv.width = Math.ceil(w * scale); cv.height = Math.ceil(h * scale);
        var ctx = cv.getContext('2d');
        ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, cv.width, cv.height);
        ctx.setTransform(scale, 0, 0, scale, 0, 0);
        ctx.drawImage(img, 0, 0, w, h);
        try { resolve(o.canvas ? cv : cv.toDataURL('image/png')); } catch (e) { reject(e); }
      };
      img.onerror = function () { reject(new Error('could not rasterize the SVG')); };
      img.src = url;
    });
  }
  function toPNG(spec, o) {
    o = o || {};
    var holder = document.createElement('div');
    holder.style.cssText = 'position:absolute;left:-10000px;top:0;';
    document.body.appendChild(holder);
    var svg = render(spec, holder, { scale: 1, base: o.base });
    var p = svgToPNG(svg, o);
    return p.then(function (r) { holder.parentNode.removeChild(holder); return r; }, function (e) { holder.parentNode.removeChild(holder); throw e; });
  }
  function figuresToPNG(list, o) {
    o = o || {};
    var scale = o.scale || 2;
    return Promise.all(list.map(function (f) { return toPNG(f, { scale: scale, canvas: true, base: o.base }); })).then(function (cvs) {
      var gap = 16 * scale, W = Math.max.apply(null, cvs.map(function (c) { return c.width; }).concat([10])), H = 0;
      cvs.forEach(function (c, i) { H += c.height + (i ? gap : 0); });
      var out = document.createElement('canvas'); out.width = W; out.height = Math.max(H, 10);
      var ctx = out.getContext('2d'); ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, out.width, out.height);
      var y = 0; cvs.forEach(function (c) { ctx.drawImage(c, 0, y); y += c.height + gap; });
      return out.toDataURL('image/png');
    });
  }

  var api = {
    COL: COL, SERIF: SERIF, SANS: SANS, GROUP_COLORS: GROUP_COLORS, GRAY: GRAY,
    el: el, text: text, mathTextW: mathTextW, textW: textW, prettify: prettify,
    compGeom: compGeom, pinNames: pinNames, pinAbs: pinAbs, resolveWire: resolveWire, splitRef: splitRef, defaultPin: defaultPin,
    autoRoute: autoRoute, wirePoints: wirePoints, computePaths: computePaths, junctions: junctions, orthoJoin: orthoJoin, simplify: simplify,
    layoutCircuit: layoutCircuit, hasPositions: hasPositions, drawComp: drawComp, drawCircuit: drawCircuit, circuitBounds: circuitBounds, compBounds: compBounds,
    kmapLayout: kmapLayout, groupShape: groupShape, drawKmap: drawKmap, drawKmapGroups: drawKmapGroups, cellTerm: cellTerm,
    ttLayout: ttLayout, ttRows: ttRows, drawTruthTable: drawTruthTable, timingLayout: timingLayout, drawTiming: drawTiming, expandWave: expandWave,
    stateLayout: stateLayout, drawStateDiagram: drawStateDiagram, drawRegister: drawRegister, drawInk: drawInk, inkStrokes: inkStrokes,
    render: render, renderAll: renderAll, svgToPNG: svgToPNG, toPNG: toPNG, figuresToPNG: figuresToPNG, wireColor: wireColor
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.LogicRender = api;
  if (typeof document !== 'undefined' && document.addEventListener) {
    var auto = function () { if (!root.LOGIC_RENDER_NO_AUTO) renderAll(document); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', auto); else setTimeout(auto, 0);
  }
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
