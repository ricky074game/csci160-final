/* board.js - the Logic Board app shell: loads the session, shows the question (markdown + figures) on top and
 * one workspace per part below, runs the timer, autosaves, exports PNGs and submits to tools/board.py.
 * Modes (session.mode): answer | sheet (mock: one question per page) | draw | view (read-only) | snap (offscreen PNG).
 */
(function () {
  'use strict';
  var UI = window.BoardUI, R = window.LogicRender, h = UI.h, btn = UI.btn, toast = UI.toast;
  var APP = { session: null, editors: {}, panes: {}, current: 0, dirty: false, t0: Date.now(), base: 0, done: false, autoSubmitted: false };
  window.BoardApp = APP;

  function post(path, data) {
    return fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data || {}) }).then(function (r) { return r.json(); });
  }
  function log(msg) { if (APP.session && APP.session.static) return; try { navigator.sendBeacon('/log', JSON.stringify({ msg: String(msg) })); } catch (e) { /* ignore */ } }
  window.addEventListener('error', function (ev) { log((ev.message || 'error') + ' @' + (ev.filename || '') + ':' + (ev.lineno || '')); });
  window.addEventListener('unhandledrejection', function (ev) { log('promise: ' + (ev.reason && ev.reason.message || ev.reason)); });

  // ------------------------------------------------------------------ markdown (small, safe)
  function inline(s) {
    s = UI.esc(s);
    s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
    s = s.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/__([^_]+)__/g, '<b>$1</b>');
    s = s.replace(/(^|[^*\w])\*([^*\s][^*]*)\*/g, '$1<i>$2</i>').replace(/(^|[^\w])_([^_\s][^_]*)_(?!\w)/g, '$1<i>$2</i>');
    s = s.replace(/~([^~\s]+)~/g, '<sub>$1</sub>');
    return s;
  }
  function md(text) {
    var lines = String(text || '').replace(/\r/g, '').split('\n'), out = [], i = 0, para = [];
    function flush() { if (para.length) { out.push('<p>' + para.map(inline).join('<br>') + '</p>'); para = []; } }
    while (i < lines.length) {
      var ln = lines[i];
      var fence = ln.match(/^\s*```\s*([\w-]*)/);
      if (fence) {
        flush();
        var lang = fence[1], buf = [];
        i++;
        while (i < lines.length && !/^\s*```/.test(lines[i])) buf.push(lines[i++]);
        i++;
        if (lang === 'figure') out.push('<div class="figure" data-figure="' + UI.esc(buf.join('\n')) + '"></div>');
        else out.push('<pre><code>' + UI.esc(buf.join('\n')) + '</code></pre>');
        continue;
      }
      if (/^\s*\|.*\|\s*$/.test(ln) && i + 1 < lines.length && /^\s*\|?[\s:|-]+\|?\s*$/.test(lines[i + 1]) && lines[i + 1].indexOf('-') >= 0) {
        flush();
        var cells = function (l) { return l.trim().replace(/^\||\|$/g, '').split('|').map(function (c) { return c.trim(); }); };
        var head = cells(ln), rows = [];
        i += 2;
        while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) rows.push(cells(lines[i++]));
        out.push('<table class="md-table"><thead><tr>' + head.map(function (c) { return '<th>' + inline(c) + '</th>'; }).join('') + '</tr></thead><tbody>' +
          rows.map(function (r) { return '<tr>' + r.map(function (c) { return '<td>' + inline(c) + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody></table>');
        continue;
      }
      var hd = ln.match(/^(#{1,4})\s+(.*)$/);
      if (hd) { flush(); out.push('<h' + (hd[1].length + 2) + '>' + inline(hd[2]) + '</h' + (hd[1].length + 2) + '>'); i++; continue; }
      if (/^\s*([-*+]|\d+[.)])\s+/.test(ln)) {
        flush();
        var ordered = /^\s*\d+[.)]/.test(ln), items = [];
        while (i < lines.length && /^\s*([-*+]|\d+[.)])\s+/.test(lines[i])) {
          var item = lines[i].replace(/^\s*([-*+]|\d+[.)])\s+/, '');
          i++;
          while (i < lines.length && /^\s{2,}\S/.test(lines[i]) && !/^\s*([-*+]|\d+[.)])\s+/.test(lines[i])) item += '\n' + lines[i++].trim();
          items.push(item);
        }
        var start = ordered ? parseInt(ln.trim(), 10) : 1;
        out.push((ordered ? '<ol' + (start !== 1 ? ' start="' + start + '"' : '') + '>' : '<ul>') + items.map(function (it) { return '<li>' + it.split('\n').map(inline).join('<br>') + '</li>'; }).join('') + (ordered ? '</ol>' : '</ul>'));
        continue;
      }
      if (/^\s*>\s?/.test(ln)) { flush(); var q = []; while (i < lines.length && /^\s*>\s?/.test(lines[i])) q.push(lines[i++].replace(/^\s*>\s?/, '')); out.push('<blockquote>' + q.map(inline).join('<br>') + '</blockquote>'); continue; }
      if (!ln.trim()) { flush(); i++; continue; }
      para.push(ln); i++;
    }
    flush();
    return out.join('\n');
  }
  APP.md = md;

  function figureBlock(f, scale) {
    var wrap = h('div', { 'class': 'figure' });
    try { R.render(f, wrap, { scale: scale || 1.15, base: APP.session && APP.session.repo_base }); } catch (e) { wrap.textContent = 'figure error: ' + e.message; }
    wrap.title = 'Click to enlarge';
    wrap.addEventListener('click', function () {
      var big = h('div', { 'class': 'figure big' });
      R.render(f, big, { scale: 2, base: APP.session && APP.session.repo_base });
      UI.modal(f.caption || 'Figure', big, { wide: true });
    });
    return wrap;
  }
  function renderMarkdownInto(el, text) {
    el.innerHTML = md(text);
    Array.prototype.forEach.call(el.querySelectorAll('[data-figure]'), function (d) {
      try { var f = JSON.parse(d.getAttribute('data-figure')); d.parentNode.replaceChild(figureBlock(f), d); } catch (e) { d.textContent = 'figure error: ' + e.message; }
    });
  }

  // ------------------------------------------------------------------ boot
  function boot() {
    if (window.BOARD_SESSION) return start(window.BOARD_SESSION);
    fetch('/session').then(function (r) { return r.json(); }).then(start).catch(function (e) {
      document.getElementById('main').innerHTML = '<div class="fatal">Could not load the session from the board server (' + UI.esc(e.message) + '). Is board.py still running?</div>';
    });
  }
  function start(sess) {
    APP.session = sess;
    document.title = (sess.title || 'Logic Board') + ' — Logic Board';
    document.body.classList.add('mode-' + sess.mode);
    if (sess.exam) document.body.classList.add('exam');
    if (sess.mode === 'snap') return snapMode(sess);
    if (sess.mode === 'view') return viewMode(sess);
    boardMode(sess);
  }

  // ------------------------------------------------------------------ snap
  function snapMode(sess) {
    var main = document.getElementById('main'), figs = sess.figures || [];
    main.innerHTML = '';
    var holder = h('div', { id: 'snap' });
    figs.forEach(function (f) { holder.appendChild(figureBlock(f, 1)); });
    main.appendChild(holder);
    R.figuresToPNG(figs, { scale: sess.scale || 2, base: '/repo/' }).then(function (png) {
      return post('/snapdata', { png: png });
    }).then(function () { document.body.setAttribute('data-rendered', '1'); })
      .catch(function (e) { log('snap failed: ' + (e && e.message)); document.body.setAttribute('data-rendered', 'error'); });
  }

  // ------------------------------------------------------------------ view (read-only)
  function viewMode(sess) {
    setHeader(sess, true);
    var main = document.getElementById('main');
    main.innerHTML = '';
    var page = h('div', { 'class': 'view-page' });
    (sess.figures || []).forEach(function (f) { page.appendChild(h('div', { 'class': 'card' }, [figureBlock(f, 1.3)])); });
    (sess.questions || []).forEach(function (q) {
      var card = h('div', { 'class': 'card' });
      card.appendChild(h('div', { 'class': 'q-title', text: q.id + (q.points ? '  ·  ' + q.points + ' pts' : '') }));
      var p = h('div', { 'class': 'prompt' }); renderMarkdownInto(p, q.prompt || ''); card.appendChild(p);
      (q.figures || []).forEach(function (f) { card.appendChild(figureBlock(f)); });
      (q.parts || []).forEach(function (part) {
        var sec = h('div', { 'class': 'part' });
        sec.appendChild(partHead(part));
        (part.figures || []).forEach(function (f) { sec.appendChild(figureBlock(f)); });
        if (sess.show_answers && part.answer !== undefined) {
          sec.appendChild(h('div', { 'class': 'answer-label', text: 'Model answer' }));
          if (typeof part.answer === 'string') { var d = h('div', { 'class': 'prompt' }); renderMarkdownInto(d, part.answer); sec.appendChild(d); }
          else {
            try { var ed = window.BoardEditors.create(part, { readOnly: true, initial: part.answer, exam: true }); sec.appendChild(ed.el); }
            catch (e) { sec.appendChild(h('pre', { text: JSON.stringify(part.answer, null, 1) })); }
          }
        }
        card.appendChild(sec);
      });
      if (sess.show_answers && q.answer) { var a = h('div', { 'class': 'prompt model' }); renderMarkdownInto(a, typeof q.answer === 'string' ? q.answer : JSON.stringify(q.answer)); card.appendChild(h('div', { 'class': 'answer-label', text: 'Answer' })); card.appendChild(a); }
      page.appendChild(card);
    });
    main.appendChild(page);
    document.body.setAttribute('data-rendered', '1');
  }

  // ------------------------------------------------------------------ the board
  function setHeader(sess, viewOnly) {
    var bar = document.getElementById('bar');
    bar.innerHTML = '';
    bar.appendChild(h('div', { 'class': 'brand', text: 'Logic Board' }));
    bar.appendChild(h('div', { 'class': 'title', text: sess.title || sess.id || '' }));
    APP.nav = h('div', { 'class': 'qnav' });
    bar.appendChild(APP.nav);
    bar.appendChild(h('div', { 'class': 'grow' }));
    if (viewOnly) { bar.appendChild(h('span', { 'class': 'badge view', text: sess.show_answers ? 'Model answers' : 'View' })); return; }
    bar.appendChild(h('span', { 'class': 'badge ' + (sess.exam ? 'exam' : 'practice'), text: sess.exam ? 'EXAM MODE — like paper' : 'Practice', title: sess.exam ? 'No simulation, no checks, no hints' : 'Simulation, truth tables and checks are available' }));
    APP.savedEl = h('span', { 'class': 'saved', text: '' });
    bar.appendChild(APP.savedEl);
    APP.timerEl = h('span', { 'class': 'timer', text: '0:00', title: sess.minutes ? 'time left' : 'time spent' });
    bar.appendChild(APP.timerEl);
    if (!sess.static) bar.appendChild(btn('Pause', 'Save and close; resume later with --resume', function () { pause(); }, 'tb'));
    bar.appendChild(btn('Submit <kbd>Ctrl+Enter</kbd>', 'Hand in every part (Ctrl+Enter)', function () { confirmSubmit(); }, 'tb primary submit'));
  }

  function boardMode(sess) {
    setHeader(sess, false);
    var resume = sess.resume || {};
    APP.base = resume.seconds || 0;
    APP.current = Math.min(resume.current || 0, (sess.questions || []).length - 1);
    var main = document.getElementById('main');
    main.innerHTML = '';
    APP.qpane = h('section', { id: 'qpane' });
    APP.split = h('div', { id: 'splitter', title: 'drag to resize; double-click to hide/show the question' });
    APP.apane = h('section', { id: 'apane' });
    main.appendChild(APP.qpane); main.appendChild(APP.split); main.appendChild(APP.apane);
    setupSplitter();
    if (sess.mode === 'sheet') buildNav();
    showQuestion(APP.current);
    if (resume.answers && Object.keys(resume.answers).length) toast('Resumed your saved work.');
    setInterval(tick, 500); tick();
    if (!sess.static) {
      setInterval(autosave, 4000);
      setInterval(function () { post('/heartbeat', {}).catch(function () { }); }, 10000);
      window.addEventListener('beforeunload', function () {
        if (APP.done) return;
        try { navigator.sendBeacon('/close', JSON.stringify({ reason: 'unload', state: state() })); } catch (e) { /* ignore */ }
      });
      document.addEventListener('visibilitychange', function () { if (document.hidden) autosave(true); });
    }
    document.addEventListener('keydown', globalKeys);
  }
  function setupSplitter() {
    var stored = parseFloat(localStorage.getItem('board.qpane') || '0');
    if (stored > 60) { APP.qpane.style.height = stored + 'px'; APP.userSized = true; }
    var drag = null;
    APP.split.addEventListener('pointerdown', function (ev) { drag = { y: ev.clientY, h: APP.qpane.getBoundingClientRect().height }; APP.split.setPointerCapture(ev.pointerId); ev.preventDefault(); });
    APP.split.addEventListener('pointermove', function (ev) {
      if (!drag) return;
      var nh = Math.max(40, Math.min(window.innerHeight - 160, drag.h + ev.clientY - drag.y));
      APP.qpane.style.height = nh + 'px'; APP.qpane.classList.remove('collapsed'); drag.moved = true;
    });
    APP.split.addEventListener('pointerup', function () { if (drag && drag.moved) { APP.userSized = true; localStorage.setItem('board.qpane', APP.qpane.getBoundingClientRect().height); } drag = null; });
    APP.split.addEventListener('dblclick', function () { APP.qpane.classList.toggle('collapsed'); });
  }
  // the question pane hugs a short question (until the student drags the splitter themselves)
  function fitQuestionPane() {
    if (APP.userSized || APP.qpane.classList.contains('collapsed')) return;
    APP.qpane.style.height = 'auto';
    var want = APP.qpane.scrollHeight + 2, max = Math.round(window.innerHeight * 0.42);
    APP.qpane.style.height = Math.max(70, Math.min(want, max)) + 'px';
    setTimeout(function () { // figures may still be laying out
      if (APP.userSized) return;
      APP.qpane.style.height = 'auto';
      APP.qpane.style.height = Math.max(70, Math.min(APP.qpane.scrollHeight + 2, max)) + 'px';
    }, 120);
  }
  function buildNav() {
    var qs = APP.session.questions;
    APP.nav.innerHTML = '';
    APP.nav.appendChild(btn('‹', 'Previous question (Alt+←)', function () { showQuestion(APP.current - 1); }, 'tb nav'));
    APP.navChips = qs.map(function (q, i) {
      var c = btn(String(i + 1), q.id + (q.points ? ' (' + q.points + ' pts)' : ''), function () { showQuestion(i); }, 'chip');
      APP.nav.appendChild(c);
      return c;
    });
    APP.nav.appendChild(btn('›', 'Next question (Alt+→)', function () { showQuestion(APP.current + 1); }, 'tb nav'));
  }
  function paintNav() {
    if (!APP.navChips) return;
    APP.session.questions.forEach(function (q, i) {
      var c = APP.navChips[i];
      c.classList.toggle('current', i === APP.current);
      var eds = APP.editors[q.id];
      var answered = eds && Object.keys(eds).some(function (p) { return !eds[p].isBlank(); });
      if (!eds) { var saved = (APP.session.resume && APP.session.resume.answers || {})[q.id]; answered = !!(saved && Object.keys(saved).length); }
      c.classList.toggle('answered', !!answered);
    });
  }
  function showQuestion(i) {
    var qs = APP.session.questions || [];
    if (i < 0 || i >= qs.length) return;
    APP.current = i;
    var q = qs[i];
    Object.keys(APP.panes).forEach(function (k) { APP.panes[k].q.style.display = 'none'; APP.panes[k].a.style.display = 'none'; });
    if (!APP.panes[q.id]) buildQuestion(q, i);
    APP.panes[q.id].q.style.display = ''; APP.panes[q.id].a.style.display = '';
    APP.qpane.scrollTop = 0; APP.apane.scrollTop = 0;
    fitQuestionPane();
    paintNav();
    var first = APP.editors[q.id] && APP.editors[q.id][q.parts[0].id];
    if (first && !APP.done) setTimeout(function () { try { first.focus(); } catch (e) { /* ignore */ } }, 30);
    APP.dirty = true;
  }
  function partHead(part, q) {
    var head = h('div', { 'class': 'part-head' });
    var multi = !q || (q.parts || []).length > 1 || part.prompt;
    if (multi) head.appendChild(h('span', { 'class': 'part-id', text: '(' + part.id + ')' }));
    var p = h('div', { 'class': 'part-prompt' }); renderMarkdownInto(p, part.prompt || '');
    head.appendChild(p);
    if (part.points !== undefined && part.points !== null) head.appendChild(h('span', { 'class': 'pts', text: part.points + (part.points === 1 ? ' pt' : ' pts') }));
    return head;
  }
  function buildQuestion(q, idx) {
    var sess = APP.session, qd = h('div', { 'class': 'qview' }), ad = h('div', { 'class': 'aview' });
    var meta = [];
    if (sess.mode === 'sheet') meta.push('Question ' + (idx + 1) + ' of ' + sess.questions.length);
    if (q.points) meta.push(q.points + ' pts');
    if (q.source && !sess.exam) meta.push(q.source);
    if (meta.length) qd.appendChild(h('div', { 'class': 'q-meta', text: meta.join('  ·  ') }));
    if (sess.mode === 'sheet' && idx === 0 && sess.instructions) { var ins = h('div', { 'class': 'instructions' }); renderMarkdownInto(ins, sess.instructions); qd.appendChild(ins); }
    var pr = h('div', { 'class': 'prompt' }); renderMarkdownInto(pr, q.prompt || '');
    qd.appendChild(pr);
    if ((q.figures || []).length) {
      var figs = h('div', { 'class': 'figures' });
      q.figures.forEach(function (f) { figs.appendChild(figureBlock(f)); });
      qd.appendChild(figs);
    }
    var saved = (sess.resume && sess.resume.answers || {})[q.id] || {};
    APP.editors[q.id] = {};
    var parts = q.parts || [];
    if (parts.length > 1) {
      var jump = h('div', { 'class': 'part-jump' }, [h('span', { 'class': 'muted', text: 'Parts:' })]);
      parts.forEach(function (p, k) {
        jump.appendChild(btn('(' + p.id + ')', 'Go to part ' + p.id + ' (Alt+' + (k + 1) + ')', function () { focusPart(q, k); }, 'chip small'));
      });
      ad.appendChild(jump);
    }
    parts.forEach(function (part) {
      var sec = h('div', { 'class': 'part', id: 'part-' + q.id + '-' + part.id });
      sec.appendChild(partHead(part, q));
      (part.figures || []).forEach(function (f) { sec.appendChild(figureBlock(f)); });
      var ed;
      try {
        ed = window.BoardEditors.create(part, { exam: !!sess.exam, initial: saved[part.id], onChange: function () { APP.dirty = true; paintNavSoon(); } });
      } catch (e) {
        log('editor ' + part.answer_kind + ': ' + e.message + ' ' + (e.stack || ''));
        ed = window.BoardEditors.create({ id: part.id, answer_kind: 'text', config: { lines: 6 } }, { initial: saved[part.id], onChange: function () { APP.dirty = true; } });
        sec.appendChild(h('div', { 'class': 'warn', text: 'This part could not open its ' + part.answer_kind + ' editor (' + e.message + '); answer in text.' }));
      }
      APP.editors[q.id][part.id] = ed;
      sec.appendChild(ed.el);
      ad.appendChild(sec);
    });
    APP.qpane.appendChild(qd); APP.apane.appendChild(ad);
    APP.panes[q.id] = { q: qd, a: ad };
  }
  var navTimer = null;
  function paintNavSoon() { clearTimeout(navTimer); navTimer = setTimeout(paintNav, 400); }
  function focusPart(q, k) {
    var p = q.parts[k]; if (!p) return;
    var sec = document.getElementById('part-' + q.id + '-' + p.id);
    if (sec) sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
    var ed = APP.editors[q.id][p.id]; if (ed) setTimeout(function () { ed.focus(); }, 250);
  }
  function globalKeys(ev) {
    if (APP.done) return;
    if ((ev.ctrlKey || ev.metaKey) && ev.key === 'Enter') { ev.preventDefault(); confirmSubmit(); return; }
    if ((ev.ctrlKey || ev.metaKey) && (ev.key === 's' || ev.key === 'S')) { ev.preventDefault(); autosave(true); toast('Saved.'); return; }
    if (ev.altKey && APP.session.mode === 'sheet' && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) { ev.preventDefault(); showQuestion(APP.current + (ev.key === 'ArrowLeft' ? -1 : 1)); return; }
    if (ev.altKey && /^[1-9]$/.test(ev.key)) { ev.preventDefault(); focusPart(APP.session.questions[APP.current], +ev.key - 1); }
  }

  // ------------------------------------------------------------------ timer
  function seconds() { return Math.round(APP.base + (Date.now() - APP.t0) / 1000); }
  function fmt(s) { var neg = s < 0; s = Math.abs(s); var m = Math.floor(s / 60), r = s % 60, hh = Math.floor(m / 60); var str = hh ? hh + ':' + String(m % 60).padStart(2, '0') + ':' + String(r).padStart(2, '0') : m + ':' + String(r).padStart(2, '0'); return (neg ? '+' : '') + str; }
  function tick() {
    if (!APP.timerEl || APP.done) return;
    var s = seconds(), mins = APP.session.minutes;
    if (mins) {
      var left = Math.round(mins * 60) - s;
      APP.timerEl.textContent = (left < 0 ? 'over ' : '') + fmt(left < 0 ? -left : left).replace('+', '');
      APP.timerEl.className = 'timer' + (left <= 0 ? ' over' : left < 300 ? ' low' : '');
      if (left <= 0 && APP.session.exam && !APP.autoSubmitted) { APP.autoSubmitted = true; toast('Time is up — submitting.', 'error'); submit(); }
    } else APP.timerEl.textContent = fmt(s);
  }

  // ------------------------------------------------------------------ state, autosave, submit
  function collect() {
    var out = {};
    Object.keys(APP.editors).forEach(function (qid) {
      out[qid] = {};
      Object.keys(APP.editors[qid]).forEach(function (pid) {
        try { out[qid][pid] = APP.editors[qid][pid].get(); } catch (e) { log('get ' + qid + '.' + pid + ': ' + e.message); }
      });
    });
    var saved = APP.session.resume && APP.session.resume.answers || {};
    Object.keys(saved).forEach(function (qid) { if (!out[qid]) out[qid] = saved[qid]; });
    return out;
  }
  function state() { return { answers: collect(), seconds: seconds(), current: APP.current, started: APP.session.started }; }
  function autosave(force) {
    if (APP.done || APP.session.static) return;
    if (!APP.dirty && !force) return;
    APP.dirty = false;
    post('/autosave', state()).then(function (r) {
      if (r && r.ok && APP.savedEl) { var d = new Date(); APP.savedEl.textContent = 'saved ' + d.toTimeString().slice(0, 5); APP.savedEl.classList.remove('bad'); }
    }).catch(function () { APP.dirty = true; if (APP.savedEl) { APP.savedEl.textContent = 'not saved (server gone?)'; APP.savedEl.classList.add('bad'); } });
  }
  function blanks() {
    var list = [];
    (APP.session.questions || []).forEach(function (q, i) {
      (q.parts || []).forEach(function (p) {
        var ed = APP.editors[q.id] && APP.editors[q.id][p.id];
        var saved = (APP.session.resume && APP.session.resume.answers || {})[q.id];
        if (ed ? ed.isBlank() : !(saved && saved[p.id])) list.push((APP.session.mode === 'sheet' ? 'Q' + (i + 1) + ' ' : '') + '(' + p.id + ')');
      });
    });
    return list;
  }
  function confirmSubmit() {
    if (APP.done) return;
    var b = blanks();
    var body = h('div', {}, [
      h('p', { text: APP.session.mode === 'sheet' ? 'Hand in the whole exam?' : 'Hand in your answer?' }),
      b.length ? h('p', { 'class': 'warn', text: 'Still blank: ' + b.join(', ') }) : h('p', { 'class': 'ok', text: 'Every part has an answer.' }),
      h('p', { 'class': 'muted', text: 'Time: ' + fmt(seconds()) })
    ]);
    UI.modal('Submit', body, { enter: submit, buttons: [{ label: 'Keep working' }, { label: 'Submit <kbd>Enter</kbd>', primary: true, onclick: submit }] });
  }
  function overlay(title, html, cls) {
    var o = document.getElementById('overlay');
    o.innerHTML = '';
    o.className = 'show ' + (cls || '');
    o.appendChild(h('div', { 'class': 'overlay-box' }, [h('h2', { text: title }), h('div', { html: html || '' })]));
  }
  function submit() {
    if (APP.done) return;
    APP.done = true;
    overlay('Saving…', 'Exporting your drawings.');
    var answers = collect(), pngs = {}, jobs = [];
    Object.keys(APP.editors).forEach(function (qid) {
      Object.keys(APP.editors[qid]).forEach(function (pid) {
        var ed = APP.editors[qid][pid];
        if (!ed.graphical || ed.isBlank()) return;
        var fig = null;
        try { fig = ed.figure(); } catch (e) { log('figure ' + qid + '.' + pid + ': ' + e.message); }
        if (!fig) return;
        jobs.push(R.toPNG(fig, { scale: 2 }).then(function (url) { (pngs[qid] = pngs[qid] || {})[pid] = url; }).catch(function (e) { log('png ' + qid + '.' + pid + ': ' + (e && e.message)); }));
      });
    });
    var payload = function () { return { answers: answers, pngs: pngs, seconds: seconds(), started: APP.session.started }; };
    Promise.all(jobs).then(function () {
      if (APP.session.static) { overlay('Done', 'This is a read-only page.'); return; }
      return post('/submit', payload()).then(function (r) {
        if (!r || !r.ok) throw new Error((r && r.error) || 'the server did not accept the answer');
        overlay('Submitted ✓', '<p>Saved:</p><ul>' + (r.files || []).map(function (f) { return '<li><code>' + UI.esc(f) + '</code></li>'; }).join('') + '</ul><p>You can close this window. Claude has your answer.</p>', 'ok');
        document.title = 'Submitted — Logic Board';
      });
    }).catch(function (e) {
      APP.done = false;
      overlay('Could not submit', '<p>' + UI.esc(e.message) + '</p><p>Your work is still here. Try again (Ctrl+Enter); it is also autosaved.</p>', 'bad');
      setTimeout(function () { document.getElementById('overlay').className = ''; }, 5000);
    });
  }
  function pause() {
    if (APP.done) return;
    APP.done = true;
    post('/close', { reason: 'pause', state: state() }).then(function () {
      overlay('Paused', '<p>Your work is saved. Claude will resume it later with <code>--resume</code>.</p><p>You can close this window.</p>');
    }).catch(function () { overlay('Paused', 'The server is gone; your last autosave is kept.'); });
  }
  APP.submit = submit; APP.collect = collect; APP.state = state;

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
