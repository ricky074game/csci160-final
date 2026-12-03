// render.js geometry vs sim.js pins, and routing sanity, for every component type. Run: node tools/board/test/render.test.js
'use strict';
const path = require('path'), fs = require('fs');
const R = require('../render.js'), S = require('../sim.js');
let pass = 0, fail = 0;
function ok(c, msg) { if (c) pass++; else { fail++; console.log('FAIL ' + msg); } }
const comps = [
  { type: 'AND', n: 2 }, { type: 'AND', n: 4 }, { type: 'OR', n: 3 }, { type: 'NAND', n: 2 }, { type: 'NOR', n: 2 }, { type: 'XOR', n: 2 }, { type: 'XNOR', n: 3 },
  { type: 'NOT' }, { type: 'BUF' }, { type: 'TRI' }, { type: 'HA' }, { type: 'FA' }, { type: 'FA', orient: 'down' }, { type: 'HA', orient: 'down' },
  { type: 'MUX', size: 2 }, { type: 'MUX', size: 4 }, { type: 'MUX', size: 8, en: true }, { type: 'DEC', n: 2, enable: 'none' }, { type: 'DEC', n: 3, enable: 'low' },
  { type: 'ENC', n: 4 }, { type: 'ENC', n: 8 }, { type: 'ADD4' }, { type: 'DFF' }, { type: 'TFF' }, { type: 'JKFF' }, { type: 'SRLATCH' }, { type: 'DLATCH' },
  { type: 'IN', name: 'x' }, { type: 'OUT', name: 'F' }, { type: 'CONST', value: 1 }];
comps.forEach(function (c, i) {
  c.id = 'c' + i; c.x = 100; c.y = 100;
  const g = R.compGeom(c), sp = S.pins(c);
  const rn = Object.keys(g.pins).sort(), sn = sp.inputs.concat(sp.outputs).sort();
  ok(JSON.stringify(rn) === JSON.stringify(sn), c.type + JSON.stringify(c) + ' render pins ' + rn + ' vs sim ' + sn);
  rn.forEach(function (p) { const q = g.pins[p]; ok(q.x % 10 === 0 && q.y % 10 === 0, c.type + '.' + p + ' off grid ' + q.x + ',' + q.y); });
});
// every figure in figures/ and fixtures: all wires resolve and routes are orthogonal and end on the pins
const files = [];
['../../../figures', 'fixtures'].forEach(function (d) {
  const dir = path.join(__dirname, d);
  if (fs.existsSync(dir)) fs.readdirSync(dir).filter(f => f.endsWith('.json')).forEach(f => files.push(path.join(dir, f)));
});
files.forEach(function (f) {
  let spec = JSON.parse(fs.readFileSync(f, 'utf8'));
  (Array.isArray(spec) ? spec : [spec]).forEach(function (s) {
    if (s.kind !== 'circuit') return;
    const net = R.hasPositions(s) ? s : R.layoutCircuit(s);
    const paths = R.computePaths(net, {});
    paths.forEach(function (p, i) {
      ok(!!p, path.basename(f) + ' wire ' + i + ' unresolved ' + JSON.stringify(net.wires[i]));
      if (!p) return;
      for (let k = 0; k + 1 < p.pts.length; k++) {
        const a = p.pts[k], b = p.pts[k + 1];
        ok(Math.abs(a[0] - b[0]) < 0.01 || Math.abs(a[1] - b[1]) < 0.01, path.basename(f) + ' wire ' + i + ' diagonal segment');
      }
      const e = p.pts[p.pts.length - 1];
      ok(Math.abs(e[0] - p.dst.x) < 0.01 && Math.abs(e[1] - p.dst.y) < 0.01, path.basename(f) + ' wire ' + i + ' does not end on its pin');
    });
    // the drawn circuit simulates without errors
    const tt = S.truthTable(s);
    ok(tt && tt.rows, path.basename(f) + ' truth table');
  });
});
console.log(fail ? 'FAILED ' + fail + ' (' + pass + ' passed)' : 'OK (' + pass + ' passed, ' + files.length + ' figure files)');
process.exit(fail ? 1 : 0);
