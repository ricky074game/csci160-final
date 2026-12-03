/* editors.js - Logic Board answer editors (global `BoardEditors`) + small UI helpers (`BoardUI`).
 *
 *   BoardEditors.create(part, opts) -> editor
 *     part = {id, answer_kind, config, answer?, check?}
 *     opts = {exam, readOnly, onChange(), initial (saved answer)}
 *   editor = {el, kind, graphical, get(), figure(), isBlank(), focus(), check?() }
 *
 * Graphical editors draw with the same LogicRender functions as the read-only figures, so the PNG that is
 * exported (figure() -> LogicRender.toPNG) is exactly what the student sees, pen strokes included.
 */
(function (root) {
  'use strict';
  var R = root.LogicRender, S = root.LogicSim;
  var NS = 'http://www.w3.org/2000/svg';

  // ------------------------------------------------------------------ DOM helpers
  function h(tag, attrs, kids) {
    var e = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      var v = attrs[k];
      if (v === undefined || v === null || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k === 'text') e.textContent = v;
      else if (k === 'html') e.innerHTML = v;
      else if (k.slice(0, 2) === 'on' && typeof v === 'function') e.addEventListener(k.slice(2), v);
      else if (k === 'style' && typeof v === 'object') { for (var s in v) e.style[s] = v[s]; }
      else e.setAttribute(k, v === true ? '' : v);
    }
    (kids || []).forEach(function (c) { if (c === null || c === undefined || c === false) return; e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  function svgEl(tag, attrs, parent) { return R.el(tag, attrs, parent); }
  function btn(label, title, onclick, cls) {
    var b = h('button', { type: 'button', 'class': cls || 'tb', title: title, html: label });
    b.addEventListener('click', function (ev) { ev.preventDefault(); onclick(ev); });
    return b;
  }
  var toastTimer = null;
  function toast(msg, kind) {
    var t = document.getElementById('toast');
    if (!t) { t = h('div', { id: 'toast' }); document.body.appendChild(t); }
    t.textContent = msg; t.className = 'show ' + (kind || '');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.className = ''; }, kind === 'error' ? 4200 : 2600);
  }
  function modal(title, content, o) {
    o = o || {};
    var back = h('div', { 'class': 'modal-back' });
    var box = h('div', { 'class': 'modal' + (o.wide ? ' wide' : '') }, [
      h('div', { 'class': 'modal-head' }, [h('span', { text: title }), btn('✕', 'Close (Esc)', function () { close(); }, 'tb ghost')]),
      h('div', { 'class': 'modal-body' }, [content])
    ]);
    var foot = null;
    if (o.buttons) {
      foot = h('div', { 'class': 'modal-foot' });
      o.buttons.forEach(function (b) { foot.appendChild(btn(b.label, b.title || '', function () { if (b.onclick) b.onclick(); if (b.close !== false) close(); }, b.primary ? 'tb primary' : 'tb')); });
      box.appendChild(foot);
    }
    back.appendChild(box);
    function key(ev) {
      if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); close(); }
      if (ev.key === 'Enter' && o.enter) { ev.preventDefault(); ev.stopPropagation(); o.enter(); close(); }
    }
    function close() { if (back.parentNode) back.parentNode.removeChild(back); document.removeEventListener('keydown', key, true); if (o.onclose) o.onclose(); }
    back.addEventListener('pointerdown', function (ev) { if (ev.target === back) close(); });
    document.addEventListener('keydown', key, true);
    document.body.appendChild(back);
    var f = box.querySelector('.primary') || box.querySelector('input,button');
    if (f) setTimeout(function () { f.focus(); }, 0);
    return { close: close, box: box };
  }
  // small text box floating over a host element (rename, labels)
  function inlineInput(host, x, y, value, cb, o) {
    o = o || {};
    var inp = h('input', { type: 'text', 'class': 'inline-input', value: value || '', spellcheck: 'false' });
    inp.style.left = Math.round(x) + 'px'; inp.style.top = Math.round(y) + 'px';
    if (o.width) inp.style.width = o.width + 'px';
    var done = false;
    function finish(ok) {
      if (done) return; done = true;
      var v = inp.value;
      if (inp.parentNode) inp.parentNode.removeChild(inp);
      if (ok) cb(o.prime ? v.replace(/′/g, "'") : v);
      if (o.after) o.after();
    }
    inp.addEventListener('keydown', function (ev) {
      ev.stopPropagation();
      if (ev.key === 'Enter') { ev.preventDefault(); finish(true); }
      else if (ev.key === 'Escape') { ev.preventDefault(); finish(false); }
      else if (o.prime && ev.key === "'") { ev.preventDefault(); insertAt(inp, '′'); }
    });
    inp.addEventListener('blur', function () { finish(true); });
    if (o.prime) inp.value = (value || '').replace(/'/g, '′');
    host.appendChild(inp);
    setTimeout(function () { inp.focus(); inp.select(); }, 0);
    return inp;
  }
  function insertAt(inp, s) {
    var a = inp.selectionStart, b = inp.selectionEnd, v = inp.value;
    inp.value = v.slice(0, a) + s + v.slice(b);
    inp.selectionStart = inp.selectionEnd = a + s.length;
    inp.dispatchEvent(new Event('input', { bubbles: true }));
  }
  function svgPoint(g, ev) {
    var m = g.getScreenCTM();
    if (!m) return { x: 0, y: 0 };
    var inv = m.inverse();
    return { x: inv.a * ev.clientX + inv.c * ev.clientY + inv.e, y: inv.b * ev.clientX + inv.d * ev.clientY + inv.f };
  }
  function clone(o) { return o === undefined ? undefined : JSON.parse(JSON.stringify(o)); }
  function plainPrime(s) { return String(s || '').replace(/′/g, "'"); }

  // ------------------------------------------------------------------ ink (pen) layer
  var INK_COLORS = ['#d32f2f', '#1e63d6', '#111111', '#2e7d32'];
  function Ink(ed) {
    // ed: {svg, frame (g in figure coordinates), redraw?, changed()}
    var self = this;
    this.ed = ed; this.strokes = []; this.mode = null; this.color = INK_COLORS[0]; this.width = 2.2;
    this.layer = null; this.cur = null;
    this.toolbar = h('span', { 'class': 'ink-tools' });
    this.penBtn = btn('✎ Pen', 'Pen: draw freehand notes on top (P)', function () { self.setMode(self.mode === 'pen' ? null : 'pen'); });
    this.eraseBtn = btn('⌫ Eraser', 'Eraser: drag over pen strokes to remove them', function () { self.setMode(self.mode === 'erase' ? null : 'erase'); });
    this.toolbar.appendChild(this.penBtn);
    this.swatches = INK_COLORS.map(function (c) {
      var s = h('button', { type: 'button', 'class': 'swatch', title: 'pen colour', style: { background: c } });
      s.addEventListener('click', function () { self.color = c; self.setMode('pen'); self.paintSwatches(); });
      self.toolbar.appendChild(s);
      return s;
    });
    this.toolbar.appendChild(this.eraseBtn);
    this.toolbar.appendChild(btn('Clear ink', 'Remove all pen strokes', function () {
      if (!self.strokes.length) return;
      if (ed.beforeChange) ed.beforeChange();
      self.strokes = []; self.draw(); ed.changed();
    }));
    this.paintSwatches();
  }
  Ink.prototype.paintSwatches = function () {
    var self = this;
    this.swatches.forEach(function (s, i) { s.classList.toggle('on', INK_COLORS[i] === self.color && self.mode === 'pen'); });
  };
  Ink.prototype.setMode = function (m) {
    this.mode = m;
    this.penBtn.classList.toggle('on', m === 'pen');
    this.eraseBtn.classList.toggle('on', m === 'erase');
    this.paintSwatches();
    if (this.ed.svg) this.ed.svg.classList.toggle('inking', !!m);
    if (this.ed.onInkMode) this.ed.onInkMode(m);
  };
  Ink.prototype.attach = function (svg) {
    var self = this;
    svg.addEventListener('pointerdown', function (ev) {
      if (!self.mode || ev.button !== 0) return;
      ev.preventDefault(); ev.stopImmediatePropagation();
      try { svg.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
      var p = svgPoint(self.ed.frame, ev);
      if (self.ed.beforeChange) self.ed.beforeChange();
      if (self.mode === 'pen') { self.cur = { color: self.color, width: self.width, points: [[r1(p.x), r1(p.y)]] }; self.strokes.push(self.cur); }
      else self.erase(p);
      self.draw();
    }, true);
    svg.addEventListener('pointermove', function (ev) {
      if (!self.mode || !(ev.buttons & 1)) return;
      ev.stopImmediatePropagation();
      var p = svgPoint(self.ed.frame, ev);
      if (self.mode === 'pen' && self.cur) {
        var last = self.cur.points[self.cur.points.length - 1];
        if (Math.abs(last[0] - p.x) + Math.abs(last[1] - p.y) > 1.2) { self.cur.points.push([r1(p.x), r1(p.y)]); self.draw(); }
      } else if (self.mode === 'erase') { if (self.erase(p)) self.draw(); }
    }, true);
    function up(ev) {
      if (!self.mode) return;
      ev.stopImmediatePropagation();
      if (self.cur) { self.cur = null; self.ed.changed(); }
      else if (self.mode === 'erase') self.ed.changed();
    }
    svg.addEventListener('pointerup', up, true);
    svg.addEventListener('pointercancel', up, true);
  };
  function r1(v) { return Math.round(v * 10) / 10; }
  Ink.prototype.erase = function (p) {
    var n = this.strokes.length, scale = this.ed.scale ? this.ed.scale() : 1, rad = 8 / scale;
    this.strokes = this.strokes.filter(function (s) { return !s.points.some(function (q) { return Math.abs(q[0] - p.x) < rad && Math.abs(q[1] - p.y) < rad; }); });
    return this.strokes.length !== n;
  };
  Ink.prototype.draw = function () {
    if (!this.layer) return;
    while (this.layer.firstChild) this.layer.removeChild(this.layer.firstChild);
    R.drawInk(this.layer, this.strokes);
  };
  Ink.prototype.get = function () { return clone(this.strokes); };
  Ink.prototype.set = function (s) { this.strokes = R.inkStrokes(s || []).map(function (x) { return { color: x.color, width: x.width, points: x.points }; }); this.draw(); };

  // a graphical workspace: toolbar + svg canvas sized to the figure (scaled to fit the width)
  function Canvas(o) {
    var self = this;
    this.wrap = h('div', { 'class': 'canvas-wrap' + (o.cls ? ' ' + o.cls : '') });
    this.svg = document.createElementNS(NS, 'svg');
    this.svg.setAttribute('class', 'board-svg');
    this.svg.setAttribute('tabindex', '0');
    this.wrap.appendChild(this.svg);
    this.frame = svgEl('g', {}, this.svg);
    this.zoom = o.zoom || 1.25;
    this.setSize = function (b) {
      self.bounds = b;
      self.svg.setAttribute('viewBox', [b.x, b.y, b.w, b.h].join(' '));
      self.svg.setAttribute('width', Math.round(b.w * self.zoom));
      self.svg.setAttribute('height', Math.round(b.h * self.zoom));
    };
  }

  // ------------------------------------------------------------------ K-map editor
  function KmapEditor(part, o) {
    var self = this, cfg = part.config || {}, init = o.initial || {};
    this.kind = 'kmap'; this.graphical = true; this.o = o;
    this.vars = (init.vars && init.vars.length ? init.vars : cfg.vars) || ['x', 'y', 'z'];
    this.studentFill = cfg.fill === 'student' || (!cfg.cells && cfg.fill !== 'given');
    this.cells = clone(init.cells || (this.studentFill ? {} : cfg.cells) || {});
    if (!this.studentFill) this.cells = clone(cfg.cells || {});
    this.groups = clone(init.groups || []);
    this.pending = {};
    this.selGroup = -1;
    this.tool = this.studentFill && !o.readOnly ? 'fill' : 'group';
    this.undo = []; this.redo = [];
    this.el = h('div', { 'class': 'ed ed-kmap' });
    var tb = h('div', { 'class': 'toolbar' });
    this.canvas = new Canvas({ zoom: 1.35 });
    this.frame = this.canvas.frame; this.svg = this.canvas.svg;
    this.ink = new Ink(this);
    this.ink.layer = null;
    if (!o.readOnly) {
      if (this.studentFill) {
        this.fillBtn = btn('1/0/X Fill', 'Fill cells: click a cell to cycle blank → 1 → 0 → X (F)', function () { self.setTool('fill'); });
        tb.appendChild(this.fillBtn);
      }
      this.groupBtn = btn('◯ Group', 'Group: drag across cells to loop them; click single cells (also across edges) then Make group (G)', function () { self.setTool('group'); });
      tb.appendChild(this.groupBtn);
      this.makeBtn = btn('Make group <kbd>Enter</kbd>', 'Turn the picked cells into a group (Enter or G)', function () { self.makeGroup(); }, 'tb accent');
      tb.appendChild(this.makeBtn);
      tb.appendChild(btn('Clear picks', 'Clear the picked cells (Esc)', function () { self.pending = {}; self.draw(); }));
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(btn('↶', 'Undo (Ctrl+Z)', function () { self.doUndo(); }));
      tb.appendChild(btn('↷', 'Redo (Ctrl+Y)', function () { self.doRedo(); }));
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(this.ink.toolbar);
      this.el.appendChild(tb);
    }
    var body = h('div', { 'class': 'kmap-body' });
    body.appendChild(this.canvas.wrap);
    var side = h('div', { 'class': 'kmap-side' });
    this.groupList = h('div', { 'class': 'group-list' });
    // reading a group as its product term is a skill to practise, so the terms stay hidden unless asked for
    // (never in exam mode; the choice is not saved)
    this.showTerms = false;
    var title = h('div', { 'class': 'side-title' }, [h('span', { text: 'Groups' })]);
    if (!o.exam) {
      var tbtn = btn('Show terms', 'Show the product term each group stands for (try reading it yourself first)', function () {
        self.showTerms = !self.showTerms;
        tbtn.textContent = self.showTerms ? 'Hide terms' : 'Show terms';
        tbtn.classList.toggle('on', self.showTerms);
        self.renderGroups();
      }, 'tb small terms-toggle');
      title.appendChild(tbtn);
    }
    side.appendChild(title);
    side.appendChild(this.groupList);
    this.hint = h('div', { 'class': 'hint-box' });
    side.appendChild(this.hint);
    body.appendChild(side);
    this.el.appendChild(body);
    if (cfg.expr !== false) {
      this.expr = new ExprBox({ label: cfg.label || cfg.expr_label || 'F =', vars: this.vars, value: init.expr || '', readOnly: o.readOnly, onChange: function () { o.onChange && o.onChange(); self.exprHint(); } });
      this.el.appendChild(this.expr.el);
    }
    this.ink.set(init.ink);
    if (!o.readOnly) this.bind();
    this.setTool(this.tool);
  }
  KmapEditor.prototype.setTool = function (t) {
    this.tool = t;
    if (this.fillBtn) this.fillBtn.classList.toggle('on', t === 'fill');
    if (this.groupBtn) this.groupBtn.classList.toggle('on', t === 'group');
    if (this.makeBtn) this.makeBtn.style.display = t === 'group' ? '' : 'none';
    this.ink.setMode(null);
    this.draw();
  };
  KmapEditor.prototype.snapshot = function () { return JSON.stringify({ c: this.cells, g: this.groups, i: this.ink.strokes }); };
  KmapEditor.prototype.beforeChange = function () { this.undo.push(this.snapshot()); if (this.undo.length > 200) this.undo.shift(); this.redo = []; };
  KmapEditor.prototype.restore = function (s) { var d = JSON.parse(s); this.cells = d.c; this.groups = d.g; this.ink.strokes = d.i; this.draw(); this.changed(); };
  KmapEditor.prototype.doUndo = function () { if (!this.undo.length) return; this.redo.push(this.snapshot()); this.restore(this.undo.pop()); };
  KmapEditor.prototype.doRedo = function () { if (!this.redo.length) return; this.undo.push(this.snapshot()); this.restore(this.redo.pop()); };
  KmapEditor.prototype.changed = function () { if (this.o.onChange) this.o.onChange(); };
  KmapEditor.prototype.spec = function () {
    return { kind: 'kmap', vars: this.vars, cells: this.cells, groups: this.groups };
  };
  KmapEditor.prototype.draw = function () {
    var self = this, f = this.frame;
    while (f.firstChild) f.removeChild(f.firstChild);
    var hl = {};
    Object.keys(this.pending).forEach(function (m) { hl[m] = '#fde68a'; });
    if (this.selGroup >= 0 && this.groups[this.selGroup]) this.groups[this.selGroup].forEach(function (m) { if (!hl[m]) hl[m] = '#e0ecff'; });
    this.L = R.drawKmap(f, this.spec(), { highlight: hl });
    this.ink.layer = svgEl('g', { 'class': 'ink' }, f);
    this.ink.draw();
    this.canvas.setSize({ x: -8, y: -8, w: this.L.w + 16, h: this.L.h + 16 });
    this.renderGroups();
    this.groupHints();
  };
  KmapEditor.prototype.cellAt = function (p) {
    var L = this.L;
    var c = Math.floor((p.x - L.ox) / L.cw), r = Math.floor((p.y - L.oy) / L.ch);
    if (c < 0 || r < 0 || c >= L.cols || r >= L.rows) return null;
    return { r: r, c: c, m: L.mAt(r, c) };
  };
  KmapEditor.prototype.bind = function () {
    var self = this, svg = this.svg, drag = null;
    this.ink.attach(svg);
    svg.addEventListener('pointerdown', function (ev) {
      if (ev.button !== 0) return;
      svg.focus();
      var p = svgPoint(self.frame, ev), cell = self.cellAt(p);
      if (!cell) { if (self.tool === 'group' && !ev.shiftKey) { self.pending = {}; self.selGroup = -1; self.draw(); } return; }
      ev.preventDefault();
      if (self.tool === 'fill') {
        self.beforeChange();
        var cur = self.cells[cell.m] || '', next = ev.shiftKey ? { '': 'X', X: '0', '0': '1', '1': '' }[cur] : { '': '1', '1': '0', '0': 'X', X: '' }[cur];
        if (next === undefined) next = '';
        if (next) self.cells[cell.m] = next; else delete self.cells[cell.m];
        self.draw(); self.changed();
        return;
      }
      try { svg.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
      drag = { a: cell, b: cell, add: ev.shiftKey || ev.ctrlKey || ev.metaKey, base: clone(self.pending), moved: false };
    });
    svg.addEventListener('pointermove', function (ev) {
      if (!drag) return;
      var cell = self.cellAt(svgPoint(self.frame, ev));
      if (!cell) return;
      if (cell.r !== drag.b.r || cell.c !== drag.b.c) { drag.b = cell; drag.moved = true; }
      if (!drag.moved) return;
      var sel = drag.add ? clone(drag.base) : {};
      self.rectCells(drag.a, drag.b).forEach(function (m) { sel[m] = 1; });
      self.pending = sel; self.draw();
    });
    function up() {
      if (!drag) return;
      var d = drag; drag = null;
      if (!d.moved) {
        // click: toggle one cell in the pick list (or select the group under it with Alt)
        if (self.pending[d.a.m]) delete self.pending[d.a.m]; else self.pending[d.a.m] = 1;
        self.draw();
        return;
      }
      if (!d.add) self.makeGroup();
    }
    svg.addEventListener('pointerup', up);
    svg.addEventListener('pointercancel', function () { drag = null; });
    svg.addEventListener('keydown', function (ev) { self.onKey(ev); });
  };
  KmapEditor.prototype.onKey = function (ev) {
    var k = ev.key, ctrl = ev.ctrlKey || ev.metaKey;
    if (ctrl && (k === 'z' || k === 'Z') && !ev.shiftKey) { ev.preventDefault(); this.doUndo(); return; }
    if (ctrl && (k === 'y' || ((k === 'z' || k === 'Z') && ev.shiftKey))) { ev.preventDefault(); this.doRedo(); return; }
    if (ctrl) return;
    if (k === 'Enter' && !ev.ctrlKey) { ev.preventDefault(); this.makeGroup(); }
    else if (k === 'g' || k === 'G') { ev.preventDefault(); if (this.tool === 'group') this.makeGroup(); else this.setTool('group'); }
    else if ((k === 'f' || k === 'F') && this.fillBtn) { ev.preventDefault(); this.setTool('fill'); }
    else if (k === 'p' || k === 'P') { ev.preventDefault(); this.ink.setMode(this.ink.mode === 'pen' ? null : 'pen'); }
    else if (k === 'Escape') { this.pending = {}; this.selGroup = -1; this.ink.setMode(null); this.draw(); }
    else if ((k === 'Delete' || k === 'Backspace') && this.selGroup >= 0) { ev.preventDefault(); this.deleteGroup(this.selGroup); }
  };
  KmapEditor.prototype.rectCells = function (a, b) {
    var out = [], L = this.L;
    for (var r = Math.min(a.r, b.r); r <= Math.max(a.r, b.r); r++)
      for (var c = Math.min(a.c, b.c); c <= Math.max(a.c, b.c); c++) out.push(L.mAt(r, c));
    return out;
  };
  KmapEditor.prototype.makeGroup = function () {
    var ms = Object.keys(this.pending).map(Number).sort(function (a, b) { return a - b; });
    if (!ms.length) { toast('Pick cells first: drag across cells, or click cells one by one (works across the edges).'); return; }
    var key = ms.join(',');
    if (this.groups.some(function (g) { return g.slice().sort(function (a, b) { return a - b; }).join(',') === key; })) { toast('That group already exists.'); this.pending = {}; this.draw(); return; }
    this.beforeChange();
    this.groups.push(ms);
    this.pending = {}; this.selGroup = -1;
    this.draw(); this.changed();
  };
  KmapEditor.prototype.deleteGroup = function (i) {
    this.beforeChange();
    this.groups.splice(i, 1); this.selGroup = -1; this.draw(); this.changed();
  };
  KmapEditor.prototype.cellValue = function (m) { var v = this.cells[m]; return v === undefined ? '' : String(v).toUpperCase(); };
  KmapEditor.prototype.groupProblem = function (g) {
    var sh = R.groupShape(this.L, g), self = this;
    if (!sh.valid) return sh.rect ? 'has ' + sh.n + ' cells - a group must have 1, 2, 4, 8 or 16 cells' : 'is not a rectangle (wrap-around across the edges is allowed)';
    var bad = g.filter(function (m) { var v = self.cellValue(m); return v !== '1' && v !== 'X'; });
    if (bad.length) return 'covers a cell that is not 1 or X (m' + bad.join(', m') + ')';
    return null;
  };
  KmapEditor.prototype.renderGroups = function () {
    var self = this, gl = this.groupList;
    gl.innerHTML = '';
    if (!this.groups.length) gl.appendChild(h('div', { 'class': 'muted', text: this.o.readOnly ? 'no groups' : 'No groups yet. Switch to Group and drag across cells.' }));
    this.groups.forEach(function (g, i) {
      var color = R.GROUP_COLORS[i % R.GROUP_COLORS.length];
      var term = groupTerm(g, self.vars);
      var row = h('div', { 'class': 'group-row' + (i === self.selGroup ? ' sel' : '') }, [
        h('span', { 'class': 'swatch-dot', style: { background: color } }),
        h('span', { 'class': 'group-cells', text: 'm(' + g.slice().sort(function (a, b) { return a - b; }).join(',') + ')' }),
        (!self.o.exam && self.showTerms && term) ? h('span', { 'class': 'group-term', text: '→ ' + term }) : null,
        self.o.readOnly ? null : btn('✕', 'Delete this group', function (ev) { ev.stopPropagation(); self.deleteGroup(i); }, 'tb ghost small')
      ]);
      row.addEventListener('click', function () { self.selGroup = self.selGroup === i ? -1 : i; self.draw(); self.svg.focus(); });
      gl.appendChild(row);
    });
  };
  function groupTerm(g, vars) {
    // product term of a group (only when it is a valid implicant shape); used in practice mode as a hint
    var n = vars.length; if (!g.length || (g.length & (g.length - 1))) return '';
    var t = '';
    for (var i = 0; i < n; i++) {
      var bit = n - 1 - i, ones = g.filter(function (m) { return (m >> bit) & 1; }).length;
      if (ones === g.length) t += vars[i]; else if (ones === 0) t += vars[i] + '′';
    }
    var size = 1 << (n - t.replace(/′/g, '').length);
    if (size !== g.length) return '';
    return t || '1';
  }
  KmapEditor.prototype.groupHints = function () {
    if (this.o.exam || this.o.readOnly) { this.hint.innerHTML = ''; return; }
    var self = this, msgs = [];
    this.groups.forEach(function (g, i) { var p = self.groupProblem(g); if (p) msgs.push('Group ' + (i + 1) + ' ' + p + '.'); });
    var ones = Object.keys(this.cells).filter(function (m) { return self.cellValue(m) === '1'; }).map(Number);
    var covered = {}; this.groups.forEach(function (g) { g.forEach(function (m) { covered[m] = 1; }); });
    var unc = ones.filter(function (m) { return !covered[m]; });
    if (this.groups.length && unc.length) msgs.push('Not covered yet: m' + unc.sort(function (a, b) { return a - b; }).join(', m') + '.');
    this.hint.innerHTML = '';
    msgs.forEach(function (m) { self.hint.appendChild(h('div', { 'class': 'warn', text: '⚠ ' + m })); });
    if (!msgs.length && this.groups.length) this.hint.appendChild(h('div', { 'class': 'ok', text: '✓ all groups are valid rectangles' + (ones.length ? ' and every 1 is covered' : '') }));
  };
  KmapEditor.prototype.exprHint = function () { /* reserved for practice checks */ };
  KmapEditor.prototype.get = function () {
    var a = { vars: this.vars.slice(), cells: clone(this.cells), groups: clone(this.groups) };
    if (this.expr) a.expr = this.expr.get();
    var ink = this.ink.get(); if (ink.length) a.ink = ink;
    return a;
  };
  KmapEditor.prototype.figure = function () {
    var f = this.spec(); f = clone(f);
    var ink = this.ink.get(); if (ink.length) f.ink = ink;
    if (this.expr && this.expr.get()) f.caption = (this.expr.label || 'F =') + ' ' + R.prettify(this.expr.get());
    return f;
  };
  KmapEditor.prototype.isBlank = function () { return !this.groups.length && !(this.expr && this.expr.get()) && !(this.studentFill && Object.keys(this.cells).length) && !this.ink.strokes.length; };
  KmapEditor.prototype.focus = function () { this.svg.focus(); };

  // ------------------------------------------------------------------ expression box with keypad
  function ExprBox(o) {
    var self = this;
    this.label = o.label;
    this.el = h('div', { 'class': 'expr-box' });
    if (o.label) this.el.appendChild(h('label', { 'class': 'expr-label', html: esc(R.prettify(o.label)) }));
    this.input = h('input', { type: 'text', 'class': 'expr-input', spellcheck: 'false', autocomplete: 'off', placeholder: o.placeholder || "e.g. x'z + xy  (type ' for ′)" });
    this.input.value = R.prettify(o.value || '');
    if (o.readOnly) this.input.readOnly = true;
    this.el.appendChild(this.input);
    this.input.addEventListener('keydown', function (ev) {
      if (ev.key === "'" && !ev.ctrlKey) { ev.preventDefault(); insertAt(self.input, '′'); }
    });
    this.input.addEventListener('input', function () { if (o.onChange) o.onChange(); self.validate(); });
    if (!o.readOnly) {
      var pad = h('span', { 'class': 'keypad' });
      (o.keys || ['′', '+', '·', '⊕', '(', ')']).concat(o.extraKeys || []).forEach(function (k) {
        var b = h('button', { type: 'button', 'class': 'key', text: k, title: 'insert ' + k });
        b.addEventListener('mousedown', function (ev) { ev.preventDefault(); });
        b.addEventListener('click', function () { self.input.focus(); insertAt(self.input, k === '·' ? '·' : k); });
        pad.appendChild(b);
      });
      this.el.appendChild(pad);
    }
    this.msg = h('span', { 'class': 'expr-msg' });
    this.el.appendChild(this.msg);
    this.check = o.validate !== false;
  }
  ExprBox.prototype.get = function () { return plainPrime(this.input.value).replace(/·/g, '·'); };
  ExprBox.prototype.validate = function () {
    var v = this.input.value.trim();
    if (!v || !this.check) { this.msg.textContent = ''; this.msg.className = 'expr-msg'; return true; }
    if (/[ΣΠ]|sum|prod/i.test(v)) { this.msg.textContent = ''; return true; }
    try { S.parseExpr(plainPrime(v)); this.msg.textContent = ''; this.msg.className = 'expr-msg'; return true; }
    catch (e) { this.msg.textContent = 'syntax: ' + e.message; this.msg.className = 'expr-msg bad'; return false; }
  };
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  // ------------------------------------------------------------------ truth table editor
  function TruthTableEditor(part, o) {
    var self = this, cfg = part.config || {}, init = o.initial || {};
    this.kind = 'truthtable'; this.graphical = true; this.o = o; this.cfg = cfg;
    this.inputs = (init.inputs && init.inputs.length ? init.inputs : cfg.inputs || ['x', 'y', 'z']).slice();
    this.outputs = (init.outputs && init.outputs.length ? init.outputs : cfg.outputs || ['F']).slice();
    this.rows = clone(init.rows || []);
    this.fixRows();
    this.cursor = { r: 0, c: 0 };
    this.dontcare = !!cfg.dontcare;
    this.undo = []; this.redo = [];
    this.el = h('div', { 'class': 'ed ed-tt' });
    this.canvas = new Canvas({ zoom: 1.3 });
    this.svg = this.canvas.svg; this.frame = this.canvas.frame;
    this.ink = new Ink(this);
    if (!o.readOnly) {
      var tb = h('div', { 'class': 'toolbar' });
      tb.appendChild(h('span', { 'class': 'tb-hint', html: 'Click a cell or type <kbd>0</kbd> <kbd>1</kbd>' + (this.dontcare ? ' <kbd>X</kbd>' : '') + ', arrows move' }));
      if (cfg.editable_headers) {
        tb.appendChild(h('span', { 'class': 'sep' }));
        tb.appendChild(btn('+ input', 'Add an input column', function () { self.editCols(1, 0); }));
        tb.appendChild(btn('− input', 'Remove the last input column', function () { self.editCols(-1, 0); }));
        tb.appendChild(btn('+ output', 'Add an output column', function () { self.editCols(0, 1); }));
        tb.appendChild(btn('− output', 'Remove the last output column', function () { self.editCols(0, -1); }));
        tb.appendChild(h('span', { 'class': 'tb-hint', text: 'double-click a heading to rename it' }));
      }
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(btn('↶', 'Undo (Ctrl+Z)', function () { self.doUndo(); }));
      tb.appendChild(btn('↷', 'Redo (Ctrl+Y)', function () { self.doRedo(); }));
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(this.ink.toolbar);
      this.el.appendChild(tb);
    }
    this.el.appendChild(this.canvas.wrap);
    this.ink.set(init.ink);
    if (!o.readOnly) this.bind();
    this.draw();
  }
  TruthTableEditor.prototype.fixRows = function () {
    var n = 1 << this.inputs.length, k = this.outputs.length, rows = [];
    for (var m = 0; m < n; m++) {
      var r = (this.rows[m] || []).slice(0, k);
      while (r.length < k) r.push('');
      rows.push(r.map(function (v) { return v === null || v === undefined ? '' : String(v); }));
    }
    this.rows = rows;
  };
  TruthTableEditor.prototype.snapshot = function () { return JSON.stringify({ i: this.inputs, o: this.outputs, r: this.rows, k: this.ink.strokes }); };
  TruthTableEditor.prototype.beforeChange = function () { this.undo.push(this.snapshot()); if (this.undo.length > 300) this.undo.shift(); this.redo = []; };
  TruthTableEditor.prototype.restore = function (s) { var d = JSON.parse(s); this.inputs = d.i; this.outputs = d.o; this.rows = d.r; this.ink.strokes = d.k; this.draw(); this.changed(); };
  TruthTableEditor.prototype.doUndo = function () { if (!this.undo.length) return; this.redo.push(this.snapshot()); this.restore(this.undo.pop()); };
  TruthTableEditor.prototype.doRedo = function () { if (!this.redo.length) return; this.undo.push(this.snapshot()); this.restore(this.redo.pop()); };
  TruthTableEditor.prototype.changed = function () { if (this.o.onChange) this.o.onChange(); };
  TruthTableEditor.prototype.editCols = function (di, dout) {
    this.beforeChange();
    var pool = 'xyzwabcdefgh'.split('');
    if (di > 0 && this.inputs.length < 6) { var nm = pool.filter(function (v) { return this.inputs.indexOf(v) < 0; }, this)[0] || 'v'; this.inputs.push(nm); this.rows = []; }
    if (di < 0 && this.inputs.length > 1) { this.inputs.pop(); this.rows = []; }
    if (dout > 0 && this.outputs.length < 6) { var on = 'FGHABCDE'.split('').filter(function (v) { return this.outputs.indexOf(v) < 0; }, this)[0] || 'Y'; this.outputs.push(on); }
    if (dout < 0 && this.outputs.length > 1) { this.outputs.pop(); }
    this.fixRows(); this.cursor = { r: 0, c: 0 }; this.draw(); this.changed();
  };
  TruthTableEditor.prototype.spec = function () { return { kind: 'truthtable', inputs: this.inputs, outputs: this.outputs, rows: this.rows }; };
  TruthTableEditor.prototype.draw = function () {
    var f = this.frame;
    while (f.firstChild) f.removeChild(f.firstChild);
    var focused = document.activeElement === this.svg;
    this.L = R.drawTruthTable(f, this.spec(), { editable: !this.o.readOnly, cursor: !this.o.readOnly && focused ? this.cursor.r + ',' + this.cursor.c : null, editHeaders: !!this.cfg.editable_headers && !this.o.readOnly });
    this.ink.layer = svgEl('g', { 'class': 'ink' }, f);
    this.ink.draw();
    this.canvas.setSize({ x: 0, y: 0, w: this.L.w, h: this.L.h });
  };
  TruthTableEditor.prototype.setCell = function (r, c, v) {
    if (this.rows[r][c] === v) return;
    this.beforeChange();
    this.rows[r][c] = v; this.draw(); this.changed();
  };
  TruthTableEditor.prototype.bind = function () {
    var self = this, svg = this.svg;
    this.ink.attach(svg);
    svg.addEventListener('focus', function () { self.draw(); });
    svg.addEventListener('blur', function () { setTimeout(function () { self.draw(); }, 0); });
    svg.addEventListener('pointerdown', function (ev) {
      var t = ev.target, key = t.getAttribute && t.getAttribute('data-cell');
      if (!key) return;
      ev.preventDefault();
      var rc = key.split(',').map(Number);
      self.cursor = { r: rc[0], c: rc[1] };
      svg.focus();
      var cur = self.rows[rc[0]][rc[1]], next = { '': '0', '0': '1', '1': self.dontcare ? 'X' : '0', X: '0' }[cur] || '0';
      self.setCell(rc[0], rc[1], next);
    });
    svg.addEventListener('dblclick', function (ev) {
      var t = ev.target.closest ? ev.target.closest('[data-head]') : null;
      if (!t) return;
      var i = +t.getAttribute('data-head'), isIn = i < self.inputs.length, cur = isIn ? self.inputs[i] : self.outputs[i - self.inputs.length];
      var host = self.canvas.wrap, r = t.getBoundingClientRect(), hr = host.getBoundingClientRect();
      inlineInput(host, r.left - hr.left - 6, r.top - hr.top - 4, cur, function (v) {
        v = v.trim(); if (!v) return;
        self.beforeChange();
        if (isIn) self.inputs[i] = v; else self.outputs[i - self.inputs.length] = v;
        self.draw(); self.changed();
      }, { width: 60, prime: true });
    });
    svg.addEventListener('keydown', function (ev) {
      var k = ev.key, c = self.cursor, nr = self.rows.length, nc = self.outputs.length, ctrl = ev.ctrlKey || ev.metaKey;
      if (ctrl && (k === 'z' || k === 'Z') && !ev.shiftKey) { ev.preventDefault(); self.doUndo(); return; }
      if (ctrl && (k === 'y' || ((k === 'z' || k === 'Z') && ev.shiftKey))) { ev.preventDefault(); self.doRedo(); return; }
      if (ctrl || ev.altKey) return;
      if (k === 'ArrowDown') { c.r = Math.min(nr - 1, c.r + 1); }
      else if (k === 'ArrowUp') { c.r = Math.max(0, c.r - 1); }
      else if (k === 'ArrowRight' || (k === 'Tab' && !ev.shiftKey && c.c < nc - 1)) { c.c = Math.min(nc - 1, c.c + 1); }
      else if (k === 'ArrowLeft' || (k === 'Tab' && ev.shiftKey && c.c > 0)) { c.c = Math.max(0, c.c - 1); }
      else if (k === '0' || k === '1' || ((k === 'x' || k === 'X' || k === '-') && self.dontcare)) {
        self.setCell(c.r, c.c, k === '-' ? 'X' : k.toUpperCase());
        if (c.r < nr - 1) c.r++; else if (c.c < nc - 1) { c.c++; c.r = 0; }
      } else if (k === 'Backspace' || k === 'Delete' || k === ' ') { self.setCell(c.r, c.c, ''); if (k === 'Backspace' && c.r > 0) c.r--; }
      else if (k === 'p' || k === 'P') { self.ink.setMode(self.ink.mode === 'pen' ? null : 'pen'); }
      else return;
      ev.preventDefault();
      self.draw();
    });
  };
  TruthTableEditor.prototype.get = function () {
    var a = { inputs: this.inputs.slice(), outputs: this.outputs.slice(), rows: clone(this.rows) };
    var ink = this.ink.get(); if (ink.length) a.ink = ink;
    return a;
  };
  TruthTableEditor.prototype.figure = function () { var f = clone(this.spec()); var ink = this.ink.get(); if (ink.length) f.ink = ink; return f; };
  TruthTableEditor.prototype.isBlank = function () { return !this.rows.some(function (r) { return r.some(function (v) { return v !== ''; }); }) && !this.ink.strokes.length; };
  TruthTableEditor.prototype.focus = function () { this.svg.focus(); };

  // ------------------------------------------------------------------ timing diagram editor
  function TimingEditor(part, o) {
    var self = this, cfg = part.config || {}, init = o.initial || {};
    this.kind = 'timing'; this.graphical = true; this.o = o; this.cfg = cfg;
    var slots = cfg.slots || 0;
    (cfg.signals || []).forEach(function (s) { slots = Math.max(slots, (s.wave || '').length); });
    if (cfg.labels) slots = Math.max(slots, cfg.labels.length);
    this.slots = Math.max(1, slots || 8);
    var saved = {};
    (init.signals || []).forEach(function (s) { saved[s.name] = s.wave; });
    this.signals = (cfg.signals && cfg.signals.length ? cfg.signals : [{ name: 'F', given: false }]).map(function (s) {
      var wave = s.given ? R.expandWave(s.wave, self.slots).join('') : (saved[s.name] || s.wave || '');
      wave = (wave + new Array(self.slots + 1).join('?')).slice(0, self.slots);
      return { name: s.name, given: !!s.given, clock: !!s.clock, wave: wave.split('') };
    });
    this.cursor = null;
    this.undo = []; this.redo = [];
    this.el = h('div', { 'class': 'ed ed-timing' });
    this.canvas = new Canvas({ zoom: 1.3 });
    this.svg = this.canvas.svg; this.frame = this.canvas.frame;
    this.ink = new Ink(this);
    if (!o.readOnly) {
      var tb = h('div', { 'class': 'toolbar' });
      tb.appendChild(h('span', { 'class': 'tb-hint', html: 'Click or drag across the slots of a signal to paint it high/low. Keys: <kbd>1</kbd> <kbd>0</kbd> <kbd>X</kbd> fill the selected slot, arrows move' }));
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(btn('Clear signal', 'Erase the waveform of the selected (or first) answer signal', function () {
        var r = self.cursor ? self.cursor.r : self.signals.findIndex(function (s) { return !s.given; });
        if (r < 0 || self.signals[r].given) return;
        self.beforeChange();
        self.signals[r].wave = self.signals[r].wave.map(function () { return '?'; });
        self.draw(); self.changed();
      }));
      tb.appendChild(btn('↶', 'Undo (Ctrl+Z)', function () { self.doUndo(); }));
      tb.appendChild(btn('↷', 'Redo (Ctrl+Y)', function () { self.doRedo(); }));
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(this.ink.toolbar);
      this.el.appendChild(tb);
    }
    this.el.appendChild(this.canvas.wrap);
    this.ink.set(init.ink);
    if (!o.readOnly) this.bind();
    this.draw();
  }
  TimingEditor.prototype.snapshot = function () { return JSON.stringify({ s: this.signals.map(function (s) { return s.wave; }), k: this.ink.strokes }); };
  TimingEditor.prototype.beforeChange = function () { this.undo.push(this.snapshot()); if (this.undo.length > 300) this.undo.shift(); this.redo = []; };
  TimingEditor.prototype.restore = function (st) { var d = JSON.parse(st), self = this; d.s.forEach(function (w, i) { self.signals[i].wave = w; }); this.ink.strokes = d.k; this.draw(); this.changed(); };
  TimingEditor.prototype.doUndo = function () { if (!this.undo.length) return; this.redo.push(this.snapshot()); this.restore(this.undo.pop()); };
  TimingEditor.prototype.doRedo = function () { if (!this.redo.length) return; this.undo.push(this.snapshot()); this.restore(this.redo.pop()); };
  TimingEditor.prototype.changed = function () { if (this.o.onChange) this.o.onChange(); };
  TimingEditor.prototype.spec = function () {
    return { kind: 'timing', slots: this.slots, labels: this.cfg.labels, signals: this.signals.map(function (s) { return { name: s.name, wave: s.wave.join(''), clock: s.clock || undefined }; }) };
  };
  TimingEditor.prototype.draw = function () {
    var f = this.frame, self = this;
    while (f.firstChild) f.removeChild(f.firstChild);
    var editable = {}, bg = {};
    this.signals.forEach(function (s, i) { if (!s.given && !self.o.readOnly) { editable[i] = true; bg[i] = '#f6faff'; } });
    var colors = this.signals.map(function (s) { return s.given ? '#1c1c1c' : '#1e63d6'; });
    this.L = R.drawTiming(f, this.spec(), { editable: editable, rowBg: bg, colors: colors });
    if (this.cursor && document.activeElement === this.svg) {
      var L = this.L;
      svgEl('rect', { x: L.x0 + this.cursor.k * L.sw + 1, y: L.y0 + this.cursor.r * L.rh + 1, width: L.sw - 2, height: L.rh - 4, fill: 'none', stroke: '#f59e0b', 'stroke-width': 2, rx: 3, 'pointer-events': 'none' }, f);
    }
    this.ink.layer = svgEl('g', { 'class': 'ink' }, f);
    this.ink.draw();
    this.canvas.setSize({ x: 0, y: 0, w: this.L.w, h: this.L.h });
  };
  TimingEditor.prototype.slotAt = function (p) {
    var L = this.L, k = Math.floor((p.x - L.x0) / L.sw), r = Math.floor((p.y - L.y0) / L.rh);
    if (k < 0 || k >= this.slots || r < 0 || r >= this.signals.length) return null;
    return { r: r, k: k };
  };
  TimingEditor.prototype.bind = function () {
    var self = this, svg = this.svg, paint = null;
    this.ink.attach(svg);
    svg.addEventListener('focus', function () { self.draw(); });
    svg.addEventListener('blur', function () { setTimeout(function () { self.draw(); }, 0); });
    svg.addEventListener('pointerdown', function (ev) {
      if (ev.button !== 0) return;
      var s = self.slotAt(svgPoint(self.frame, ev));
      svg.focus();
      if (!s || self.signals[s.r].given) return;
      ev.preventDefault();
      try { svg.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
      self.beforeChange();
      var cur = self.signals[s.r].wave[s.k], val = ev.shiftKey ? 'x' : (cur === '1' ? '0' : '1');
      paint = { r: s.r, val: val, last: s.k };
      self.cursor = { r: s.r, k: s.k };
      self.signals[s.r].wave[s.k] = val;
      self.draw(); self.changed();
    });
    svg.addEventListener('pointermove', function (ev) {
      if (!paint) return;
      var p = svgPoint(self.frame, ev), L = self.L, k = Math.max(0, Math.min(self.slots - 1, Math.floor((p.x - L.x0) / L.sw)));
      if (k === paint.last) return;
      var a = Math.min(k, paint.last), b = Math.max(k, paint.last);
      for (var i = a; i <= b; i++) self.signals[paint.r].wave[i] = paint.val;
      paint.last = k; self.cursor = { r: paint.r, k: k };
      self.draw(); self.changed();
    });
    function up() { paint = null; }
    svg.addEventListener('pointerup', up);
    svg.addEventListener('pointercancel', up);
    svg.addEventListener('keydown', function (ev) {
      var k = ev.key, ctrl = ev.ctrlKey || ev.metaKey;
      if (ctrl && (k === 'z' || k === 'Z') && !ev.shiftKey) { ev.preventDefault(); self.doUndo(); return; }
      if (ctrl && (k === 'y' || ((k === 'z' || k === 'Z') && ev.shiftKey))) { ev.preventDefault(); self.doRedo(); return; }
      if (ctrl || ev.altKey) return;
      if (!self.cursor) {
        var first = self.signals.findIndex(function (s) { return !s.given; });
        if (first < 0) return;
        self.cursor = { r: first, k: 0 };
      }
      var c = self.cursor;
      if (k === 'ArrowRight') c.k = Math.min(self.slots - 1, c.k + 1);
      else if (k === 'ArrowLeft') c.k = Math.max(0, c.k - 1);
      else if (k === 'ArrowDown' || k === 'ArrowUp') {
        var dir = k === 'ArrowDown' ? 1 : -1, r = c.r + dir;
        while (r >= 0 && r < self.signals.length && self.signals[r].given) r += dir;
        if (r >= 0 && r < self.signals.length) c.r = r;
      } else if (k === '0' || k === '1' || k === 'x' || k === 'X') {
        self.beforeChange();
        self.signals[c.r].wave[c.k] = k.toLowerCase(); if (c.k < self.slots - 1) c.k++;
        self.changed();
      } else if (k === 'Backspace' || k === 'Delete') {
        self.beforeChange(); self.signals[c.r].wave[c.k] = '?'; if (k === 'Backspace' && c.k > 0) c.k--; self.changed();
      } else if (k === 'p' || k === 'P') self.ink.setMode(self.ink.mode === 'pen' ? null : 'pen');
      else return;
      ev.preventDefault(); self.draw();
    });
  };
  TimingEditor.prototype.get = function () {
    var a = { signals: this.signals.map(function (s) { var o = { name: s.name, wave: s.wave.join('') }; if (s.given) o.given = true; return o; }) };
    var ink = this.ink.get(); if (ink.length) a.ink = ink;
    return a;
  };
  TimingEditor.prototype.figure = function () { var f = clone(this.spec()); var ink = this.ink.get(); if (ink.length) f.ink = ink; return f; };
  TimingEditor.prototype.isBlank = function () { return !this.signals.some(function (s) { return !s.given && s.wave.some(function (c) { return c !== '?'; }); }) && !this.ink.strokes.length; };
  TimingEditor.prototype.focus = function () { this.svg.focus(); };

  // ------------------------------------------------------------------ state diagram editor
  function StateEditor(part, o) {
    var self = this, cfg = part.config || {}, init = o.initial || {};
    this.kind = 'statediagram'; this.graphical = true; this.o = o;
    var base = init.states && init.states.length ? init : { states: (cfg.states || []).map(function (s) { return typeof s === 'object' ? s : { id: String(s) }; }), transitions: [], initial: cfg.initial };
    var L = R.stateLayout(base);
    this.states = L.states.map(function (s) { return { id: s.id, x: Math.round(L.pos[s.id].x), y: Math.round(L.pos[s.id].y) }; });
    this.trans = clone(base.transitions || []);
    this.initial = base.initial;
    this.sel = null; // {state:id} | {trans:i}
    this.tool = 'move';
    this.undo = []; this.redo = [];
    this.el = h('div', { 'class': 'ed ed-state' });
    this.canvas = new Canvas({ zoom: 1 });
    this.canvas.wrap.classList.add('state-canvas');
    this.svg = this.canvas.svg; this.frame = this.canvas.frame;
    this.ink = new Ink(this);
    if (!o.readOnly) {
      var tb = h('div', { 'class': 'toolbar' });
      this.moveBtn = btn('✥ Move', 'Move states (drag). Double-click empty space to add a state.', function () { self.setTool('move'); });
      this.connBtn = btn('→ Connect', 'Connect: drag from one state to another (or back to itself) to add a transition (C). Shift+drag also works.', function () { self.setTool('connect'); });
      tb.appendChild(this.moveBtn); tb.appendChild(this.connBtn);
      tb.appendChild(btn('+ State', 'Add a state', function () { self.addState(); }));
      tb.appendChild(btn('Initial', 'Mark the selected state as the initial state', function () { if (self.sel && self.sel.state !== undefined) { self.beforeChange(); self.initial = self.sel.state; self.draw(); self.changed(); } else toast('Select a state first.'); }));
      tb.appendChild(btn('Delete', 'Delete the selected state or transition (Del)', function () { self.deleteSel(); }));
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(btn('↶', 'Undo (Ctrl+Z)', function () { self.doUndo(); }));
      tb.appendChild(btn('↷', 'Redo (Ctrl+Y)', function () { self.doRedo(); }));
      tb.appendChild(h('span', { 'class': 'sep' }));
      tb.appendChild(this.ink.toolbar);
      this.el.appendChild(tb);
      this.el.appendChild(h('div', { 'class': 'tb-hint line', html: 'Double-click empty space = new state · drag a state = move · <b>Connect</b> (or Shift+drag) from a state to another = transition · double-click a state/label to rename' }));
    }
    this.el.appendChild(this.canvas.wrap);
    this.ink.set(init.ink);
    if (!o.readOnly) this.bind();
    this.setTool('move');
  }
  StateEditor.prototype.setTool = function (t) { this.tool = t; if (this.moveBtn) { this.moveBtn.classList.toggle('on', t === 'move'); this.connBtn.classList.toggle('on', t === 'connect'); } this.ink.setMode(null); this.draw(); };
  StateEditor.prototype.snapshot = function () { return JSON.stringify({ s: this.states, t: this.trans, i: this.initial, k: this.ink.strokes }); };
  StateEditor.prototype.beforeChange = function () { this.undo.push(this.snapshot()); if (this.undo.length > 200) this.undo.shift(); this.redo = []; };
  StateEditor.prototype.restore = function (st) { var d = JSON.parse(st); this.states = d.s; this.trans = d.t; this.initial = d.i; this.ink.strokes = d.k; this.sel = null; this.draw(); this.changed(); };
  StateEditor.prototype.doUndo = function () { if (!this.undo.length) return; this.redo.push(this.snapshot()); this.restore(this.undo.pop()); };
  StateEditor.prototype.doRedo = function () { if (!this.redo.length) return; this.undo.push(this.snapshot()); this.restore(this.redo.pop()); };
  StateEditor.prototype.changed = function () { if (this.o.onChange) this.o.onChange(); };
  StateEditor.prototype.spec = function () { return { kind: 'statediagram', states: this.states, transitions: this.trans, initial: this.initial }; };
  StateEditor.prototype.draw = function (preview) {
    var f = this.frame;
    while (f.firstChild) f.removeChild(f.firstChild);
    R.drawStateDiagram(f, this.spec(), { editor: true, selState: this.sel && this.sel.state, selTransition: this.sel && this.sel.trans });
    if (preview) svgEl('line', { x1: preview[0], y1: preview[1], x2: preview[2], y2: preview[3], stroke: '#2563eb', 'stroke-width': 1.5, 'stroke-dasharray': '5 4', 'pointer-events': 'none' }, f);
    this.ink.layer = svgEl('g', { 'class': 'ink' }, f);
    this.ink.draw();
    var maxX = 560, maxY = 380;
    this.states.forEach(function (s) { maxX = Math.max(maxX, s.x + 120); maxY = Math.max(maxY, s.y + 110); });
    this.canvas.setSize({ x: 0, y: 0, w: maxX, h: maxY });
  };
  StateEditor.prototype.stateAt = function (p) {
    for (var i = this.states.length - 1; i >= 0; i--) { var s = this.states[i]; if (Math.hypot(p.x - s.x, p.y - s.y) <= 26) return s; }
    return null;
  };
  StateEditor.prototype.addState = function (x, y) {
    var ids = this.states.map(function (s) { return s.id; }), n = 0, id;
    do { id = 'S' + n++; } while (ids.indexOf(id) >= 0);
    this.beforeChange();
    this.states.push({ id: id, x: Math.round(x || 80 + 70 * (this.states.length % 6)), y: Math.round(y || 80 + 90 * Math.floor(this.states.length / 6)) });
    this.sel = { state: id };
    this.draw(); this.changed();
    this.renameState(id);
  };
  StateEditor.prototype.renameState = function (id) {
    var self = this, s = this.states.filter(function (q) { return q.id === id; })[0];
    if (!s) return;
    var pt = this.toScreen(s.x, s.y);
    inlineInput(this.canvas.wrap, pt.x - 30, pt.y - 12, s.id, function (v) {
      v = v.trim();
      if (!v || v === s.id) return;
      if (self.states.some(function (q) { return q.id === v; })) { toast('There is already a state ' + v); return; }
      self.beforeChange();
      self.trans.forEach(function (t) { if (t.from === s.id) t.from = v; if (t.to === s.id) t.to = v; });
      if (self.initial === s.id) self.initial = v;
      s.id = v; self.sel = { state: v };
      self.draw(); self.changed();
    }, { width: 60 });
  };
  StateEditor.prototype.editLabel = function (i, isNew) {
    var self = this, t = this.trans[i];
    if (!t) return;
    var a = this.states.filter(function (q) { return q.id === t.from; })[0], b = this.states.filter(function (q) { return q.id === t.to; })[0];
    if (!a || !b) return;
    var mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2 - (a === b ? 60 : 0);
    var pt = this.toScreen(mx, my);
    inlineInput(this.canvas.wrap, pt.x - 30, pt.y - 12, t.label || '', function (v) {
      if (!isNew) self.beforeChange();
      t.label = v.trim(); self.draw(); self.changed();
    }, { width: 64 });
  };
  StateEditor.prototype.toScreen = function (x, y) {
    var m = this.frame.getScreenCTM(), r = this.canvas.wrap.getBoundingClientRect();
    return { x: m.a * x + m.e - r.left + this.canvas.wrap.scrollLeft, y: m.d * y + m.f - r.top + this.canvas.wrap.scrollTop };
  };
  StateEditor.prototype.deleteSel = function () {
    var self = this;
    if (!this.sel) return;
    this.beforeChange();
    if (this.sel.state !== undefined) {
      var id = this.sel.state;
      this.states = this.states.filter(function (s) { return s.id !== id; });
      this.trans = this.trans.filter(function (t) { return t.from !== id && t.to !== id; });
      if (this.initial === id) this.initial = undefined;
    } else if (this.sel.trans !== undefined) {
      var t0 = this.trans[this.sel.trans];
      this.trans = this.trans.filter(function (t) { return !(t.from === t0.from && t.to === t0.to); });
    }
    this.sel = null; this.draw(); this.changed();
    void self;
  };
  StateEditor.prototype.bind = function () {
    var self = this, svg = this.svg, drag = null;
    this.ink.attach(svg);
    svg.addEventListener('pointerdown', function (ev) {
      if (ev.button !== 0) return;
      svg.focus();
      var p = svgPoint(self.frame, ev), s = self.stateAt(p), tr = ev.target.getAttribute && ev.target.getAttribute('data-trans');
      if (s) {
        ev.preventDefault();
        try { svg.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
        self.sel = { state: s.id };
        var connect = self.tool === 'connect' || ev.shiftKey;
        drag = { s: s, p0: p, ox: s.x, oy: s.y, connect: connect, moved: false, snap: connect ? null : self.snapshot() };
        self.draw();
      } else if (tr !== null && tr !== undefined) {
        self.sel = { trans: +tr }; self.draw();
      } else { self.sel = null; self.draw(); }
    });
    svg.addEventListener('pointermove', function (ev) {
      if (!drag) return;
      var p = svgPoint(self.frame, ev);
      if (Math.hypot(p.x - drag.p0.x, p.y - drag.p0.y) > 3) drag.moved = true;
      if (drag.connect) { self.draw([drag.s.x, drag.s.y, p.x, p.y]); return; }
      drag.s.x = Math.round(drag.ox + p.x - drag.p0.x); drag.s.y = Math.round(drag.oy + p.y - drag.p0.y);
      drag.s.x = Math.max(30, drag.s.x); drag.s.y = Math.max(40, drag.s.y);
      self.draw();
    });
    svg.addEventListener('pointerup', function (ev) {
      if (!drag) return;
      var d = drag; drag = null;
      if (d.connect) {
        var t = self.stateAt(svgPoint(self.frame, ev));
        if (t && (d.moved || t === d.s)) {
          self.beforeChange();
          self.trans.push({ from: d.s.id, to: t.id, label: '' });
          self.sel = { trans: self.trans.length - 1 };
          self.draw(); self.changed();
          self.editLabel(self.trans.length - 1, true);
        } else self.draw();
      } else if (d.moved) {
        self.undo.push(d.snap); self.redo = []; self.changed();
      }
    });
    svg.addEventListener('pointercancel', function () { drag = null; self.draw(); });
    svg.addEventListener('dblclick', function (ev) {
      var p = svgPoint(self.frame, ev), s = self.stateAt(p), tr = ev.target.getAttribute && ev.target.getAttribute('data-trans');
      if (s) self.renameState(s.id);
      else if (tr !== null && tr !== undefined) self.editLabel(+tr);
      else self.addState(p.x, p.y);
    });
    svg.addEventListener('keydown', function (ev) {
      var k = ev.key, ctrl = ev.ctrlKey || ev.metaKey;
      if (ctrl && (k === 'z' || k === 'Z') && !ev.shiftKey) { ev.preventDefault(); self.doUndo(); return; }
      if (ctrl && (k === 'y' || ((k === 'z' || k === 'Z') && ev.shiftKey))) { ev.preventDefault(); self.doRedo(); return; }
      if (ctrl) return;
      if (k === 'Delete' || k === 'Backspace') { ev.preventDefault(); self.deleteSel(); }
      else if (k === 'c' || k === 'C') self.setTool(self.tool === 'connect' ? 'move' : 'connect');
      else if (k === 'p' || k === 'P') self.ink.setMode(self.ink.mode === 'pen' ? null : 'pen');
      else if (k === 'Escape') { self.sel = null; self.setTool('move'); }
    });
  };
  StateEditor.prototype.get = function () {
    var a = { states: clone(this.states), transitions: clone(this.trans) };
    if (this.initial !== undefined) a.initial = this.initial;
    var ink = this.ink.get(); if (ink.length) a.ink = ink;
    return a;
  };
  StateEditor.prototype.figure = function () { var f = clone(this.spec()); var ink = this.ink.get(); if (ink.length) f.ink = ink; return f; };
  StateEditor.prototype.isBlank = function () { return !this.trans.length && !this.ink.strokes.length; };
  StateEditor.prototype.focus = function () { this.svg.focus(); };

  // ------------------------------------------------------------------ state table (simple grid)
  function StateTableEditor(part, o) {
    var self = this, cfg = part.config || {}, init = o.initial || {};
    this.kind = 'statetable'; this.graphical = false; this.o = o;
    this.header = (init.header || cfg.header || ['Present state', 'Input', 'Next state', 'Output']).slice();
    var n = cfg.rows || 4;
    this.rows = clone(init.rows || []);
    while (this.rows.length < n) this.rows.push(this.header.map(function () { return ''; }));
    this.el = h('div', { 'class': 'ed ed-statetable' });
    this.table = h('table', { 'class': 'grid-table' });
    this.el.appendChild(this.table);
    if (!o.readOnly) {
      var tb = h('div', { 'class': 'toolbar' });
      tb.appendChild(btn('+ row', 'Add a row', function () { self.rows.push(self.header.map(function () { return ''; })); self.build(); self.changed(); }));
      tb.appendChild(btn('− row', 'Remove the last row', function () { if (self.rows.length > 1) { self.rows.pop(); self.build(); self.changed(); } }));
      this.el.insertBefore(tb, this.table);
    }
    this.build();
  }
  StateTableEditor.prototype.changed = function () { if (this.o.onChange) this.o.onChange(); };
  StateTableEditor.prototype.build = function () {
    var self = this, t = this.table;
    t.innerHTML = '';
    var tr = h('tr');
    this.header.forEach(function (hd) { tr.appendChild(h('th', { text: hd })); });
    t.appendChild(h('thead', {}, [tr]));
    var tb = h('tbody');
    this.rows.forEach(function (r, ri) {
      var row = h('tr');
      self.header.forEach(function (x, ci) {
        var inp = h('input', { type: 'text', value: r[ci] || '', spellcheck: 'false', 'class': 'cell-input' });
        if (self.o.readOnly) inp.readOnly = true;
        inp.addEventListener('input', function () { self.rows[ri][ci] = inp.value; self.changed(); });
        inp.addEventListener('keydown', function (ev) {
          var move = { ArrowDown: [1, 0], ArrowUp: [-1, 0], Enter: [1, 0] }[ev.key];
          if (!move) return;
          var nxt = t.querySelector('tbody tr:nth-child(' + (ri + 1 + move[0]) + ') td:nth-child(' + (ci + 1) + ') input');
          if (nxt) { ev.preventDefault(); nxt.focus(); nxt.select(); }
        });
        row.appendChild(h('td', {}, [inp]));
      });
      tb.appendChild(row);
    });
    t.appendChild(tb);
  };
  StateTableEditor.prototype.get = function () { return { header: this.header.slice(), rows: clone(this.rows) }; };
  StateTableEditor.prototype.figure = function () { return { kind: 'table', header: this.header, rows: this.rows }; };
  StateTableEditor.prototype.isBlank = function () { return !this.rows.some(function (r) { return r.some(function (v) { return String(v).trim(); }); }); };
  StateTableEditor.prototype.focus = function () { var i = this.table.querySelector('input'); if (i) i.focus(); };

  // ------------------------------------------------------------------ bits (register boxes)
  function BitsEditor(part, o) {
    var self = this, cfg = part.config || {}, init = o.initial || {};
    this.kind = 'bits'; this.graphical = false; this.o = o;
    this.regs = (cfg.registers && cfg.registers.length ? cfg.registers : [{ label: '', width: 8 }]).map(function (r, i) {
      var w = r.width || 8, saved = (init.registers || [])[i] || '';
      return { label: r.label || '', width: w, bits: (saved + new Array(w + 1).join('_')).slice(0, w).split('').map(function (c) { return c === '_' || c === ' ' || c === '?' ? '' : c; }) };
    });
    this.el = h('div', { 'class': 'ed ed-bits' });
    this.boxes = [];
    this.regs.forEach(function (r, ri) {
      var row = h('div', { 'class': 'bits-row' });
      if (r.label || cfg.labels) row.appendChild(h('span', { 'class': 'bits-label', html: esc(R.prettify(r.label || ('R' + ri))) + ' =' }));
      var group = h('span', { 'class': 'bits-boxes' });
      self.boxes[ri] = [];
      for (var i = 0; i < r.width; i++) (function (i) {
        var b = h('input', { type: 'text', 'class': 'bit-box', maxlength: '1', value: r.bits[i], inputmode: 'numeric', 'aria-label': (r.label || 'register') + ' bit ' + (r.width - 1 - i) });
        if (o.readOnly) b.readOnly = true;
        if (cfg.nibbles !== false && i > 0 && i % 4 === 0 && r.width > 4) b.classList.add('nib');
        b.addEventListener('keydown', function (ev) {
          var k = ev.key;
          if (k === '0' || k === '1') { ev.preventDefault(); set(ri, i, k); focusBox(ri, i + 1); }
          else if (k === 'Backspace') { ev.preventDefault(); if (r.bits[i]) set(ri, i, ''); else { focusBox(ri, i - 1); set(ri, Math.max(0, i - 1), ''); } }
          else if (k === 'Delete' || k === ' ') { ev.preventDefault(); set(ri, i, ''); }
          else if (k === 'ArrowLeft') { ev.preventDefault(); focusBox(ri, i - 1); }
          else if (k === 'ArrowRight') { ev.preventDefault(); focusBox(ri, i + 1); }
          else if (k === 'ArrowDown') { ev.preventDefault(); focusBox(ri + 1, i); }
          else if (k === 'ArrowUp') { ev.preventDefault(); focusBox(ri - 1, i); }
          else if (k.length === 1 && !ev.ctrlKey && !ev.metaKey) ev.preventDefault();
        });
        b.addEventListener('paste', function (ev) {
          var t = (ev.clipboardData || window.clipboardData).getData('text').replace(/[^01]/g, '');
          if (!t) return;
          ev.preventDefault();
          for (var j = 0; j < t.length && i + j < r.width; j++) set(ri, i + j, t[j]);
          focusBox(ri, Math.min(r.width - 1, i + t.length));
        });
        b.addEventListener('focus', function () { b.select(); });
        b.addEventListener('click', function () { if (!o.readOnly && !r.bits[i]) { /* typing is the main input */ } });
        b.addEventListener('dblclick', function () { if (!o.readOnly) set(ri, i, r.bits[i] === '1' ? '0' : '1'); });
        self.boxes[ri].push(b);
        group.appendChild(b);
      })(i);
      row.appendChild(group);
      self.el.appendChild(row);
    });
    if (!o.readOnly) this.el.appendChild(h('div', { 'class': 'tb-hint line', html: 'Type <kbd>0</kbd>/<kbd>1</kbd> (moves right), Backspace, arrows; double-click a box toggles it; you can paste a bit string.' }));
    function set(ri, i, v) { self.regs[ri].bits[i] = v; self.boxes[ri][i].value = v; if (o.onChange) o.onChange(); }
    function focusBox(ri, i) { var row = self.boxes[ri]; if (!row) return; i = Math.max(0, Math.min(row.length - 1, i)); row[i].focus(); }
  }
  BitsEditor.prototype.get = function () { return { registers: this.regs.map(function (r) { var s = r.bits.map(function (b) { return b || '_'; }).join(''); return /^_+$/.test(s) ? '' : s; }) }; };
  BitsEditor.prototype.figure = function () { return { kind: 'register', registers: this.regs.map(function (r) { return { label: r.label, bits: r.bits.map(function (b) { return b || ' '; }).join(''), width: r.width }; }) }; };
  BitsEditor.prototype.isBlank = function () { return !this.regs.some(function (r) { return r.bits.some(Boolean); }); };
  BitsEditor.prototype.focus = function () { if (this.boxes[0] && this.boxes[0][0]) this.boxes[0][0].focus(); };

  // ------------------------------------------------------------------ text / expr / number / choice
  function TextEditor(part, o) {
    var cfg = part.config || {}, init = o.initial || {}, kind = part.answer_kind, self = this;
    this.kind = kind; this.graphical = false; this.o = o;
    this.el = h('div', { 'class': 'ed ed-text' });
    if (kind === 'expr') {
      this.box = new ExprBox({ label: cfg.label || 'F =', value: init.text || '', readOnly: o.readOnly, onChange: o.onChange, keys: ['′', '+', '·', '⊕', '(', ')', 'Σ', 'Π'], validate: true });
      this.el.appendChild(this.box.el);
      this.get = function () { return { text: self.box.get() }; };
      this.focus = function () { self.box.input.focus(); };
    } else if (kind === 'number') {
      var row = h('div', { 'class': 'expr-box' });
      if (cfg.label) row.appendChild(h('label', { 'class': 'expr-label', html: esc(R.prettify(cfg.label)) }));
      var inp = h('input', { type: 'text', 'class': 'expr-input num', spellcheck: 'false', autocomplete: 'off', value: init.text || '' });
      if (o.readOnly) inp.readOnly = true;
      inp.addEventListener('input', function () { if (o.onChange) o.onChange(); });
      row.appendChild(inp);
      if (cfg.unit) row.appendChild(h('span', { 'class': 'unit', text: cfg.unit }));
      this.el.appendChild(row);
      this.get = function () { return { text: inp.value }; };
      this.focus = function () { inp.focus(); };
    } else if (kind === 'choice') {
      var name = 'ch' + Math.random().toString(36).slice(2), opts = cfg.options || ['Yes', 'No'], radios = [];
      var wrap = h('div', { 'class': 'choice-box' });
      if (cfg.label) wrap.appendChild(h('span', { 'class': 'expr-label', html: esc(R.prettify(cfg.label)) }));
      opts.forEach(function (op, i) {
        var r = h('input', { type: 'radio', name: name, value: op });
        if (init.choice === op) r.checked = true;
        if (o.readOnly) r.disabled = true;
        r.addEventListener('change', function () { if (o.onChange) o.onChange(); });
        radios.push(r);
        wrap.appendChild(h('label', { 'class': 'choice' }, [r, h('span', { text: ' ' + op }), h('kbd', { text: String(i + 1) })]));
      });
      wrap.setAttribute('tabindex', '0');
      wrap.addEventListener('keydown', function (ev) { var n = parseInt(ev.key, 10); if (n >= 1 && n <= radios.length && !o.readOnly) { radios[n - 1].checked = true; if (o.onChange) o.onChange(); } });
      this.el.appendChild(wrap);
      this.get = function () { var c = radios.filter(function (r) { return r.checked; })[0]; return { choice: c ? c.value : '' }; };
      this.focus = function () { wrap.focus(); };
    } else {
      var ta = h('textarea', { 'class': 'text-input', rows: String(cfg.lines || 4), spellcheck: 'false' });
      ta.value = init.text || '';
      if (o.readOnly) ta.readOnly = true;
      ta.addEventListener('input', function () { if (o.onChange) o.onChange(); });
      this.el.appendChild(ta);
      this.get = function () { return { text: ta.value }; };
      this.focus = function () { ta.focus(); };
    }
  }
  TextEditor.prototype.figure = function () { return null; };
  TextEditor.prototype.isBlank = function () { var a = this.get(); return !String(a.text || a.choice || '').trim(); };

  // ------------------------------------------------------------------ factory
  function create(part, o) {
    o = o || {};
    var k = part.answer_kind || 'text';
    switch (k) {
      case 'kmap': return new KmapEditor(part, o);
      case 'truthtable': return new TruthTableEditor(part, o);
      case 'timing': return new TimingEditor(part, o);
      case 'statediagram': return new StateEditor(part, o);
      case 'statetable': return new StateTableEditor(part, o);
      case 'bits': return new BitsEditor(part, o);
      case 'circuit': return new root.CircuitEditor(part, o);
      default: return new TextEditor(part, o);
    }
  }

  root.BoardUI = { h: h, btn: btn, toast: toast, modal: modal, inlineInput: inlineInput, insertAt: insertAt, svgPoint: svgPoint, clone: clone, esc: esc, plainPrime: plainPrime, Ink: Ink, ExprBox: ExprBox, groupTerm: groupTerm };
  root.BoardEditors = { create: create, KmapEditor: KmapEditor, TruthTableEditor: TruthTableEditor, TimingEditor: TimingEditor, StateEditor: StateEditor, BitsEditor: BitsEditor, TextEditor: TextEditor };
})(window);
