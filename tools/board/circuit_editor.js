/* circuit_editor.js - the Logic Board circuit editor (global `CircuitEditor`).
 *
 * Model = a NETLIST (docs/ARCHITECTURE.md) with positions; drawn by LogicRender.drawCircuit, so what the
 * student draws is exactly what the exported PNG and the read-only figures show.
 * Interactions: palette / shortcut keys place parts; drag from a pin to wire (click-click also works, clicks on
 * empty space add bends); drag from a wire to branch (junction dot); drag parts (wires follow); rubber-band
 * select; Del; Ctrl+D; Ctrl+Z/Y; arrows nudge; Ctrl+wheel zoom, middle/space drag pan; double-click renames.
 * Practice mode only: live simulation (click inputs), truth table, Check, floating-input warnings.
 */
(function (root) {
  'use strict';
  var R = root.LogicRender, S = root.LogicSim, UI = root.BoardUI;
  var h = UI.h, btn = UI.btn, toast = UI.toast, clone = UI.clone;
  var GATES = { AND: 1, OR: 1, NAND: 1, NOR: 1, XOR: 1, XNOR: 1 };
  var DEFAULT_PALETTE = ['AND', 'OR', 'NOT', 'NAND', 'NOR', 'XOR', 'XNOR', 'BUF', 'TRI', 'HA', 'FA', 'MUX', 'DEC', 'ENC', 'CONST'];
  var KEYS = { a: 'AND', A: 'NAND', o: 'OR', O: 'NOR', x: 'XOR', X: 'XNOR', n: 'NOT', b: 'BUF', T: 'TRI', h: 'HA', f: 'FA', m: 'MUX', d: 'DEC', e: 'ENC', c: 'CONST', i: 'IN', q: 'OUT' };
  var KEY_OF = {}; Object.keys(KEYS).forEach(function (k) { KEY_OF[KEYS[k]] = k.length === 1 && k === k.toUpperCase() && k !== k.toLowerCase() ? 'Shift+' + k : k.toUpperCase(); });
  var NAMES = { AND: 'AND gate', OR: 'OR gate', NOT: 'NOT (inverter)', NAND: 'NAND gate', NOR: 'NOR gate', XOR: 'XOR gate', XNOR: 'XNOR gate', BUF: 'buffer', TRI: 'three-state buffer',
    HA: 'half adder', FA: 'full adder', MUX: 'multiplexer', DEC: 'decoder', ENC: 'priority encoder', CONST: 'constant 0/1', IN: 'input pin', OUT: 'output pin', ADD4: '4-bit adder',
    DFF: 'D flip-flop', TFF: 'T flip-flop', JKFF: 'JK flip-flop', SRLATCH: 'SR latch', DLATCH: 'D latch' };
  var GRID = 10;
  function snap(v) { return Math.round(v / GRID) * GRID; }
  function T(c) { return String(c.type || '').toUpperCase(); }

  function CircuitEditor(part, o) {
    var self = this, cfg = part.config || {}, init = o.initial;
    this.kind = 'circuit'; this.graphical = true; this.o = o; this.cfg = cfg; this.part = part;
    this.practice = !o.exam && !o.readOnly;
    var pal = (cfg.palette && cfg.palette.length ? cfg.palette : DEFAULT_PALETTE).map(function (t) { return String(t).toUpperCase(); });
    this.palette = pal.filter(function (t) { return t !== 'IN' && t !== 'OUT'; });
    this.allowed = {}; pal.concat(['IN', 'OUT']).forEach(function (t) { self.allowed[t] = 1; });
    this.net = (init && init.components) ? clone(init) : this.startNet(cfg);
    if (this.net.components && this.net.components.length && !R.hasPositions(this.net)) this.net = R.layoutCircuit(this.net); // e.g. a model answer without x/y
    this.net.components = this.net.components || []; this.net.wires = this.net.wires || []; this.net.notes = this.net.notes || [];
    this.normalize();
    this.view = { s: 1, x: 20, y: 20 };
    this.sel = { comps: {}, wires: {}, notes: {} };
    this.undoStack = []; this.redoStack = [];
    this.mouse = null; this.hoverPin = null; this.drag = null; this.wiring = null; this.place = null; this.placeN = 2;
    this.simOn = false; this.inputs = {}; this.simState = null;
    this.build();
    this.ink.set(this.net.ink);
    delete this.net.ink;
    var self2 = this;
    setTimeout(function () { self2.fit(true); }, 0);
  }

  CircuitEditor.prototype.startNet = function (cfg) {
    var comps = [], ins = cfg.inputs || [], outs = cfg.outputs || [];
    ins.forEach(function (n, i) { comps.push({ id: uniqueId(comps, n), type: 'IN', name: n, x: 40, y: 40 + 60 * i }); });
    var top = ins.length > outs.length ? Math.max(0, (ins.length - outs.length) * 30) : 0;
    outs.forEach(function (n, i) { comps.push({ id: uniqueId(comps, n), type: 'OUT', name: n, x: 560, y: 40 + top + 60 * i }); });
    return { kind: 'circuit', components: comps, wires: [], notes: [] };
  };
  function uniqueId(comps, base) {
    base = String(base).replace(/[^A-Za-z0-9_]/g, '') || 'c';
    var ids = {}; comps.forEach(function (c) { ids[c.id] = 1; });
    if (!ids[base]) return base;
    for (var i = 2; ; i++) if (!ids[base + '_' + i]) return base + '_' + i;
  }
  CircuitEditor.prototype.normalize = function () {
    var byId = this.byId();
    this.net.wires = this.net.wires.filter(function (w) {
      var r = R.resolveWire(w, byId);
      if (!r) return false;
      if (r.reversed) { w.from = r.src.key; w.to = r.dst.key; if (w.points) w.points.reverse(); }
      else { w.from = r.src.key; w.to = r.dst.key; }
      return true;
    });
    this.net.components.forEach(function (c) { if (!isFinite(+c.x)) c.x = 40; if (!isFinite(+c.y)) c.y = 40; });
  };
  CircuitEditor.prototype.byId = function () { var m = {}; this.net.components.forEach(function (c) { m[c.id] = c; }); return m; };

  // ------------------------------------------------------------------ DOM
  CircuitEditor.prototype.build = function () {
    var self = this, o = this.o;
    this.el = h('div', { 'class': 'ed ed-circuit' + (o.readOnly ? ' readonly' : '') });
    this.ink = new UI.Ink(this);
    if (!o.readOnly) {
      var pal = h('div', { 'class': 'palette' });
      pal.appendChild(this.paletteButton('IN')); pal.appendChild(this.paletteButton('OUT'));
      pal.appendChild(h('span', { 'class': 'sep' }));
      this.palette.forEach(function (t) { pal.appendChild(self.paletteButton(t)); });
      pal.appendChild(h('span', { 'class': 'sep' }));
      var lab = btn('<span class="pal-icon txt">T₁</span><span class="pal-name">Label</span>', 'Text label such as T1 or F2′ (T)', function () { self.startPlace('NOTE'); }, 'pal');
      lab.setAttribute('data-type', 'NOTE');
      pal.appendChild(lab);
      this.el.appendChild(pal);
      var tb = h('div', { 'class': 'toolbar' });
      tb.appendChild(btn('↶', 'Undo (Ctrl+Z)', function () { self.undo(); }));
      tb.appendChild(btn('↷', 'Redo (Ctrl+Y / Ctrl+Shift+Z)', function () { self.redo(); }));
      tb.appendChild(btn('Delete', 'Delete the selection (Del)', function () { self.deleteSel(); }));
      tb.appendChild(btn('Duplicate', 'Duplicate the selection (Ctrl+D)', function () { self.duplicate(); }));
      tb.appendChild(btn('Tidy', 'Auto-arrange: inputs left, gates by level, outputs right, neat wires (undo with Ctrl+Z)', function () { self.tidy(); }));
      tb.appendChild(btn('Clear', 'Start over (keeps the input/output pins)', function () { self.clearAll(); }));
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(btn('−', 'Zoom out (Ctrl+wheel)', function () { self.zoomBy(1 / 1.2); }));
      this.zoomLabel = h('span', { 'class': 'zoom-label', text: '100%' });
      tb.appendChild(this.zoomLabel);
      tb.appendChild(btn('+', 'Zoom in (Ctrl+wheel)', function () { self.zoomBy(1.2); }));
      tb.appendChild(btn('Fit', 'Fit the drawing in view (0)', function () { self.fit(); }));
      if (this.practice) {
        tb.appendChild(h('span', { 'class': 'sep' }));
        this.simBtn = btn('▶ Simulate', 'Live simulation: click input pins to toggle 0/1, wires show their values (S)', function () { self.toggleSim(); });
        tb.appendChild(this.simBtn);
        this.clockBtn = btn('⎍ Clock', 'One clock pulse (0→1→0) on the input(s) wired to flip-flop clocks', function () { self.clockPulse(); });
        this.resetBtn = btn('Reset', 'Reset flip-flops to 0', function () { self.simState = null; self.draw(); });
        tb.appendChild(this.clockBtn); tb.appendChild(this.resetBtn);
        tb.appendChild(btn('Truth table', 'Show the truth table of your circuit', function () { self.showTruthTable(); }));
        if (this.hasCheck()) tb.appendChild(btn('Check', 'Compare your circuit with the expected function (practice only)', function () { self.check(); }, 'tb accent'));
      }
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(this.ink.toolbar);
      tb.appendChild(h('span', { 'class': 'grow' }));
      tb.appendChild(btn('?', 'Keyboard shortcuts and how-to', function () { self.help(); }, 'tb round'));
      this.el.appendChild(tb);
      this.props = h('div', { 'class': 'props' });
      this.el.appendChild(this.props);
    }
    this.host = h('div', { 'class': 'circuit-host' });
    this.svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    this.svg.setAttribute('class', 'board-svg circuit-svg');
    this.svg.setAttribute('tabindex', '0');
    this.host.appendChild(this.svg);
    var defs = R.el('defs', {}, this.svg);
    var pat = R.el('pattern', { id: 'grid-' + Math.random().toString(36).slice(2), width: 20, height: 20, patternUnits: 'userSpaceOnUse' }, defs);
    R.el('circle', { cx: 0, cy: 0, r: 0.9, fill: '#b9c4cf' }, pat);
    this.vp = R.el('g', {}, this.svg);
    this.frame = this.vp;
    this.gridRect = R.el('rect', { x: -4000, y: -4000, width: 8000, height: 8000, fill: 'url(#' + pat.id + ')' }, this.vp);
    if (o.readOnly) this.gridRect.setAttribute('fill', 'none');
    this.layer = R.el('g', {}, this.vp);
    this.overlay = R.el('g', {}, this.vp);
    this.inkLayer = R.el('g', { 'class': 'ink' }, this.vp);
    this.ink.layer = this.inkLayer;
    this.el.appendChild(this.host);
    this.status = h('div', { 'class': 'status-line' });
    this.el.appendChild(this.status);
    if (!o.readOnly) this.bind();
    var ro = root.ResizeObserver ? new root.ResizeObserver(function () { self.applyView(); }) : null;
    if (ro) ro.observe(this.host);
    this.draw();
  };
  CircuitEditor.prototype.paletteButton = function (t) {
    var self = this;
    var label = t === 'IN' ? 'Input' : t === 'OUT' ? 'Output' : t === 'CONST' ? '0/1' : t;
    var b = btn('', NAMES[t] + (KEY_OF[t] ? ' (' + KEY_OF[t] + ')' : '') + ' - click, then click on the canvas (or drag it there)', function () {}, 'pal');
    b.setAttribute('data-type', t);
    b.appendChild(this.icon(t));
    b.appendChild(h('span', { 'class': 'pal-name', text: label }));
    if (KEY_OF[t]) b.appendChild(h('span', { 'class': 'pal-key', text: KEY_OF[t].replace('Shift+', '⇧') }));
    b.addEventListener('pointerdown', function (ev) { if (ev.button !== 0) return; ev.preventDefault(); self.startPlace(t); self.paletteDrag = true; });
    return b;
  };
  CircuitEditor.prototype.icon = function (t) {
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', 'pal-icon');
    var c = { id: 'icon', type: t, x: 0, y: 0, name: t === 'IN' ? 'x' : 'F', size: 4, n: t === 'DEC' ? 2 : undefined };
    var g = R.compGeom(c), pad = 4, x0 = t === 'IN' ? -10 : 0, w = (t === 'OUT' ? g.w + 22 : g.w) - x0;
    svg.setAttribute('viewBox', (x0 - pad) + ' ' + (-pad - (t === 'TRI' ? 0 : 0)) + ' ' + (w + 2 * pad) + ' ' + (g.h + 2 * pad));
    R.drawComp(svg, c, {});
    return svg;
  };

  // ------------------------------------------------------------------ view
  CircuitEditor.prototype.applyView = function () {
    var v = this.view;
    this.vp.setAttribute('transform', 'translate(' + v.x + ',' + v.y + ') scale(' + v.s + ')');
    if (this.zoomLabel) this.zoomLabel.textContent = Math.round(v.s * 100) + '%';
  };
  CircuitEditor.prototype.scale = function () { return this.view.s; };
  CircuitEditor.prototype.zoomBy = function (f, cx, cy) {
    var v = this.view, r = this.svg.getBoundingClientRect();
    if (cx === undefined) { cx = r.width / 2; cy = r.height / 2; }
    var ns = Math.max(0.3, Math.min(3, v.s * f));
    v.x = cx - (cx - v.x) * ns / v.s; v.y = cy - (cy - v.y) * ns / v.s; v.s = ns;
    this.applyView();
  };
  CircuitEditor.prototype.fit = function (initial) {
    var r = this.svg.getBoundingClientRect();
    if (!r.width || !r.height) { this.applyView(); return; }
    var net = this.netWithInk(), b = R.circuitBounds(net, this.paths || []);
    if (!net.components.length && !(net.ink || []).length) { this.view = { s: 1, x: 20, y: 20 }; this.applyView(); return; }
    var pad = 30, w = b.x1 - b.x0 + 2 * pad, hgt = b.y1 - b.y0 + 2 * pad;
    var s = Math.min(r.width / w, r.height / hgt, initial ? 1.2 : 2);
    s = Math.max(0.3, s);
    this.view = { s: s, x: (r.width - (b.x1 - b.x0) * s) / 2 - b.x0 * s, y: (r.height - (b.y1 - b.y0) * s) / 2 - b.y0 * s };
    if (initial && s >= 1) this.view.y = Math.min(this.view.y, pad - b.y0 * s + 10);
    this.applyView();
  };

  // ------------------------------------------------------------------ drawing
  CircuitEditor.prototype.hint = function (w, i, byId) {
    var r = R.resolveWire(w, byId);
    if (!r || r.dst.side !== 'L') return undefined;
    var dc = byId[r.dst.comp], g = R.compGeom(dc), left = Object.keys(g.pins).filter(function (k) { return g.pins[k].side === 'L'; }).sort(function (a, b) { return g.pins[a].y - g.pins[b].y; });
    var k = left.indexOf(r.dst.pin), n = left.length;
    if (k < 0) return undefined;
    var idx = r.src.y <= r.dst.y ? k : n - 1 - k;
    return snap(r.dst.x - 20 - 10 * idx);
  };
  CircuitEditor.prototype.requestDraw = function () {
    var self = this;
    if (this._raf) return;
    this._raf = (root.requestAnimationFrame || function (f) { return setTimeout(f, 16); })(function () { self._raf = null; self.draw(); });
  };
  CircuitEditor.prototype.connectedPins = function () {
    var set = {}, byId = this.byId();
    this.net.wires.forEach(function (w) { var r = R.resolveWire(w, byId); if (r) { set[r.src.key] = 1; set[r.dst.key] = 1; } });
    return set;
  };
  CircuitEditor.prototype.evaluate = function () {
    if (!this.simOn) return null;
    var res = S.evaluate(this.net, this.inputs, this.simState);
    this.simState = res.state;
    return res;
  };
  CircuitEditor.prototype.draw = function () {
    var self = this, L = this.layer, O = this.overlay, s = this.view.s;
    while (L.firstChild) L.removeChild(L.firstChild);
    while (O.firstChild) O.removeChild(O.firstChild);
    var vals = this.evaluate();
    var res = R.drawCircuit(L, this.net, {
      editor: !this.o.readOnly, values: vals, selected: this.sel.comps, selWires: this.sel.wires, selNotes: this.sel.notes,
      fast: !!(this.drag && this.drag.type === 'move' && this.drag.moved)
    });
    this.paths = res.paths;
    if (!this.o.readOnly) {
      var conn = this.connectedPins(), floating = 0;
      this.net.components.forEach(function (c) {
        var g = R.compGeom(c);
        Object.keys(g.pins).forEach(function (pn) {
          var p = g.pins[pn], x = c.x + p.x, y = c.y + p.y, key = c.id + '.' + pn;
          var optional = T(c) === 'MUX' && pn === 'en';
          if (!conn[key]) {
            var isFloat = p.dir === 'in' && !optional && self.practice;
            if (isFloat) floating++;
            R.el('circle', { cx: x, cy: y, r: 2.6, fill: '#fff', stroke: isFloat ? '#e11d48' : '#94a3b8', 'stroke-width': 1.2, 'pointer-events': 'none' }, O);
          }
        });
      });
      this.floating = floating;
      // wiring: highlight possible targets
      if (this.drag && this.drag.type === 'wire' && this.drag.moved || this.wiring) {
        var st = (this.drag && this.drag.start) || (this.wiring && this.wiring.start);
        this.net.components.forEach(function (c) {
          var g = R.compGeom(c);
          Object.keys(g.pins).forEach(function (pn) {
            var p = g.pins[pn];
            if (st && st.pin && p.dir === st.dir) return;
            if (st && st.tap && p.dir !== 'in') return;
            R.el('circle', { cx: c.x + p.x, cy: c.y + p.y, r: 4.5, fill: 'none', stroke: '#60a5fa', 'stroke-width': 1, 'pointer-events': 'none' }, O);
          });
        });
      }
      if (this.hoverPin) {
        var hp = this.hoverPin;
        R.el('circle', { cx: hp.x, cy: hp.y, r: 6.5, fill: 'rgba(37,99,235,0.15)', stroke: '#2563eb', 'stroke-width': 1.6, 'pointer-events': 'none' }, O);
        var lab = this.pinLabel(hp), tw = R.textW(lab, 11) + 10;
        var lx = hp.side === 'L' ? hp.x - tw - 8 : hp.x + 8, ly = hp.side === 'B' ? hp.y + 8 : hp.y - 22;
        R.el('rect', { x: lx, y: ly, width: tw, height: 16, rx: 3, fill: '#1f2937', opacity: 0.88, 'pointer-events': 'none' }, O);
        R.text(O, lx + 5, ly + 12, lab, { size: 11, fill: '#fff', plain: true, family: R.SANS }).setAttribute('pointer-events', 'none');
      }
      // selected wire: segment handles
      Object.keys(this.sel.wires).forEach(function (wi) {
        var p = self.paths[wi]; if (!p) return;
        self.segHandles(p).forEach(function (hd) {
          R.el('rect', { x: hd.x - 4, y: hd.y - 4, width: 8, height: 8, fill: '#fff', stroke: '#2563eb', 'stroke-width': 1.5, 'pointer-events': 'none' }, O);
        });
      });
      // preview of the wire being drawn
      var wsrc = null, wpts = null;
      if (this.drag && this.drag.type === 'wire' && this.drag.moved && this.mouse) { wsrc = this.drag.start; wpts = []; }
      if (this.wiring && this.mouse) { wsrc = this.wiring.start; wpts = this.wiring.points; }
      if (wsrc) {
        var a = [wsrc.x, wsrc.y], m = [snap(this.mouse.x), snap(this.mouse.y)];
        if (this.hoverPin) m = [this.hoverPin.x, this.hoverPin.y];
        var pts = R.orthoJoin([a].concat(wpts, [m]), true, true);
        R.el('path', { d: pts.map(function (q, i) { return (i ? 'L' : 'M') + q[0] + ',' + q[1]; }).join(' '), fill: 'none', stroke: '#2563eb', 'stroke-width': 1.6, 'stroke-dasharray': '6 4', 'pointer-events': 'none' }, O);
        if (wsrc.tap) R.el('circle', { cx: a[0], cy: a[1], r: 3.2, fill: '#2563eb', 'pointer-events': 'none' }, O);
      }
      if (this.drag && this.drag.type === 'band' && this.drag.p1) {
        var b0 = this.drag.p0, b1 = this.drag.p1;
        R.el('rect', { x: Math.min(b0.x, b1.x), y: Math.min(b0.y, b1.y), width: Math.abs(b1.x - b0.x), height: Math.abs(b1.y - b0.y), fill: 'rgba(37,99,235,0.08)', stroke: '#2563eb', 'stroke-width': 1 / s, 'stroke-dasharray': (4 / s) + ' ' + (3 / s), 'pointer-events': 'none' }, O);
      }
      if (this.place && this.mouse) {
        var gc = this.ghostComp();
        if (gc) { var gg = R.el('g', { opacity: 0.55, 'pointer-events': 'none' }, O); if (gc.type === 'NOTE') R.text(gg, gc.x, gc.y + 14, 'T1', { size: 14, fill: '#2563eb' }); else R.drawComp(gg, gc, { stroke: '#2563eb' }); }
      }
      if (vals) this.drawSimBadges(O, vals);
    }
    this.ink.draw();
    this.applyView();
    this.updateStatus();
    this.updateProps();
    this.paintPalette();
  };
  CircuitEditor.prototype.pinLabel = function (hp) {
    var c = this.byId()[hp.comp], t = T(c);
    if (t === 'IN' || t === 'OUT') return (t === 'IN' ? 'input ' : 'output ') + R.prettify(c.name || c.id);
    return c.id + '.' + hp.pin + '  (' + t + ' ' + (hp.dir === 'in' ? 'input' : 'output') + ')';
  };
  CircuitEditor.prototype.drawSimBadges = function (O, vals) {
    this.net.components.forEach(function (c) {
      var t = T(c);
      if (t !== 'IN' && t !== 'OUT') return;
      var v = t === 'IN' ? vals.pins[c.id + '.out'] : vals.outputs[c.name !== undefined ? c.name : c.id];
      var col = v === 1 ? '#16a34a' : v === 0 ? '#1e3a8a' : '#9ca3af';
      var x = t === 'IN' ? c.x + 28 : c.x + 30 + R.mathTextW(c.name || c.id, 15) + 8, y = c.y + 10;
      R.el('rect', { x: x - 7, y: y - 8, width: 14, height: 16, rx: 3, fill: col, 'pointer-events': 'none' }, O);
      R.text(O, x, y + 4.5, v === undefined ? '?' : String(v), { size: 12, anchor: 'middle', fill: '#fff', plain: true, family: R.SANS, weight: 'bold' }).setAttribute('pointer-events', 'none');
    });
  };
  CircuitEditor.prototype.paintPalette = function () {
    var self = this;
    if (!this.el) return;
    Array.prototype.forEach.call(this.el.querySelectorAll('.pal'), function (b) { b.classList.toggle('on', !!(self.place && self.place.type === b.getAttribute('data-type'))); });
    if (this.simBtn) { this.simBtn.classList.toggle('on', this.simOn); this.simBtn.innerHTML = this.simOn ? '■ Stop sim' : '▶ Simulate'; }
    if (this.clockBtn) { var ff = this.net.components.some(function (c) { return S.FLOPS[T(c)]; }); this.clockBtn.style.display = this.simOn && ff ? '' : 'none'; this.resetBtn.style.display = this.simOn && ff ? '' : 'none'; }
  };
  CircuitEditor.prototype.updateStatus = function () {
    if (!this.status) return;
    var msg;
    if (this.o.readOnly) msg = '';
    else if (this.ink.mode) msg = this.ink.mode === 'pen' ? 'Pen: draw freely (press P or Esc to stop).' : 'Eraser: drag over pen strokes.';
    else if (this.place) msg = this.place.type === 'NOTE' ? 'Click where the label goes, then type it (e.g. T1, F2′). Esc cancels.' : 'Click to place ' + (NAMES[this.place.type] || this.place.type) + (GATES[this.place.type] ? ' with ' + this.placeN + ' inputs (keys 2-8 change it)' : '') + '. Shift+click places several. Esc cancels.';
    else if (this.wiring) msg = 'Wiring: click the other pin' + (this.wiring.start.dir === 'in' ? ' (or a wire to branch from it)' : '') + '. Click empty space to add a bend. Esc / right-click cancels.';
    else msg = 'Drag from a pin to another pin to wire · drag from a wire to branch (dot) · click a part in the palette, then click to place · double-click to rename · Del deletes · Ctrl+Z undo · ? for all keys';
    var warn = '';
    if (this.practice && !this.place && !this.wiring) {
      if (this.floating) warn = '⚠ ' + this.floating + ' unconnected input pin' + (this.floating > 1 ? 's' : '') + ' (red circles)';
      var bad = this.net.components.filter(function (c) { return !this.allowed[T(c)]; }, this).map(T);
      if (bad.length) warn += (warn ? ' · ' : '⚠ ') + 'not allowed here: ' + bad.join(', ');
    }
    this.status.innerHTML = '';
    this.status.appendChild(h('span', { text: msg }));
    if (warn) this.status.appendChild(h('span', { 'class': 'warn', text: warn }));
  };

  // ------------------------------------------------------------------ properties bar
  CircuitEditor.prototype.updateProps = function () {
    var self = this, P = this.props;
    if (!P) return;
    var ids = Object.keys(this.sel.comps), byId = this.byId();
    var sig = JSON.stringify(ids.map(function (id) { return byId[id]; })) + (this.place ? this.place.type + this.placeN : '');
    if (sig === this._propSig) return;
    this._propSig = sig;
    P.innerHTML = '';
    if (this.place && GATES[this.place.type]) {
      P.appendChild(h('span', { 'class': 'prop-title', text: 'New ' + this.place.type + ':' }));
      P.appendChild(this.counter(this.placeN, function (n) { self.placeN = n; self._propSig = null; self.draw(); }));
      P.appendChild(h('span', { 'class': 'muted', text: 'inputs (keys 2-8)' }));
      return;
    }
    if (!ids.length) {
      P.appendChild(h('span', { 'class': 'muted', text: 'Select a part to see its properties (inputs, name, label, bubbles...).' }));
      return;
    }
    var comps = ids.map(function (id) { return byId[id]; }).filter(Boolean);
    var gates = comps.filter(function (c) { return GATES[T(c)]; });
    if (comps.length > 1) {
      P.appendChild(h('span', { 'class': 'prop-title', text: comps.length + ' parts selected' }));
      if (gates.length) {
        P.appendChild(h('span', { 'class': 'muted', text: 'gate inputs:' }));
        P.appendChild(this.counter(+gates[0].n || 2, function (n) { self.setInputs(gates.map(function (g) { return g.id; }), n); }));
      }
      return;
    }
    var c = comps[0], t = T(c);
    P.appendChild(h('span', { 'class': 'prop-title', text: (NAMES[t] || t) + ' ' + (t === 'IN' || t === 'OUT' ? '' : c.id) }));
    function textProp(label, key, width) {
      var inp = h('input', { type: 'text', 'class': 'prop-input', value: R.prettify(c[key] || ''), spellcheck: 'false' });
      if (width) inp.style.width = width + 'px';
      inp.addEventListener('keydown', function (ev) { ev.stopPropagation(); if (ev.key === "'") { ev.preventDefault(); UI.insertAt(inp, '′'); } if (ev.key === 'Enter') inp.blur(); });
      inp.addEventListener('change', function () { var v = UI.plainPrime(inp.value).trim(); self.mutate(function () { if (v) c[key] = v; else delete c[key]; }); });
      P.appendChild(h('label', { 'class': 'prop' }, [h('span', { text: label }), inp]));
    }
    function select(label, key, options, conv) {
      var s = h('select', { 'class': 'prop-select' });
      options.forEach(function (op) { var e = h('option', { value: op[0], text: op[1] }); if (String(c[key] === undefined ? op[2] ? op[0] : '' : c[key]) === String(op[0])) e.selected = true; s.appendChild(e); });
      s.addEventListener('change', function () { self.mutate(function () { c[key] = conv ? conv(s.value) : s.value; self.dropBadWires(); }); });
      P.appendChild(h('label', { 'class': 'prop' }, [h('span', { text: label }), s]));
    }
    if (t === 'IN' || t === 'OUT') textProp('name', 'name', 70);
    if (GATES[t]) {
      P.appendChild(h('span', { 'class': 'muted', text: 'inputs' }));
      P.appendChild(this.counter(+c.n || 2, function (n) { self.setInputs([c.id], n); }));
      var bub = h('span', { 'class': 'bubbles' }, [h('span', { 'class': 'muted', text: 'input bubbles:' })]);
      for (var i = 0; i < (+c.n || 2); i++) (function (i) {
        var on = (c.invert || []).indexOf(i) >= 0;
        bub.appendChild(btn((on ? '●' : '○') + ' ' + (i + 1), 'Inversion bubble on input ' + (i + 1) + ' (Mano Fig P4.16 style)', function () {
          self.mutate(function () {
            var inv = (c.invert || []).slice(), k = inv.indexOf(i);
            if (k >= 0) inv.splice(k, 1); else inv.push(i);
            inv.sort(); if (inv.length) c.invert = inv; else delete c.invert;
          });
        }, 'tb small' + (on ? ' on' : '')));
      })(i);
      P.appendChild(bub);
    }
    if (t === 'TRI') select('enable', 'active', [['high', 'active-high (1 = on)', true], ['low', 'active-low (bubble)']]);
    if (t === 'MUX') {
      select('size', 'size', [['2', '2×1'], ['4', '4×1', true], ['8', '8×1']], Number);
      var cb = h('input', { type: 'checkbox' }); cb.checked = !!(c.en === true || c.enable === 'high');
      cb.addEventListener('change', function () { self.mutate(function () { if (cb.checked) c.en = true; else { delete c.en; delete c.enable; } self.dropBadWires(); }); });
      P.appendChild(h('label', { 'class': 'prop' }, [cb, h('span', { text: 'enable pin E' })]));
    }
    if (t === 'DEC') {
      select('size', 'n', [['2', '2×4', true], ['3', '3×8']], Number);
      select('enable', 'enable', [['none', 'none', true], ['high', 'E active-high'], ['low', 'E active-low']]);
    }
    if (t === 'ENC') select('size', 'n', [['4', '4×2 priority', true], ['8', '8×3 priority']], Number);
    if (S.FLOPS[t]) {
      var ts = h('select', { 'class': 'prop-select' });
      [['DFF', 'D'], ['TFF', 'T'], ['JKFF', 'JK']].forEach(function (op) { var e = h('option', { value: op[0], text: op[1] }); if (t === op[0]) e.selected = true; ts.appendChild(e); });
      ts.addEventListener('change', function () { self.mutate(function () { c.type = ts.value; self.dropBadWires(); }); });
      P.appendChild(h('label', { 'class': 'prop' }, [h('span', { text: 'flip-flop' }), ts]));
      select('clock edge', 'edge', [['pos', 'positive (↑)', true], ['neg', 'negative (↓)']]);
    }
    if (t === 'CONST') select('value', 'value', [['0', '0', true], ['1', '1']], Number);
    if (t !== 'IN' && t !== 'OUT' && t !== 'CONST') textProp('label', 'label', 60);
  };
  CircuitEditor.prototype.counter = function (n, set) {
    var wrap = h('span', { 'class': 'counter' });
    wrap.appendChild(btn('−', 'fewer inputs (−)', function () { if (n > 2) set(n - 1); }, 'tb small'));
    wrap.appendChild(h('b', { text: String(n) }));
    wrap.appendChild(btn('+', 'more inputs (+)', function () { if (n < 8) set(n + 1); }, 'tb small'));
    return wrap;
  };
  CircuitEditor.prototype.setInputs = function (ids, n) {
    var self = this, byId = this.byId();
    n = Math.max(2, Math.min(8, n));
    this.mutate(function () {
      ids.forEach(function (id) {
        var c = byId[id];
        if (!c || !GATES[T(c)]) return;
        c.n = n;
        if (c.invert) { c.invert = c.invert.filter(function (i) { return i < n; }); if (!c.invert.length) delete c.invert; }
      });
      self.dropBadWires();
    });
  };
  CircuitEditor.prototype.dropBadWires = function () {
    var byId = this.byId(), n0 = this.net.wires.length;
    this.net.wires = this.net.wires.filter(function (w) { return !!R.resolveWire(w, byId); });
    if (this.net.wires.length < n0) toast('Removed ' + (n0 - this.net.wires.length) + ' wire(s) to pins that no longer exist.');
  };

  // ------------------------------------------------------------------ history
  CircuitEditor.prototype.snapshot = function () { return JSON.stringify({ n: this.net, i: this.ink.strokes }); };
  CircuitEditor.prototype.pushUndo = function (snap) { this.undoStack.push(snap || this.snapshot()); if (this.undoStack.length > 300) this.undoStack.shift(); this.redoStack = []; };
  CircuitEditor.prototype.beforeChange = function () { this.pushUndo(); };
  CircuitEditor.prototype.mutate = function (fn) { this.pushUndo(); fn(); this._propSig = null; this.draw(); this.changed(); };
  CircuitEditor.prototype.restore = function (s) {
    var d = JSON.parse(s); this.net = d.n; this.ink.strokes = d.i;
    var byId = this.byId(), sel = this.sel;
    Object.keys(sel.comps).forEach(function (id) { if (!byId[id]) delete sel.comps[id]; });
    sel.wires = {}; sel.notes = {};
    this._propSig = null; this.draw(); this.changed();
  };
  CircuitEditor.prototype.undo = function () { if (!this.undoStack.length) return toast('Nothing to undo.'); this.redoStack.push(this.snapshot()); this.restore(this.undoStack.pop()); };
  CircuitEditor.prototype.redo = function () { if (!this.redoStack.length) return toast('Nothing to redo.'); this.undoStack.push(this.snapshot()); this.restore(this.redoStack.pop()); };
  CircuitEditor.prototype.changed = function () { if (this.o.onChange) this.o.onChange(); };

  // ------------------------------------------------------------------ hit testing
  CircuitEditor.prototype.pinAt = function (p, exclude) {
    var best = null, bd = Math.max(7, 11 / this.view.s);
    this.net.components.forEach(function (c) {
      var g = R.compGeom(c);
      Object.keys(g.pins).forEach(function (pn) {
        var q = g.pins[pn], x = c.x + q.x, y = c.y + q.y, d = Math.hypot(p.x - x, p.y - y);
        if (exclude && exclude.key === c.id + '.' + pn) return;
        if (d < bd) { bd = d; best = { x: x, y: y, comp: c.id, pin: pn, key: c.id + '.' + pn, dir: q.dir, side: q.side }; }
      });
    });
    return best;
  };
  function segDist(p, a, b) {
    var x = Math.max(Math.min(a[0], b[0]), Math.min(Math.max(a[0], b[0]), p.x)), y = Math.max(Math.min(a[1], b[1]), Math.min(Math.max(a[1], b[1]), p.y));
    return { d: Math.hypot(p.x - x, p.y - y), x: x, y: y };
  }
  CircuitEditor.prototype.wireAt = function (p) {
    var best = null, bd = Math.max(4, 6 / this.view.s);
    (this.paths || []).forEach(function (path, i) {
      if (!path) return;
      for (var k = 0; k + 1 < path.pts.length; k++) {
        var r = segDist(p, path.pts[k], path.pts[k + 1]);
        if (r.d < bd) { bd = r.d; best = { index: i, seg: k, x: r.x, y: r.y, net: path.net, path: path }; }
      }
    });
    return best;
  };
  CircuitEditor.prototype.compAt = function (p) {
    for (var i = this.net.components.length - 1; i >= 0; i--) {
      var c = this.net.components[i], g = R.compGeom(c), b = { x0: c.x + 2, y0: c.y - 1, x1: c.x + g.w - 2, y1: c.y + g.h + 1 }, t = T(c);
      if (t === 'IN') { b.x0 = c.x + 14 - R.mathTextW(c.name || c.id, 15) - 4; b.x1 = c.x + 34; }
      if (t === 'OUT') { b.x0 = c.x + 8; b.x1 = c.x + 30 + R.mathTextW(c.name || c.id, 15); }
      if (t === 'NOT' || t === 'BUF') { b.x0 = c.x + 8; b.x1 = c.x + 42; b.y0 = c.y - 2; b.y1 = c.y + 22; }
      if (p.x >= b.x0 && p.x <= b.x1 && p.y >= b.y0 && p.y <= b.y1) return c;
    }
    return null;
  };
  CircuitEditor.prototype.noteAt = function (p) {
    var notes = this.net.notes || [];
    for (var i = notes.length - 1; i >= 0; i--) {
      var n = notes[i], w = R.mathTextW(n.text, n.size || 14);
      if (p.x >= n.x - 3 && p.x <= n.x + w + 3 && p.y >= n.y - 15 && p.y <= n.y + 5) return i;
    }
    return -1;
  };
  CircuitEditor.prototype.segHandles = function (path) {
    var out = [], pts = path.pts;
    for (var k = 1; k + 2 < pts.length; k++) {
      var a = pts[k], b = pts[k + 1];
      if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 12) continue;
      out.push({ k: k, x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2, vertical: Math.abs(a[0] - b[0]) < 0.01 });
    }
    return out;
  };
  CircuitEditor.prototype.handleAt = function (p) {
    var self = this, found = null, rad = Math.max(5, 7 / this.view.s);
    Object.keys(this.sel.wires).forEach(function (wi) {
      var path = self.paths[wi]; if (!path) return;
      self.segHandles(path).forEach(function (hd) { if (Math.abs(p.x - hd.x) <= rad && Math.abs(p.y - hd.y) <= rad) found = { wire: +wi, k: hd.k, vertical: hd.vertical }; });
    });
    return found;
  };

  // ------------------------------------------------------------------ placing
  CircuitEditor.prototype.startPlace = function (type) {
    if (this.o.readOnly) return;
    if (type !== 'NOTE' && !this.allowed[type]) { toast(type + ' is not allowed in this question (allowed: ' + this.palette.join(', ') + ').', 'error'); return; }
    this.cancelWiring();
    this.ink.setMode(null);
    this.place = { type: type };
    this.svg.focus();
    this._propSig = null;
    this.draw();
  };
  CircuitEditor.prototype.newComp = function (type) {
    var comps = this.net.components, c = { type: type };
    if (type === 'IN') {
      var used = {}; comps.forEach(function (q) { if (T(q) === 'IN') used[q.name] = 1; });
      var pool = (this.cfg.inputs || []).concat(['x', 'y', 'z', 'w', 'A', 'B', 'C', 'D', 'a', 'b', 'c', 'd']);
      c.name = pool.filter(function (n) { return !used[n]; })[0] || 'in';
      c.id = uniqueId(comps, c.name);
    } else if (type === 'OUT') {
      var usedO = {}; comps.forEach(function (q) { if (T(q) === 'OUT') usedO[q.name] = 1; });
      var poolO = (this.cfg.outputs || []).concat(['F', 'G', 'H', 'F1', 'F2', 'Y', 'S', 'C']);
      c.name = poolO.filter(function (n) { return !usedO[n]; })[0] || 'out';
      c.id = uniqueId(comps, c.name);
    } else {
      var k = 1, ids = {}; comps.forEach(function (q) { ids[q.id] = 1; });
      while (ids['g' + k]) k++;
      c.id = 'g' + k;
      if (GATES[type]) c.n = this.placeN;
      if (type === 'MUX') c.size = 4;
      if (type === 'DEC') { c.n = 2; c.enable = 'none'; }
      if (type === 'ENC') c.n = 4;
      if (type === 'CONST') c.value = 1;
    }
    return c;
  };
  CircuitEditor.prototype.ghostComp = function () {
    if (!this.place || !this.mouse) return null;
    if (this.place.type === 'NOTE') return { type: 'NOTE', x: snap(this.mouse.x), y: snap(this.mouse.y) - 10 };
    var c = { id: '_ghost', type: this.place.type, n: GATES[this.place.type] ? this.placeN : undefined, name: this.place.type === 'IN' ? 'x' : 'F', size: 4 };
    var g = R.compGeom(c);
    c.x = snap(this.mouse.x - g.w / 2); c.y = snap(this.mouse.y - g.h / 2);
    return c;
  };
  CircuitEditor.prototype.placeAt = function (p, keep) {
    var self = this, type = this.place.type;
    if (type === 'NOTE') {
      var x = snap(p.x), y = snap(p.y) + 4;
      this.place = null;
      this.editText('', x, y, function (v) { if (!v.trim()) return; self.mutate(function () { self.net.notes.push({ text: v.trim(), x: x, y: y }); }); });
      return;
    }
    var c = this.newComp(type), g = R.compGeom(c);
    c.x = snap(p.x - g.w / 2); c.y = snap(p.y - g.h / 2);
    this.mutate(function () { self.net.components.push(c); self.sel = { comps: {}, wires: {}, notes: {} }; self.sel.comps[c.id] = 1; });
    if (!keep) this.place = null;
    this._propSig = null;
    this.draw();
  };

  // ------------------------------------------------------------------ wiring
  CircuitEditor.prototype.cancelWiring = function () { if (this.wiring) { this.wiring = null; this.draw(); } };
  CircuitEditor.prototype.driversOf = function (key) {
    var byId = this.byId(), out = [];
    this.net.wires.forEach(function (w, i) { var r = R.resolveWire(w, byId); if (r && r.dst.key === key) out.push({ i: i, src: r.src.key }); });
    return out;
  };
  CircuitEditor.prototype.isTri = function (key) { var c = this.byId()[key.split('.')[0]]; return c && T(c) === 'TRI'; };
  // add a wire from driver key -> input key with points (driver-first order); tapPoint marks a branch
  CircuitEditor.prototype.addWire = function (srcKey, dstKey, points, tap) {
    var self = this;
    if (srcKey.split('.')[0] === dstKey.split('.')[0] && false) return;
    var existing = this.driversOf(dstKey);
    if (existing.some(function (e) { return e.src === srcKey; })) { toast('Those pins are already connected.'); return false; }
    this.mutate(function () {
      if (existing.length) {
        var bus = self.isTri(srcKey) && existing.every(function (e) { return self.isTri(e.src); });
        if (!bus) {
          var drop = {}; existing.forEach(function (e) { drop[e.i] = 1; });
          self.net.wires = self.net.wires.filter(function (w, i) { return !drop[i]; });
          toast('Replaced the old connection to ' + dstKey + ' (an input can have only one driver).');
        }
      }
      var w = { from: srcKey, to: dstKey };
      var pts = (points || []).map(function (q) { return [snap(q[0]), snap(q[1])]; });
      if (tap) { w.tap = true; pts.unshift([tap[0], tap[1]]); }
      if (pts.length) w.points = pts;
      self.net.wires.push(w);
      self.sel.wires = {}; self.sel.comps = {};
    });
    return true;
  };
  // start: {pin info} or {tap:true, net, x, y}; target: pin info or wire hit
  CircuitEditor.prototype.finishWire = function (start, target, waypoints) {
    waypoints = waypoints || [];
    var self = this;
    if (target.key !== undefined && target.dir) { // a pin
      if (start.tap) {
        if (target.dir !== 'in') { toast('A branch must end on an input pin.', 'error'); return false; }
        return this.addWire(start.net, target.key, waypoints, [start.x, start.y]);
      }
      if (start.key === target.key) return false;
      if (start.dir === 'out' && target.dir === 'in') return this.addWire(start.key, target.key, waypoints);
      if (start.dir === 'in' && target.dir === 'out') return this.addWire(target.key, start.key, waypoints.slice().reverse());
      if (start.dir === 'in' && target.dir === 'in') {
        var ds = this.driversOf(start.key), dt = this.driversOf(target.key);
        if (ds.length && !dt.length) return this.addWire(ds[0].src, target.key, []);
        if (dt.length && !ds.length) return this.addWire(dt[0].src, start.key, []);
        toast(ds.length ? 'Both inputs are already driven.' : 'Two inputs cannot drive each other: connect an output (or an input pin of the circuit) to them.', 'error');
        return false;
      }
      toast(self.isTri(start.key) && self.isTri(target.key) ? 'To build a bus, wire each three-state output to the same input (e.g. the output pin).' : 'Two outputs cannot be connected together.', 'error');
      return false;
    }
    // a wire (branch point)
    if (start.tap) { toast('Finish the branch on an input pin.', 'error'); return false; }
    if (start.dir === 'in') return this.addWire(target.net, start.key, waypoints.slice().reverse(), [target.x, target.y]);
    toast('An output cannot be connected to another wire. Drag from the wire to the input instead.', 'error');
    return false;
  };
  function tapPoint(hit) {
    var a = hit.path.pts[hit.seg], b = hit.path.pts[hit.seg + 1], x = hit.x, y = hit.y;
    if (Math.abs(a[1] - b[1]) < 0.01) { x = Math.max(Math.min(a[0], b[0]), Math.min(Math.max(a[0], b[0]), snap(x))); y = a[1]; }
    else if (Math.abs(a[0] - b[0]) < 0.01) { y = Math.max(Math.min(a[1], b[1]), Math.min(Math.max(a[1], b[1]), snap(y))); x = a[0]; }
    return { tap: true, net: hit.net, x: x, y: y, dir: 'out' };
  }

  // ------------------------------------------------------------------ pointer handling
  CircuitEditor.prototype.bind = function () {
    var self = this, svg = this.svg;
    this.ink.attach(svg);
    svg.addEventListener('contextmenu', function (ev) { ev.preventDefault(); });
    svg.addEventListener('pointerdown', function (ev) { self.onDown(ev); });
    svg.addEventListener('pointermove', function (ev) { self.onMove(ev); });
    svg.addEventListener('pointerup', function (ev) { self.onUp(ev); });
    svg.addEventListener('pointercancel', function () { self.drag = null; self.draw(); });
    svg.addEventListener('lostpointercapture', function () { if (self.drag && self.drag.type !== 'band' && self.drag.type !== 'wire') { /* keep */ } });
    svg.addEventListener('pointerleave', function () { if (!self.drag) { self.mouse = null; self.hoverPin = null; self.requestDraw(); } });
    svg.addEventListener('dblclick', function (ev) { self.onDbl(ev); });
    svg.addEventListener('keydown', function (ev) { self.onKey(ev); });
    svg.addEventListener('keyup', function (ev) { if (ev.key === ' ') self.space = false; });
    svg.addEventListener('blur', function () { self.space = false; });
    svg.addEventListener('wheel', function (ev) {
      if (!(ev.ctrlKey || ev.metaKey)) return;
      ev.preventDefault();
      var r = svg.getBoundingClientRect();
      self.zoomBy(ev.deltaY < 0 ? 1.12 : 1 / 1.12, ev.clientX - r.left, ev.clientY - r.top);
    }, { passive: false });
    // drag from the palette and release on the canvas
    document.addEventListener('pointerup', function (ev) {
      if (!self.paletteDrag) return;
      self.paletteDrag = false;
      var r = svg.getBoundingClientRect();
      if (self.place && ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom) {
        self.placeAt(UI.svgPoint(self.vp, ev), ev.shiftKey);
      }
    });
  };
  CircuitEditor.prototype.onDown = function (ev) {
    var svg = this.svg, p = UI.svgPoint(this.vp, ev);
    svg.focus({ preventScroll: true });
    this.mouse = p;
    if (ev.button === 2) { if (this.wiring || this.place) { this.wiring = null; this.place = null; this._propSig = null; this.draw(); } return; }
    if (ev.button === 1 || (ev.button === 0 && this.space)) {
      ev.preventDefault();
      this.drag = { type: 'pan', sx: ev.clientX, sy: ev.clientY, vx: this.view.x, vy: this.view.y };
      try { svg.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
      return;
    }
    if (ev.button !== 0) return;
    ev.preventDefault();
    if (this.place) { if (!this.paletteDrag) this.placeAt(p, ev.shiftKey); return; }
    if (this.wiring) {
      var tp = this.pinAt(p, this.wiring.start.key ? this.wiring.start : null), tw = tp ? null : this.wireAt(p);
      if (tp) { if (this.finishWire(this.wiring.start, tp, this.wiring.points) !== false) this.wiring = null; }
      else if (tw && (this.wiring.start.dir === 'in' && !this.wiring.start.tap)) { if (this.finishWire(this.wiring.start, tapPoint(tw), this.wiring.points) !== false) this.wiring = null; }
      else this.wiring.points.push([snap(p.x), snap(p.y)]);
      this.draw();
      return;
    }
    try { svg.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
    var pin = this.pinAt(p);
    if (pin) { this.drag = { type: 'wire', start: pin, p0: p, moved: false }; this.draw(); return; }
    var hd = this.handleAt(p);
    if (hd) { this.drag = { type: 'seg', h: hd, p0: p, snap: this.snapshot(), moved: false, pts: this.paths[hd.wire].pts.map(function (q) { return q.slice(); }) }; return; }
    var comp = this.compAt(p), note = comp ? -1 : this.noteAt(p), wire = comp || note >= 0 ? null : this.wireAt(p);
    if (wire) {
      if (!ev.shiftKey) this.sel = { comps: {}, wires: {}, notes: {} };
      if (ev.shiftKey && this.sel.wires[wire.index]) delete this.sel.wires[wire.index]; else this.sel.wires[wire.index] = 1;
      this.drag = { type: 'branch', hit: wire, p0: p, moved: false };
      this._propSig = null; this.draw();
      return;
    }
    if (comp || note >= 0) {
      var key = comp ? comp.id : null, wasSel = comp ? !!this.sel.comps[key] : !!this.sel.notes[note];
      if (!wasSel) {
        if (!ev.shiftKey) this.sel = { comps: {}, wires: {}, notes: {} };
        if (comp) this.sel.comps[key] = 1; else this.sel.notes[note] = 1;
      }
      this.drag = { type: 'move', p0: p, moved: false, snap: this.snapshot(), comp: comp, note: note, toggle: ev.shiftKey && wasSel, orig: this.selectionOrigins() };
      this._propSig = null; this.draw();
      return;
    }
    if (!ev.shiftKey) { this.sel = { comps: {}, wires: {}, notes: {} }; this._propSig = null; }
    this.drag = { type: 'band', p0: p, p1: null, add: ev.shiftKey };
    this.draw();
  };
  CircuitEditor.prototype.selectionOrigins = function () {
    var self = this, byId = this.byId(), o = { comps: {}, notes: {}, wires: {} };
    Object.keys(this.sel.comps).forEach(function (id) { if (byId[id]) o.comps[id] = [byId[id].x, byId[id].y]; });
    Object.keys(this.sel.notes).forEach(function (i) { var n = self.net.notes[i]; if (n) o.notes[i] = [n.x, n.y]; });
    this.net.wires.forEach(function (w, i) {
      var a = w.from.split('.')[0], b = w.to.split('.')[0];
      if (w.points && o.comps[a] && o.comps[b]) o.wires[i] = w.points.map(function (q) { return q.slice(); });
    });
    return o;
  };
  CircuitEditor.prototype.onMove = function (ev) {
    var p = UI.svgPoint(this.vp, ev), d = this.drag;
    this.mouse = p;
    if (!d) {
      var hp = this.ink.mode ? null : this.pinAt(p);
      var changed = (hp && hp.key) !== (this.hoverPin && this.hoverPin.key);
      this.hoverPin = hp;
      this.svg.style.cursor = this.place ? 'copy' : hp ? 'crosshair' : this.wiring ? 'crosshair' : (this.handleAt(p) ? 'move' : (this.compAt(p) || this.noteAt(p) >= 0) ? 'move' : this.wireAt(p) ? 'pointer' : 'default');
      if (changed || this.place || this.wiring) this.requestDraw();
      return;
    }
    if (d.type === 'pan') { this.view.x = d.vx + ev.clientX - d.sx; this.view.y = d.vy + ev.clientY - d.sy; this.applyView(); return; }
    var dist = Math.hypot(p.x - d.p0.x, p.y - d.p0.y) * this.view.s;
    if (dist > 4) d.moved = true;
    if (d.type === 'wire') { this.hoverPin = this.pinAt(p, d.start); if (d.moved) this.requestDraw(); return; }
    if (d.type === 'branch') {
      if (d.moved) { this.drag = { type: 'wire', start: tapPoint(d.hit), p0: d.p0, moved: true }; this.sel.wires = {}; this.requestDraw(); }
      return;
    }
    if (d.type === 'band') { if (d.moved) { d.p1 = p; this.requestDraw(); } return; }
    if (d.type === 'seg') {
      if (!d.moved) return;
      var pts = d.pts.map(function (q) { return q.slice(); }), k = d.h.k;
      if (d.h.vertical) { var nx = snap(pts[k][0] + p.x - d.p0.x); pts[k][0] = nx; pts[k + 1][0] = nx; }
      else { var ny = snap(pts[k][1] + p.y - d.p0.y); pts[k][1] = ny; pts[k + 1][1] = ny; }
      var w = this.net.wires[d.h.wire];
      w.points = R.simplify(pts).slice(w.tap ? 0 : 1, -1);
      if (!w.points.length) delete w.points;
      this.requestDraw();
      return;
    }
    if (d.type === 'move' && d.moved) {
      var dx = snap(p.x - d.p0.x), dy = snap(p.y - d.p0.y), self = this, byId = this.byId();
      var ids = Object.keys(d.orig.comps);
      if (ids.length === 1 && !Object.keys(d.orig.notes).length) dy += this.alignNudge(byId[ids[0]], d.orig.comps[ids[0]], dx, dy);
      ids.forEach(function (id) { var c = byId[id]; if (c) { c.x = d.orig.comps[id][0] + dx; c.y = d.orig.comps[id][1] + dy; } });
      Object.keys(d.orig.notes).forEach(function (i) { var n = self.net.notes[i]; if (n) { n.x = d.orig.notes[i][0] + dx; n.y = d.orig.notes[i][1] + dy; } });
      Object.keys(d.orig.wires).forEach(function (i) { var w = self.net.wires[i]; if (w) w.points = d.orig.wires[i].map(function (q) { return [q[0] + dx, q[1] + dy]; }); });
      this.requestDraw();
    }
  };
  // when moving one part, snap it so a connected wire becomes perfectly straight if it is almost straight
  CircuitEditor.prototype.alignNudge = function (c, orig, dx, dy) {
    if (!c) return 0;
    var byId = this.byId(), g = R.compGeom(c), best = 0, bd = 7;
    this.net.wires.forEach(function (w) {
      if (w.points && w.points.length) return;
      var a = R.splitRef(w.from), b = R.splitRef(w.to), mine = a.id === c.id ? a : b.id === c.id ? b : null, other = mine === a ? b : a;
      if (!mine || a.id === b.id || !byId[other.id] || !g.pins[mine.pin]) return;
      var op = R.pinAbs(byId[other.id], other.pin);
      if (!op || op.side === 'T' || op.side === 'B' || g.pins[mine.pin].side === 'T' || g.pins[mine.pin].side === 'B') return;
      var y = orig[1] + dy + g.pins[mine.pin].y, diff = op.y - y;
      if (Math.abs(diff) > 0 && Math.abs(diff) < bd) { bd = Math.abs(diff); best = diff; }
    });
    return best;
  };
  CircuitEditor.prototype.onUp = function (ev) {
    var d = this.drag, p = UI.svgPoint(this.vp, ev);
    this.drag = null;
    try { this.svg.releasePointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
    if (!d) return;
    if (d.type === 'wire') {
      var tp = this.pinAt(p, d.start.key ? d.start : null);
      if (tp && d.moved) this.finishWire(d.start, tp, []);
      else if (!d.moved) { this.wiring = { start: d.start, points: [] }; }
      else {
        var tw = this.wireAt(p);
        if (tw && d.start.dir === 'in' && !d.start.tap) this.finishWire(d.start, tapPoint(tw), []);
        else { this.wiring = { start: d.start, points: [[snap(p.x), snap(p.y)]] }; toast('Wire bent here. Click the target pin to finish (Esc cancels).'); }
      }
      this.hoverPin = this.pinAt(p);
      this.draw();
      return;
    }
    if (d.type === 'seg') { if (d.moved) { this.pushUndo(d.snap); this.changed(); } this.draw(); return; }
    if (d.type === 'move') {
      if (d.moved) { this.pushUndo(d.snap); this.changed(); }
      else if (d.comp && this.simOn && T(d.comp) === 'IN') { var nm = d.comp.name || d.comp.id; this.inputs[nm] = this.inputs[nm] ? 0 : 1; }
      else if (d.toggle) { if (d.comp) delete this.sel.comps[d.comp.id]; else delete this.sel.notes[d.note]; }
      else if (!ev.shiftKey) { this.sel = { comps: {}, wires: {}, notes: {} }; if (d.comp) this.sel.comps[d.comp.id] = 1; else this.sel.notes[d.note] = 1; }
      this._propSig = null; this.draw();
      return;
    }
    if (d.type === 'band') {
      if (d.p1) {
        var x0 = Math.min(d.p0.x, d.p1.x), x1 = Math.max(d.p0.x, d.p1.x), y0 = Math.min(d.p0.y, d.p1.y), y1 = Math.max(d.p0.y, d.p1.y), self = this;
        this.net.components.forEach(function (c) { var b = R.compBounds(c); if (b.x1 >= x0 && b.x0 <= x1 && b.y1 >= y0 && b.y0 <= y1) self.sel.comps[c.id] = 1; });
        (this.net.notes || []).forEach(function (n, i) { if (n.x >= x0 && n.x <= x1 && n.y >= y0 && n.y <= y1) self.sel.notes[i] = 1; });
        this.net.wires.forEach(function (w, i) { if (self.sel.comps[w.from.split('.')[0]] && self.sel.comps[w.to.split('.')[0]]) self.sel.wires[i] = 1; });
      }
      this._propSig = null; this.draw();
      return;
    }
    this.draw();
  };
  CircuitEditor.prototype.onDbl = function (ev) {
    var self = this, p = UI.svgPoint(this.vp, ev), comp = this.compAt(p), note = comp ? -1 : this.noteAt(p);
    if (this.place || this.wiring) return;
    if (comp) {
      var t = T(comp), key = t === 'IN' || t === 'OUT' ? 'name' : 'label', g = R.compGeom(comp);
      var ax = t === 'IN' ? comp.x - 30 : t === 'OUT' ? comp.x + 20 : comp.x + g.w / 2 - 30, ay = t === 'IN' || t === 'OUT' ? comp.y : comp.y - 22;
      this.editText(comp[key] || '', ax, ay, function (v) {
        v = v.trim();
        self.mutate(function () { if (v) comp[key] = v; else if (key === 'label') delete comp.label; });
      }, true);
      return;
    }
    if (note >= 0) {
      var n = this.net.notes[note];
      this.editText(n.text, n.x, n.y - 14, function (v) { self.mutate(function () { if (v.trim()) n.text = v.trim(); else self.net.notes.splice(note, 1); }); }, true);
      return;
    }
    var w = this.wireAt(p);
    if (w) { var wire = this.net.wires[w.index]; if (wire.points) this.mutate(function () { delete wire.points; delete wire.tap; }); toast('Wire re-routed automatically.'); }
  };
  CircuitEditor.prototype.editText = function (value, mx, my, cb, isModel) {
    var m = this.vp.getScreenCTM(), r = this.host.getBoundingClientRect();
    var x = m.a * mx + m.e - r.left, y = m.d * my + m.f - r.top;
    var self = this;
    UI.inlineInput(this.host, x, y, value, cb, { width: 90, prime: true, after: function () { self.svg.focus({ preventScroll: true }); } });
    void isModel;
  };

  // ------------------------------------------------------------------ keyboard
  CircuitEditor.prototype.onKey = function (ev) {
    var k = ev.key, ctrl = ev.ctrlKey || ev.metaKey, self = this;
    if (ctrl && (k === 'z' || k === 'Z') && !ev.shiftKey) { ev.preventDefault(); return this.undo(); }
    if (ctrl && (k === 'y' || k === 'Y' || ((k === 'z' || k === 'Z') && ev.shiftKey))) { ev.preventDefault(); return this.redo(); }
    if (ctrl && (k === 'd' || k === 'D')) { ev.preventDefault(); return this.duplicate(); }
    if (ctrl && (k === 'a' || k === 'A')) { ev.preventDefault(); this.selectAll(); return; }
    if (ctrl || ev.altKey) return;
    if (k === ' ') { ev.preventDefault(); this.space = true; return; }
    if (k === 'Escape') {
      ev.preventDefault();
      if (this.ink.mode) this.ink.setMode(null);
      else if (this.wiring || this.place) { this.wiring = null; this.place = null; }
      else this.sel = { comps: {}, wires: {}, notes: {} };
      this._propSig = null; this.draw(); return;
    }
    if (k === 'Delete' || k === 'Backspace') { ev.preventDefault(); return this.deleteSel(); }
    var arrows = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[k];
    if (arrows) { ev.preventDefault(); return this.nudge(arrows[0] * GRID * (ev.shiftKey ? 2 : 1), arrows[1] * GRID * (ev.shiftKey ? 2 : 1)); }
    if (/^[2-8]$/.test(k)) {
      ev.preventDefault();
      var gates = Object.keys(this.sel.comps).filter(function (id) { var c = self.byId()[id]; return c && GATES[T(c)]; });
      if (this.place && GATES[this.place.type]) { this.placeN = +k; this._propSig = null; this.draw(); }
      else if (gates.length) this.setInputs(gates, +k);
      else { this.placeN = +k; toast('New gates will have ' + k + ' inputs.'); }
      return;
    }
    if (k === '+' || k === '=' || k === '-') {
      var g2 = Object.keys(this.sel.comps).filter(function (id) { var c = self.byId()[id]; return c && GATES[T(c)]; });
      if (g2.length) { ev.preventDefault(); var c0 = this.byId()[g2[0]]; this.setInputs(g2, (+c0.n || 2) + (k === '-' ? -1 : 1)); }
      return;
    }
    if (k === '0') { ev.preventDefault(); return this.fit(); }
    if (k === '?' || k === 'F1') { ev.preventDefault(); return this.help(); }
    if (k === 'p' || k === 'P') { ev.preventDefault(); this.place = null; this.wiring = null; this.ink.setMode(this.ink.mode === 'pen' ? null : 'pen'); this.draw(); return; }
    if (k === 't') { ev.preventDefault(); return this.startPlace('NOTE'); }
    if ((k === 's' || k === 'S') && this.practice) { ev.preventDefault(); return this.toggleSim(); }
    if (k === 'r' || k === 'R') {
      var ws = Object.keys(this.sel.wires);
      if (ws.length) { ev.preventDefault(); this.mutate(function () { ws.forEach(function (i) { var w = self.net.wires[i]; if (w) { delete w.points; delete w.tap; } }); }); }
      return;
    }
    var type = KEYS[k];
    if (type) { ev.preventDefault(); this.startPlace(type); }
  };
  CircuitEditor.prototype.selectAll = function () {
    var self = this;
    this.sel = { comps: {}, wires: {}, notes: {} };
    this.net.components.forEach(function (c) { self.sel.comps[c.id] = 1; });
    this.net.wires.forEach(function (w, i) { self.sel.wires[i] = 1; });
    (this.net.notes || []).forEach(function (n, i) { self.sel.notes[i] = 1; });
    this._propSig = null; this.draw();
  };
  CircuitEditor.prototype.nudge = function (dx, dy) {
    var self = this, o = this.selectionOrigins();
    if (!Object.keys(o.comps).length && !Object.keys(o.notes).length) return;
    this.mutate(function () {
      var byId = self.byId();
      Object.keys(o.comps).forEach(function (id) { byId[id].x += dx; byId[id].y += dy; });
      Object.keys(o.notes).forEach(function (i) { self.net.notes[i].x += dx; self.net.notes[i].y += dy; });
      Object.keys(o.wires).forEach(function (i) { self.net.wires[i].points = o.wires[i].map(function (q) { return [q[0] + dx, q[1] + dy]; }); });
    });
  };
  CircuitEditor.prototype.deleteSel = function () {
    var self = this, sel = this.sel;
    var nc = Object.keys(sel.comps).length, nw = Object.keys(sel.wires).length, nn = Object.keys(sel.notes).length;
    if (!nc && !nw && !nn) { toast('Select something first (click it, or drag a box around it).'); return; }
    this.mutate(function () {
      self.net.components = self.net.components.filter(function (c) { return !sel.comps[c.id]; });
      self.net.wires = self.net.wires.filter(function (w, i) { return !sel.wires[i] && !sel.comps[w.from.split('.')[0]] && !sel.comps[w.to.split('.')[0]]; });
      self.net.notes = (self.net.notes || []).filter(function (n, i) { return !sel.notes[i]; });
      self.sel = { comps: {}, wires: {}, notes: {} };
    });
  };
  CircuitEditor.prototype.duplicate = function () {
    var self = this, sel = this.sel, ids = Object.keys(sel.comps);
    if (!ids.length && !Object.keys(sel.notes).length) { toast('Select parts to duplicate.'); return; }
    this.mutate(function () {
      var map = {}, byId = self.byId(), newSel = { comps: {}, wires: {}, notes: {} };
      ids.forEach(function (id) {
        var c = clone(byId[id]), t = T(c);
        var fresh = self.newComp(t);
        c.id = fresh.id; if (t === 'IN' || t === 'OUT') c.name = fresh.name;
        c.x += 40; c.y += 40; map[id] = c.id;
        self.net.components.push(c); newSel.comps[c.id] = 1;
      });
      self.net.wires.slice().forEach(function (w) {
        var a = R.splitRef(w.from), b = R.splitRef(w.to);
        if (map[a.id] && map[b.id]) {
          var nw = { from: map[a.id] + '.' + a.pin, to: map[b.id] + '.' + b.pin };
          if (w.points) nw.points = w.points.map(function (q) { return [q[0] + 40, q[1] + 40]; });
          if (w.tap) nw.tap = true;
          self.net.wires.push(nw);
        }
      });
      Object.keys(sel.notes).forEach(function (i) { var n = clone(self.net.notes[i]); n.x += 40; n.y += 40; self.net.notes.push(n); newSel.notes[self.net.notes.length - 1] = 1; });
      self.sel = newSel;
    });
  };
  CircuitEditor.prototype.tidy = function () {
    var self = this;
    if (!this.net.components.length) return;
    this.mutate(function () {
      var laid = R.layoutCircuit({ components: self.net.components, wires: self.net.wires });
      var b = R.circuitBounds(laid, []), dx = 60 - b.x0, dy = 40 - b.y0;
      dx = snap(dx); dy = snap(dy);
      self.net.components = laid.components.map(function (c) { c.x += dx; c.y += dy; return c; });
      self.net.wires = laid.wires.map(function (w) { if (w.points) w.points = w.points.map(function (q) { return [q[0] + dx, q[1] + dy]; }); return w; });
      delete self.net.layout;
    });
    this.hoverPin = null; this.mouse = null; // the pin under the mouse moved
    this.fit();
    toast('Arranged. Ctrl+Z puts it back.');
  };
  CircuitEditor.prototype.clearAll = function () {
    var self = this;
    UI.modal('Start over?', UI.h('p', { text: 'This removes every gate, wire and label (the input/output pins stay). You can undo it with Ctrl+Z.' }), {
      buttons: [{ label: 'Keep my drawing' }, { label: 'Clear', primary: true, onclick: function () {
        self.mutate(function () {
          var keep = self.startNet(self.cfg);
          self.net.components = keep.components; self.net.wires = []; self.net.notes = [];
          self.sel = { comps: {}, wires: {}, notes: {} };
        });
        self.fit(true);
      } }]
    });
  };

  // ------------------------------------------------------------------ simulation / checks (practice)
  CircuitEditor.prototype.toggleSim = function () {
    if (!this.practice) return;
    this.simOn = !this.simOn;
    this.simState = null;
    if (this.simOn) toast('Simulation on: click the input pins to toggle 0/1. Green = 1, dark blue = 0, grey = unknown.');
    this.draw();
  };
  CircuitEditor.prototype.clockPulse = function () {
    var self = this, byId = this.byId(), clocks = {};
    this.net.wires.forEach(function (w) {
      var r = R.resolveWire(w, byId);
      if (r && r.dst.pin === 'clk' && T(byId[r.src.comp]) === 'IN') clocks[byId[r.src.comp].name || r.src.comp] = 1;
    });
    var names = Object.keys(clocks);
    if (!names.length) { toast('Wire an input pin (e.g. named clk) to the flip-flop clock inputs.'); return; }
    names.forEach(function (n) { self.inputs[n] = 0; }); this.evaluate();
    names.forEach(function (n) { self.inputs[n] = 1; }); this.evaluate();
    names.forEach(function (n) { self.inputs[n] = 0; });
    this.draw();
  };
  CircuitEditor.prototype.simInputs = function () {
    var ins = S.inputList(this.net), cfgIns = this.cfg.inputs || [];
    if (cfgIns.length && cfgIns.every(function (n) { return ins.indexOf(n) >= 0; }) && ins.every(function (n) { return cfgIns.indexOf(n) >= 0; })) return cfgIns.slice();
    return ins;
  };
  CircuitEditor.prototype.showTruthTable = function () {
    var net = this.net, ins = this.simInputs(), outs = S.outputList(net);
    if (!ins.length || !outs.length) { toast('Add input and output pins first.'); return; }
    if (ins.length > 6) { toast('Too many inputs for a table (max 6).'); return; }
    if (net.components.some(function (c) { return S.FLOPS[T(c)] || S.LATCHES[T(c)]; })) { toast('This circuit has flip-flops/latches: use Simulate and the Clock button instead.'); return; }
    var tt = S.truthTable(net, { inputs: ins, outputs: outs });
    var box = h('div', { 'class': 'tt-modal' });
    R.render({ kind: 'truthtable', inputs: tt.inputs, outputs: tt.outputs, rows: tt.rows }, box, { scale: 1.3 });
    var issues = S.check(net).concat(tt.errors);
    var seen = {};
    issues.forEach(function (e) { if (seen[e.msg]) return; seen[e.msg] = 1; box.appendChild(h('div', { 'class': e.level === 'error' ? 'warn' : 'muted', text: '⚠ ' + e.msg })); });
    if (tt.rows.some(function (r) { return r.some(function (v) { return v === 'X' || v === 'Z'; }); })) box.appendChild(h('div', { 'class': 'muted', text: 'X = unknown (usually an unconnected input), Z = no three-state buffer is driving the line.' }));
    UI.modal('Truth table of your circuit', box);
  };
  CircuitEditor.prototype.hasCheck = function () {
    var ch = this.part.check, a = this.part.answer;
    return !!((ch && ch.circuit && (ch.circuit.outputs || ch.circuit.function)) || (ch && (ch.equiv || ch['function'])) || (a && a.components && a.components.length));
  };
  CircuitEditor.prototype.expectedTable = function (ins, outs) {
    var ch = this.part.check || {}, cc = ch.circuit || {}, exp = {}, model = this.part.answer;
    var vars = (ch.vars || cc.vars || this.cfg.inputs || ins);
    try {
      if (cc.outputs) Object.keys(cc.outputs).forEach(function (o) { exp[o] = S.exprTable(cc.outputs[o], vars).map(String); });
      else if (ch.equiv && outs.length === 1) exp[outs[0]] = S.exprTable(ch.equiv, vars).map(String);
      else if (model && model.components) {
        var tt = S.truthTable(model, { inputs: vars });
        tt.outputs.forEach(function (o, j) { exp[o] = tt.rows.map(function (r) { return r[j]; }); });
      }
    } catch (e) { return { error: e.message }; }
    return { vars: vars, exp: exp };
  };
  CircuitEditor.prototype.check = function () {
    var net = this.net, ins = this.simInputs(), outs = S.outputList(net), box = h('div', { 'class': 'check-box' });
    var E = this.expectedTable(ins, outs), cc = (this.part.check || {}).circuit || {};
    if (E.error) { box.appendChild(h('div', { 'class': 'warn', text: 'cannot read the expected function: ' + E.error })); UI.modal('Check', box); return; }
    var vars = E.vars, missing = vars.filter(function (v) { return ins.indexOf(v) < 0; });
    if (missing.length) box.appendChild(h('div', { 'class': 'warn', text: '✗ missing input pin(s): ' + missing.join(', ') }));
    var tt = S.truthTable(net, { inputs: vars, outputs: outs }), allOk = !missing.length;
    Object.keys(E.exp).forEach(function (o) {
      var j = tt.outputs.indexOf(o);
      if (j < 0) { allOk = false; box.appendChild(h('div', { 'class': 'warn', text: '✗ no output pin named ' + o })); return; }
      var bad = [];
      E.exp[o].forEach(function (v, m) { if (v !== 'X' && String(tt.rows[m][j]) !== String(v)) bad.push(m); });
      if (!bad.length) box.appendChild(h('div', { 'class': 'ok', text: '✓ ' + o + ' gives the right value for all ' + E.exp[o].length + ' input combinations' }));
      else {
        allOk = false;
        var m = bad[0], bits = vars.map(function (v, i) { return v + '=' + ((m >> (vars.length - 1 - i)) & 1); }).join(' ');
        box.appendChild(h('div', { 'class': 'warn', text: '✗ ' + o + ' is wrong in ' + bad.length + ' row(s); e.g. ' + bits + ': yours ' + tt.rows[m][j] + ', expected ' + E.exp[o][m] }));
      }
    });
    var allowed = cc.allowed || this.cfg.palette;
    if (allowed) {
      var al = {}; allowed.concat(['IN', 'OUT']).forEach(function (t) { al[String(t).toUpperCase()] = 1; });
      var bad2 = net.components.filter(function (c) { return !al[T(c)]; }).map(T);
      if (bad2.length) { allOk = false; box.appendChild(h('div', { 'class': 'warn', text: '✗ uses parts that are not allowed: ' + bad2.join(', ') })); }
    }
    var maxIn = cc.max_gate_inputs || this.cfg.max_inputs;
    if (maxIn) {
      var big = net.components.filter(function (c) { return GATES[T(c)] && (+c.n || 2) > maxIn; });
      if (big.length) { allOk = false; box.appendChild(h('div', { 'class': 'warn', text: '✗ gates with more than ' + maxIn + ' inputs: ' + big.map(function (c) { return c.id; }).join(', ') })); }
    }
    S.check(net).forEach(function (e) { if (e.level === 'error') { box.appendChild(h('div', { 'class': 'warn', text: '⚠ ' + e.msg })); } });
    box.insertBefore(h('div', { 'class': allOk ? 'verdict ok' : 'verdict warn', text: allOk ? 'Looks right. (This is a practice hint; the grade comes from Claude.)' : 'Not quite yet.' }), box.firstChild);
    UI.modal('Check (practice)', box);
  };

  // ------------------------------------------------------------------ help
  CircuitEditor.prototype.help = function () {
    var rows = [
      ['Place a part', 'click it in the palette, then click on the canvas (or drag it onto the canvas); Shift+click places several'],
      ['Wire', 'drag from a pin to another pin — or click a pin, then click the other pin; clicks on empty space add bends'],
      ['Branch (fan-out)', 'drag from the middle of a wire to an input pin: a junction dot appears'],
      ['Move', 'drag a part (wires follow); arrows nudge, Shift+arrows nudge more'],
      ['Reshape a wire', 'click the wire, drag its small square handle; double-click (or R) re-routes it'],
      ['Select', 'click; Shift+click adds; drag on empty space for a box; Ctrl+A all'],
      ['Delete / duplicate', 'Del or Backspace / Ctrl+D'],
      ['Undo / redo', 'Ctrl+Z / Ctrl+Y (or Ctrl+Shift+Z)'],
      ['Gate inputs', 'select gate(s) and press 2–8 or + / − (also while placing)'],
      ['Rename', 'double-click an input/output pin (or a gate for its label, e.g. T₁)'],
      ['Labels', 'T then click: free text such as T1 or F2′ (type ′ with the apostrophe key)'],
      ['Zoom / pan', 'Ctrl+wheel or the −/+ buttons; 0 = fit; drag with the middle button or hold Space'],
      ['Pen', 'P toggles the pen (annotate freely); Esc stops'],
      ['Parts', 'A AND · ⇧A NAND · O OR · ⇧O NOR · X XOR · ⇧X XNOR · N NOT · B buffer · ⇧T three-state · H half adder · F full adder · M MUX · D decoder · E encoder · C constant · I input pin · Q output pin']
    ];
    if (this.practice) rows.push(['Practice only', 'S = simulate (click inputs to toggle) · Truth table · Check. Exam mode turns these off, like paper.']);
    var t = h('table', { 'class': 'help-table' });
    rows.forEach(function (r) { t.appendChild(h('tr', {}, [h('th', { text: r[0] }), h('td', { text: r[1] })])); });
    UI.modal('Circuit editor: how to', t, { wide: true });
  };

  // ------------------------------------------------------------------ answer
  CircuitEditor.prototype.netWithInk = function () {
    var n = clone(this.net); n.kind = 'circuit';
    var ink = this.ink.get(); if (ink.length) n.ink = ink;
    if (n.notes && !n.notes.length) delete n.notes;
    return n;
  };
  CircuitEditor.prototype.get = function () { return this.netWithInk(); };
  CircuitEditor.prototype.figure = function () { return this.netWithInk(); };
  CircuitEditor.prototype.isBlank = function () {
    return !this.net.wires.length && !this.net.components.some(function (c) { return T(c) !== 'IN' && T(c) !== 'OUT'; }) && !this.ink.strokes.length;
  };
  CircuitEditor.prototype.focus = function () { this.svg.focus({ preventScroll: true }); };

  root.CircuitEditor = CircuitEditor;
})(window);
