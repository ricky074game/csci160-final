// node tools/board/simcli.js < {"netlist":{...},"inputs":[...],"outputs":[...]}  -> truth table JSON (used by board.py)
'use strict';
var S = require(require('path').join(__dirname, 'sim.js'));
var buf = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', function (d) { buf += d; });
process.stdin.on('end', function () {
  try {
    var req = JSON.parse(buf || '{}');
    var tt = S.truthTable(req.netlist || req, { inputs: req.inputs, outputs: req.outputs });
    process.stdout.write(JSON.stringify(tt));
  } catch (e) {
    process.stderr.write(String(e && e.message || e));
    process.exit(1);
  }
});
