#!/usr/bin/env python3
"""Logic Board launcher: a tiny local HTTP server + a window for the board web app (tools/board/).

  board.py answer  (--question FILE#ID | ID | --gen GEN_ID | --json FILE) [--out F] [--minutes N] [--exam] [--fresh] [--resume F]
  board.py sheet   MOCK.json|MOCK_ID [--out F] [--resume F] [--minutes N] [--exam] [--fresh]
  board.py view    FIGURE.json|QUESTION.json|ID [--answer] [--title T]
  board.py snap    FIGURE.json|QUESTION.json|ID OUT.png [--answer] [--scale S]
  board.py draw    [--kind circuit|kmap|truthtable|timing|statediagram|statetable|bits|text] [--out F] [--vars x,y,z]

answer / sheet / draw BLOCK until the student presses Submit (Ctrl+Enter), then print a plain-text summary of
every part plus the PNG paths and exit 0. Closing the window without submitting prints
"PAUSED - resume with --resume <file>" and exits 3 (the work is autosaved). Errors exit 2.
The first stdout line is always "BOARD URL: http://127.0.0.1:<port>/" (view: the file it opened).

Window: QtWebEngine (tools/board_window.py run by .venv's python) if PyQt6-WebEngine is installed there,
else the default web browser. snap renders offscreen with QtWebEngine, falling back to headless Firefox.
Python 3.8+ standard library only.
"""

import argparse
import base64
import datetime as _dt
import glob
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
BOARD = TOOLS / "board"
ANSWERS = Path(os.environ["BOARD_ANSWERS_DIR"]).resolve() if os.environ.get("BOARD_ANSWERS_DIR") else ROOT / "answers"  # override: tests
AUTOSAVE_DIR = ANSWERS / "autosave"
SCRIPTS = ["sim.js", "render.js", "editors.js", "circuit_editor.js", "board.js"]
GRAPHICAL = {"circuit", "kmap", "timing", "statediagram", "truthtable"}
EXIT_OK, EXIT_ERROR, EXIT_PAUSED = 0, 2, 3
SECRET_KEYS = ("answer", "check", "rubric", "solution", "explanation")
REPO_DIRS = ("material", "figures", "answers", "notes")
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8", ".json": "application/json", ".png": "image/png",
                 ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml", ".gif": "image/gif",
                 ".woff2": "font/woff2", ".ico": "image/x-icon"}


class BoardError(Exception):
    pass


def now_iso():
    return _dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def safe_id(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(s)).strip("_") or "board"


def rel(p):
    try:
        return str(Path(p).resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


# ------------------------------------------------------------------ question lookup

def _question_files():
    return sorted(glob.glob(str(ROOT / "bank" / "*.json"))) + sorted(glob.glob(str(ROOT / "mocks" / "*.json")))


def find_in_file(path, qid):
    data = read_json(path)
    if isinstance(data, dict) and data.get("id") == qid and "questions" not in data:
        return data
    for q in (data.get("questions", []) if isinstance(data, dict) else data if isinstance(data, list) else []):
        if isinstance(q, dict) and q.get("id") == qid:
            return q
    return None


def find_question(ref):
    """bank/kmaps.json#kmaps-001 | kmaps-001 | path/to/question.json"""
    if "#" in ref:
        path, qid = ref.split("#", 1)
        p = Path(path) if Path(path).is_absolute() else (ROOT / path if (ROOT / path).exists() else Path(path))
        if not p.exists():
            raise BoardError("no such file: %s" % path)
        q = find_in_file(p, qid)
        if not q:
            raise BoardError("question %s not found in %s" % (qid, path))
        return q
    p = Path(ref)
    if p.suffix == ".json" and (p.exists() or (ROOT / ref).exists()):
        data = read_json(p if p.exists() else ROOT / ref)
        if isinstance(data, dict) and "questions" in data and data.get("questions"):
            return data["questions"][0]
        return data
    for f in _question_files():
        try:
            q = find_in_file(f, ref)
        except (OSError, ValueError):
            continue
        if q:
            return q
    raise BoardError("question %s not found in bank/*.json or mocks/*.json" % ref)


def find_mock(ref):
    p = Path(ref)
    for cand in (p, ROOT / ref, ROOT / "mocks" / ref, ROOT / "mocks" / (ref + ".json")):
        if cand.exists() and cand.is_file():
            return read_json(cand), cand
    raise BoardError("mock not found: %s" % ref)


def gen_question(gen_id):
    m = re.match(r"^gen:([^:]+)(?::(\d+))?$", gen_id.strip())
    if not m:
        raise BoardError("bad generated id %r (expected gen:<kind>:<seed>)" % gen_id)
    kind, seed = m.group(1), m.group(2)
    seed = int(seed) if seed else random.randint(1, 99999)
    sys.path.insert(0, str(TOOLS))
    tried = []
    for modname in ("numsys", "boolalg", "circuits", "seqlogic"):
        try:
            mod = __import__(modname)
        except Exception as e:  # noqa: BLE001 - any import failure means "engine not available"
            tried.append("%s (%s)" % (modname, e.__class__.__name__))
            continue
        kinds = getattr(mod, "GEN_KINDS", ())
        if kind in kinds and hasattr(mod, "generate"):
            q = mod.generate(kind, seed)
            if isinstance(q, dict):
                q.setdefault("id", "gen:%s:%s" % (kind, seed))
                return q
    raise BoardError("no engine can generate kind %r (looked in numsys, boolalg, circuits, seqlogic%s)"
                     % (kind, "; unavailable: " + ", ".join(tried) if tried else ""))


def normalize_question(q):
    q = json.loads(json.dumps(q))
    if not q.get("parts"):
        q["parts"] = [{"id": "a", "prompt": "", "points": q.get("points"), "answer_kind": "text",
                       "config": {"lines": 6}}]
    for i, p in enumerate(q["parts"]):
        p.setdefault("id", chr(ord("a") + i))
        p.setdefault("answer_kind", "text")
        p.setdefault("config", {})
    return q


def strip_secrets(q):
    q = json.loads(json.dumps(q))
    for k in SECRET_KEYS:
        q.pop(k, None)
    for p in q.get("parts", []):
        for k in SECRET_KEYS:
            p.pop(k, None)
    return q


# ------------------------------------------------------------------ server

class Board:
    """State shared between the HTTP handler threads and the main thread."""

    def __init__(self, session, out_path=None, autosave_path=None, snap_out=None):
        self.session = session
        self.out_path = Path(out_path) if out_path else None
        self.autosave_path = Path(autosave_path) if autosave_path else None
        self.snap_out = Path(snap_out) if snap_out else None
        self.submitted = threading.Event()
        self.closed = threading.Event()
        self.snapped = threading.Event()
        self.result = None
        self.written = []
        self.last_seen = 0.0
        self.closing_at = None  # page unload beacon (a reload re-connects within a few seconds)
        self.lock = threading.Lock()
        self.httpd = None
        self.client_errors = []
        self.latest = None  # last state the page sent (autosave / close)

    def live_session(self):
        """The session, with the latest saved state as 'resume' so a page reload continues where it was."""
        with self.lock:
            st = self.latest
        if not st:
            return self.session
        sess = {k: v for k, v in self.session.items() if not k.startswith("_")}
        sess["resume"] = {"answers": st.get("answers") or {}, "seconds": st.get("seconds") or 0,
                          "current": st.get("current") or 0, "started": st.get("started") or self.session.get("started")}
        return sess

    # -- endpoints
    def autosave(self, data):
        with self.lock:
            self.latest = data
        if not self.autosave_path:
            return {"ok": True, "skipped": True}
        data = dict(data)
        data["saved"] = now_iso()
        data["id"] = self.session.get("id")
        data["mode"] = self.session.get("mode")
        with self.lock:
            write_json(self.autosave_path, data)
        return {"ok": True, "file": rel(self.autosave_path)}

    def submit(self, data):
        with self.lock:
            if self.result is not None:
                return {"ok": True, "files": self.written, "again": True}
            files = save_submission(self.session, data, self.out_path)
            self.result = data
            self.written = files
            if self.autosave_path and self.autosave_path.exists():
                try:
                    self.autosave_path.unlink()
                except OSError:
                    pass
        self.submitted.set()
        return {"ok": True, "files": files}

    def snapdata(self, data):
        png = data.get("png", "")
        if self.snap_out and png.startswith("data:image/png;base64,"):
            self.snap_out.parent.mkdir(parents=True, exist_ok=True)
            self.snap_out.write_bytes(base64.b64decode(png.split(",", 1)[1]))
            self.snapped.set()
            return {"ok": True}
        return {"ok": False, "error": "no png"}


def make_handler(board):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quiet
            pass

        def _send(self, code, body, ctype="application/json", extra=None):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            elif isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            board.last_seen = time.time()
            path = self.path.split("?", 1)[0].split("#", 1)[0]
            if path == "/session":
                return self._send(200, board.live_session())
            if path in ("/", "/index.html"):
                return self._file(BOARD / "index.html")
            if path.startswith("/repo/"):
                relp = path[len("/repo/"):]
                if relp.split("/", 1)[0] not in REPO_DIRS:
                    return self._send(403, {"error": "forbidden"})
                return self._file(ROOT / relp, base=ROOT)
            return self._file(BOARD / path.lstrip("/"))

        def _file(self, p, base=BOARD):
            try:
                p = Path(p).resolve()
                p.relative_to(Path(base).resolve())
            except (ValueError, OSError):
                return self._send(403, {"error": "forbidden"})
            if not p.is_file():
                return self._send(404, {"error": "not found"})
            ctype = CONTENT_TYPES.get(p.suffix.lower(), "application/octet-stream")
            return self._send(200, p.read_bytes(), ctype)

        def do_POST(self):
            board.last_seen = time.time()
            path = self.path.split("?", 1)[0]
            try:
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                data = json.loads(raw.decode("utf-8")) if raw else {}
            except (ValueError, UnicodeDecodeError):
                return self._send(400, {"ok": False, "error": "bad json"})
            try:
                if path == "/autosave":
                    return self._send(200, board.autosave(data))
                if path == "/submit":
                    return self._send(200, board.submit(data))
                if path == "/close":
                    if data.get("state"):
                        board.autosave(data["state"])
                    if data.get("reason") == "unload":
                        board.closing_at = time.time()
                    else:
                        board.closed.set()
                    return self._send(200, {"ok": True})
                if path == "/heartbeat":
                    return self._send(200, {"ok": True, "submitted": board.submitted.is_set()})
                if path == "/snapdata":
                    return self._send(200, board.snapdata(data))
                if path == "/log":
                    board.client_errors.append(str(data.get("msg", ""))[:2000])
                    if os.environ.get("BOARD_DEBUG"):
                        sys.stderr.write("[board page] %s\n" % data.get("msg"))
                    return self._send(200, {"ok": True})
            except Exception as e:  # noqa: BLE001 - report to the page, keep serving
                return self._send(500, {"ok": False, "error": "%s: %s" % (e.__class__.__name__, e)})
            return self._send(404, {"ok": False, "error": "unknown endpoint"})

    return Handler


class QuietServer(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionError, BrokenPipeError, TimeoutError)):
            return  # the page/window went away mid-request: not an error
        super().handle_error(request, client_address)


def start_server(board):
    httpd = QuietServer(("127.0.0.1", 0), make_handler(board))
    httpd.daemon_threads = True
    board.httpd = httpd
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return "http://127.0.0.1:%d/" % httpd.server_address[1]


# ------------------------------------------------------------------ saving

def save_submission(session, data, out_path):
    """data = {"answers": {qid: {part: answer}}, "pngs": {qid: {part: dataURL}}, "seconds": N, "started": iso}"""
    ANSWERS.mkdir(parents=True, exist_ok=True)
    answers = data.get("answers") or {}
    pngs = data.get("pngs") or {}
    started = data.get("started") or session.get("started") or now_iso()
    submitted = now_iso()
    seconds = int(data.get("seconds") or 0)
    exam = bool(session.get("exam"))
    written = []
    per_q = {}
    mode = session.get("mode")
    # with --out, every file goes next to it (same stem); without, into answers/
    out_p = Path(out_path) if out_path else None
    if out_p:
        out_p.parent.mkdir(parents=True, exist_ok=True)
    single = mode != "sheet" and len(session.get("questions", [])) == 1

    def png_file(qid, pid):
        if not out_p:
            return ANSWERS / ("%s-%s.png" % (safe_id(qid), safe_id(pid)))
        if single:
            return out_p.with_name("%s-%s.png" % (out_p.stem, safe_id(pid)))
        return out_p.with_name("%s-%s-%s.png" % (out_p.stem, safe_id(qid), safe_id(pid)))

    for q in session.get("questions", []):
        qid = q["id"]
        parts = answers.get(qid) or {}
        png_paths = {}
        for pid, url in (pngs.get(qid) or {}).items():
            if isinstance(url, str) and url.startswith("data:image/png;base64,"):
                fn = png_file(qid, pid)
                fn.write_bytes(base64.b64decode(url.split(",", 1)[1]))
                png_paths[pid] = rel(fn)
                written.append(rel(fn))
                if isinstance(parts.get(pid), dict):
                    parts[pid]["png"] = rel(fn)
        rec = {"id": qid, "started": started, "submitted": submitted, "seconds": seconds, "exam_mode": exam,
               "parts": parts, "pngs": png_paths}
        per_q[qid] = rec
    if mode == "sheet":
        out = Path(out_path) if out_path else ANSWERS / ("%s-%s.json" % (safe_id(session["id"]),
                                                                         _dt.datetime.now().strftime("%Y%m%d-%H%M")))
        sheet = {"id": session["id"], "kind": "sheet", "title": session.get("title"), "started": started,
                 "submitted": submitted, "seconds": seconds, "exam_mode": exam,
                 "questions": {k: {"parts": v["parts"], "pngs": v["pngs"]} for k, v in per_q.items()}}
        write_json(out, sheet)
        written.insert(0, rel(out))
        for qid, rec in per_q.items():
            fn = out.with_name("%s-%s.json" % (out.stem, safe_id(qid))) if out_p else ANSWERS / ("%s.json" % safe_id(qid))
            write_json(fn, rec)
            written.append(rel(fn))
    else:
        for qid, rec in per_q.items():
            out = Path(out_path) if (out_path and len(per_q) == 1) else ANSWERS / ("%s.json" % safe_id(qid))
            write_json(out, rec)
            written.insert(0, rel(out))
    session["_saved"] = per_q
    return written


# ------------------------------------------------------------------ text summary

def _fmt_seconds(s):
    s = int(s or 0)
    return "%dm %02ds" % (s // 60, s % 60) if s < 3600 else "%dh %02dm" % (s // 3600, (s % 3600) // 60)


def _table(header, rows, split=None):
    cols = [header] + rows
    widths = [max(len(str(r[i])) if i < len(r) else 0 for r in cols) for i in range(len(header))]
    out = []
    for k, r in enumerate(cols):
        cells = [str(r[i]).rjust(widths[i]) if i < len(r) else " " * widths[i] for i in range(len(header))]
        if split is not None and 0 < split < len(cells):
            line = " ".join(cells[:split]) + " | " + " ".join(cells[split:])
        else:
            line = " ".join(cells)
        out.append(line)
        if k == 0:
            out.append("-" * len(line))
    return out


def node_bin():
    n = shutil.which("node")
    if n:
        return n
    cands = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/*/bin/node")))
    return cands[-1] if cands else None


def circuit_truth_table(netlist, inputs=None, outputs=None):
    """Simulated truth table: tools/circuits.py if present, else node + sim.js. Returns (dict or None, note)."""
    if (TOOLS / "circuits.py").exists():
        try:
            sys.path.insert(0, str(TOOLS))
            import circuits  # noqa: E402 - optional engine written by another module owner
            try:
                tt = circuits.truth_table(netlist, inputs=inputs or None, outputs=outputs or None)
            except TypeError:
                tt = circuits.truth_table(netlist)
            if isinstance(tt, dict) and "rows" in tt and "inputs" in tt:
                return tt, "circuits.py"
        except Exception as e:  # noqa: BLE001 - CircuitError etc: fall through to sim.js / report
            note = "circuits.py: %s" % (getattr(e, "args", [e])[0] if getattr(e, "args", None) else e)
            if "flip-flop" in str(note) or "latch" in str(note):
                return None, note
    node = node_bin()
    if node:
        try:
            p = subprocess.run([node, str(BOARD / "simcli.js")], input=json.dumps(
                {"netlist": netlist, "inputs": inputs or [], "outputs": outputs or []}),
                capture_output=True, text=True, timeout=20)
            if p.returncode == 0:
                return json.loads(p.stdout), "sim.js"
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    return None, "no simulator available"


def py_pins(c):
    """(inputs, outputs) pin names of a component - mirrors LogicSim.pins in board/sim.js."""
    t = str(c.get("type", "")).upper()

    def num(v, d):
        try:
            return int(v)
        except (TypeError, ValueError):
            return d
    if t in ("AND", "OR", "NAND", "NOR", "XOR", "XNOR"):
        return ["in%d" % i for i in range(max(1, min(8, num(c.get("n"), 2))))], ["out"]
    if t in ("IN", "CONST"):
        return [], ["out"]
    if t == "OUT":
        return ["in"], []
    if t in ("NOT", "BUF"):
        return ["in"], ["out"]
    if t == "TRI":
        return ["in", "en"], ["out"]
    if t == "HA":
        return ["a", "b"], ["s", "c"]
    if t == "FA":
        return ["a", "b", "cin"], ["s", "cout"]
    if t == "MUX":
        size = num(c.get("size"), 4)
        k = max(1, (size - 1).bit_length())
        return ["i%d" % i for i in range(size)] + ["s%d" % i for i in range(k)] + ["en"], ["y"]
    if t == "DEC":
        n = num(c.get("n"), 2)
        return ["a%d" % i for i in range(n)] + ["en"], ["d%d" % i for i in range(1 << n)]
    if t == "ENC":
        n = 8 if num(c.get("n"), 4) == 8 else 4
        return ["d%d" % i for i in range(n)], (["x", "y", "z", "v"] if n == 8 else ["x", "y", "v"])
    if t == "ADD4":
        return ["a0", "a1", "a2", "a3", "b0", "b1", "b2", "b3", "cin"], ["s0", "s1", "s2", "s3", "cout"]
    if t in ("DFF", "TFF", "JKFF", "SRLATCH", "DLATCH"):
        ins = {"DFF": ["d", "clk"], "TFF": ["t", "clk"], "JKFF": ["j", "k", "clk"], "SRLATCH": ["s", "r"],
               "DLATCH": ["d", "en"]}[t]
        return ins, ["q", "qn"]
    return [], []


def _driver_names(netlist):
    comps = {c.get("id"): c for c in netlist.get("components", [])}

    def comp_name(cid):
        c = comps.get(cid, {})
        return c.get("name") or cid

    def split(ref, prefer_out):
        cid, _, pin = str(ref).rpartition(".")
        if not cid:
            cid, pin = str(ref), None
        c = comps.get(cid)
        if not c:
            return None
        ins, outs = py_pins(c)
        if pin is None:
            pin = (outs or ins or [None])[0] if prefer_out else (ins or outs or [None])[0]
        return cid, pin, ("out" if pin in outs else "in")

    drv = {}  # input pin key -> (driver id, driver pin, label or None)
    for w in netlist.get("wires", []):
        a, b = split(w.get("from"), True), split(w.get("to"), False)
        if not a or not b:
            continue
        if a[2] == "in" and b[2] == "out":
            a, b = b, a
        if a[2] != "out" or b[2] != "in":
            continue
        sid, spin = a[0], a[1]
        t = str(comps[sid].get("type", "")).upper()
        if t == "IN":
            label = comp_name(sid)
        elif t == "CONST":
            label = str(comps[sid].get("value", 0))
        elif t == "NOT":
            label = None
        else:
            label = sid if spin == "out" else "%s.%s" % (sid, spin)
        drv["%s.%s" % (b[0], b[1])] = (sid, spin, label)

    def label_of(sid, spin, label):
        if label is not None:
            return label
        src = drv.get("%s.in" % sid)  # NOT of a primary input reads as y'
        if src and str(comps.get(src[0], {}).get("type", "")).upper() == "IN":
            return comp_name(src[0]) + "'"
        return sid

    return comps, drv, label_of


def summarize_circuit(netlist, config):
    lines = []
    comps, drv, label_of = _driver_names(netlist)
    sinks = {}
    for dst, (sid, spin, label) in drv.items():
        sinks.setdefault((sid, spin), []).append(dst)
    ins = list(dict.fromkeys(c.get("name") or c["id"] for c in netlist.get("components", [])
                             if str(c.get("type")).upper() == "IN"))  # repeated IN names = one signal
    outs = [c.get("name") or c["id"] for c in netlist.get("components", []) if str(c.get("type")).upper() == "OUT"]
    lines.append("inputs: %s   outputs: %s" % (", ".join(ins) or "-", ", ".join(outs) or "-"))
    counts = {}
    for c in netlist.get("components", []):
        t = str(c.get("type", "")).upper()
        if t in ("IN", "OUT"):
            continue
        counts[t] = counts.get(t, 0) + 1
        cid = c["id"]
        pin_keys = sorted({k for k in drv if k.startswith(cid + ".")} |
                          ({"%s.in%d" % (cid, i) for i in range(int(c.get("n", 2) or 2))}
                           if t in ("AND", "OR", "NAND", "NOR", "XOR", "XNOR") else set()) |
                          ({"%s.in" % cid} if t in ("NOT", "BUF") else set()),
                          key=lambda k: (re.sub(r"\d+$", "", k), int(re.search(r"(\d*)$", k).group(1) or 0)))
        args = []
        for k in pin_keys:
            if k not in drv:
                args.append("?")
                continue
            sid, spin, label = drv[k]
            a = label_of(sid, spin, label)
            pin = k.split(".", 1)[1]
            inv = c.get("invert") or c.get("neg") or []
            if pin.startswith("in") and pin[2:].isdigit() and int(pin[2:]) in [int(i) for i in inv]:
                a = (("(%s)" % a) if re.search(r"[^\w′']", a) else a) + "′"  # input bubble
            args.append(a if t in ("AND", "OR", "NAND", "NOR", "XOR", "XNOR", "NOT", "BUF") else "%s=%s" % (pin, a))
        extra = []
        if t in ("AND", "OR", "NAND", "NOR", "XOR", "XNOR") and c.get("n", 2) not in (2, "2", None):
            extra.append("%s-input" % c.get("n"))
        if c.get("label"):
            extra.append("label %s" % c["label"])
        if c.get("invert") or c.get("neg"):
            extra.append("bubble on input %s" % ", ".join(str(i) for i in (c.get("invert") or c.get("neg"))))
        targets = []
        for (sid, spin), dsts in sinks.items():
            if sid == cid:
                for d in dsts:
                    did = d.split(".", 1)[0]
                    dc = comps.get(did, {})
                    targets.append((dc.get("name") or did) if str(dc.get("type", "")).upper() == "OUT" else d)
        head = ("%s CONST %s" % (cid, c.get("value", 1))) if t == "CONST" else "%s %s(%s)" % (cid, t, ", ".join(args))
        lines.append("  " + head + (" -> " + ", ".join(sorted(targets)) if targets else " -> (unused)")
                     + ("   [" + "; ".join(extra) + "]" if extra else ""))
    if counts:
        lines.append("gate count: " + ", ".join("%s x%d" % (k, v) for k, v in sorted(counts.items())))
    for c in netlist.get("components", []):
        if str(c.get("type")).upper() == "OUT":
            key = "%s.in" % c["id"]
            if key not in drv:
                lines.append("  !! output %s is not connected" % (c.get("name") or c["id"]))
    cfg_in = config.get("inputs") or None
    cfg_out = config.get("outputs") or None
    if ins and outs:
        use_in = cfg_in if cfg_in and set(cfg_in) == set(ins) else None
        tt, src = circuit_truth_table(netlist, use_in, cfg_out if cfg_out and set(cfg_out) <= set(outs) else None)
        if tt and tt.get("rows") is not None:
            n = len(tt["inputs"])
            rows = []
            for m, r in enumerate(tt["rows"]):
                bits = [str((m >> (n - 1 - i)) & 1) for i in range(n)]
                rows.append(bits + [str(v) for v in r])
            lines.append("simulated truth table (%s):" % src)
            lines += ["  " + l for l in _table(list(tt["inputs"]) + list(tt["outputs"]), rows, split=n)]
            errs = tt.get("errors") or []
            for e in errs[:6]:
                lines.append("  !! " + (e.get("msg") if isinstance(e, dict) else str(e)))
            if tt.get("conflicts"):
                lines.append("  !! bus conflict in rows %s" % tt["conflicts"])
        else:
            lines.append("(truth table not simulated: %s)" % src)
    if netlist.get("notes"):
        lines.append("labels: " + ", ".join(str(n.get("text")) for n in netlist["notes"]))
    if netlist.get("ink"):
        lines.append("(+ %d pen strokes - see the PNG)" % len(netlist["ink"]))
    return lines


def summarize_part(part, ans):
    kind = part.get("answer_kind", "text")
    cfg = part.get("config") or {}
    if ans is None:
        return ["(no answer)"]
    if not isinstance(ans, dict):  # tolerate bare values (old files, hand-made answers)
        ans = {"choice": ans} if kind == "choice" else {"text": ans} if kind in ("text", "expr", "number") else {"value": ans}
    out = []
    if kind in ("text", "expr", "number"):
        t = ans.get("text", "")
        if not str(t).strip():
            return ["(blank)"]
        label = cfg.get("label")
        txt = str(t).replace("′", "'")
        if "\n" in txt:
            out.append((label + "\n" if label else "") + "\n".join("    " + l for l in txt.split("\n")))
        else:
            out.append(((label + " ") if label else "") + txt)
    elif kind == "choice":
        out.append("choice: %s" % (ans.get("choice") or "(none)"))
    elif kind == "bits":
        regs = cfg.get("registers") or []
        for i, bits in enumerate(ans.get("registers") or []):
            lab = regs[i].get("label") if i < len(regs) and isinstance(regs[i], dict) else None
            out.append("%s%s" % ((lab + " = ") if lab else "", bits.replace(" ", "_") or "(blank)"))
    elif kind == "truthtable":
        ins, outs = ans.get("inputs") or [], ans.get("outputs") or []
        rows = []
        for m, r in enumerate(ans.get("rows") or []):
            bits = [str((m >> (len(ins) - 1 - i)) & 1) for i in range(len(ins))]
            rows.append(bits + [v if v not in ("", None) else "." for v in r])
        out += _table(ins + outs, rows, split=len(ins))
    elif kind == "kmap":
        cells = ans.get("cells") or {}
        ones = sorted(int(k) for k, v in cells.items() if str(v) == "1")
        xs = sorted(int(k) for k, v in cells.items() if str(v).upper() == "X")
        zeros = sorted(int(k) for k, v in cells.items() if str(v) == "0")
        out.append("vars: %s" % ",".join(ans.get("vars") or cfg.get("vars") or []))
        out.append("1s: m(%s)%s%s" % (", ".join(map(str, ones)),
                                       ("   X: d(%s)" % ", ".join(map(str, xs))) if xs else "",
                                       ("   0s written: %s" % ", ".join(map(str, zeros))) if zeros else ""))
        groups = ans.get("groups") or []
        out.append("groups: " + ("  ".join("(%s)" % ",".join(map(str, sorted(g))) for g in groups) if groups else "none"))
        if cfg.get("expr", True) or ans.get("expr"):
            out.append("expr: %s" % (str(ans.get("expr") or "(blank)").replace("′", "'")))
    elif kind == "circuit":
        out += summarize_circuit(ans, cfg)
    elif kind == "timing":
        sigs = ans.get("signals") or []
        w = max([len(s.get("name", "")) for s in sigs] + [1])
        labels = cfg.get("labels")
        if labels:
            out.append("%s   %s" % (" " * w, " ".join(str(l) for l in labels)))
        for s in sigs:
            wave = s.get("wave", "")
            if labels:
                lw = max(len(str(l)) for l in labels)
                wave_s = " ".join(ch.center(lw) for ch in wave)
            else:
                wave_s = wave
            out.append("%s : %s%s" % (s.get("name", "").ljust(w), wave_s, "   (given)" if s.get("given") else ""))
        if any("?" in (s.get("wave") or "") for s in sigs if not s.get("given")):
            out.append("('?' = slot left blank)")
    elif kind == "statediagram":
        st = [s.get("id") if isinstance(s, dict) else s for s in ans.get("states") or []]
        out.append("states: %s%s" % (", ".join(map(str, st)), ("   initial: %s" % ans["initial"]) if ans.get("initial") else ""))
        for t in ans.get("transitions") or []:
            out.append("  %s -> %s  [%s]" % (t.get("from"), t.get("to"), t.get("label", "")))
    elif kind == "statetable":
        out += _table(ans.get("header") or [], ans.get("rows") or [])
    else:
        out.append(json.dumps(ans, ensure_ascii=False)[:2000])
    if isinstance(ans, dict) and ans.get("ink") and kind != "circuit":
        out.append("(+ %d pen strokes - see the PNG)" % len(ans["ink"]))
    return out


def print_summary(session, board):
    saved = session.get("_saved") or {}
    res = board.result or {}
    seconds = res.get("seconds", 0)
    mode_s = "exam mode" if session.get("exam") else "practice mode"
    title = session.get("id")
    print("SUBMITTED %s - %s (%s)" % (title, _fmt_seconds(seconds), mode_s))
    print("saved: " + ", ".join(f for f in board.written if f.endswith(".json")))
    for q in session.get("questions", []):
        rec = saved.get(q["id"], {})
        if len(session.get("questions", [])) > 1:
            print("\n======== %s (%s pts) ========" % (q["id"], q.get("points", "?")))
        for p in q.get("parts", []):
            pid = p["id"]
            prompt = re.sub(r"\s+", " ", str(p.get("prompt") or "")).strip()
            print("\n(%s) [%s%s] %s" % (pid, p.get("answer_kind"), (", %s pts" % p["points"]) if p.get("points") is not None else "",
                                       (prompt[:160] + ("..." if len(prompt) > 160 else ""))))
            for line in summarize_part(p, (rec.get("parts") or {}).get(pid)):
                for sub in str(line).split("\n"):
                    print("    " + sub)
            png = (rec.get("pngs") or {}).get(pid)
            if png:
                print("    png: %s" % png)
    sys.stdout.flush()


# ------------------------------------------------------------------ windows

def venv_python():
    for cand in (ROOT / ".venv" / "bin" / "python", ROOT / ".venv" / "Scripts" / "python.exe"):
        if cand.exists():
            return str(cand)
    return None


_QT_OK = {}


def qt_python():
    """.venv python if it can import PyQt6.QtWebEngineWidgets (checked once)."""
    py = venv_python()
    if not py or os.environ.get("BOARD_NO_QT"):
        return None
    if py not in _QT_OK:
        try:
            r = subprocess.run([py, "-c", "import PyQt6.QtWebEngineWidgets"], capture_output=True, timeout=60)
            _QT_OK[py] = r.returncode == 0
        except (OSError, subprocess.SubprocessError):
            _QT_OK[py] = False
    return py if _QT_OK[py] else None


def open_window(url, title, detach=False):
    """Open the board. Returns a Popen for the Qt window (so we notice it closing) or None (web browser)."""
    if os.environ.get("BOARD_NO_WINDOW"):
        return None
    py = qt_python()
    if py:
        try:
            kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
            if detach:
                kw["start_new_session"] = True
            return subprocess.Popen([py, str(TOOLS / "board_window.py"), url, "--title", title], **kw)
        except OSError:
            pass
    try:
        webbrowser.open(url)
    except Exception:  # noqa: BLE001
        pass
    return None


def wait_for_board(board, proc, poll=0.25):
    """Block until submit / page close / Qt window exit / lost heartbeat. Returns 'submitted' or 'paused'."""
    hb_timeout = float(os.environ.get("BOARD_HEARTBEAT_TIMEOUT", "75"))
    try:
        while True:
            if board.submitted.is_set():
                return "submitted"
            if board.closed.is_set():
                time.sleep(0.5)  # a submit may race the close beacon
                return "submitted" if board.submitted.is_set() else "paused"
            if board.closing_at and time.time() - board.closing_at > 4:
                if board.last_seen > board.closing_at + 0.05:
                    board.closing_at = None  # the page was reloaded and came back
                else:
                    return "submitted" if board.submitted.is_set() else "paused"
            if proc is not None and proc.poll() is not None:
                time.sleep(0.6)
                return "submitted" if board.submitted.is_set() else "paused"
            if proc is None and board.last_seen and time.time() - board.last_seen > hb_timeout:
                return "submitted" if board.submitted.is_set() else "paused"
            time.sleep(poll)
    except KeyboardInterrupt:
        return "submitted" if board.submitted.is_set() else "paused"


def close_window(proc):
    if proc is None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except (OSError, subprocess.SubprocessError):
        try:
            proc.kill()
        except OSError:
            pass


# ------------------------------------------------------------------ static pages (view)

def static_page(session):
    """One self-contained HTML file (CSS + JS + session inlined) - used by `view` (no server needed)."""
    html = (BOARD / "index.html").read_text(encoding="utf-8")
    css = (BOARD / "board.css").read_text(encoding="utf-8")
    html = re.sub(r'<link[^>]+href="board\.css"[^>]*>', lambda m: "<style>\n" + css + "\n</style>", html)
    for name in SCRIPTS:
        js = (BOARD / name).read_text(encoding="utf-8").replace("</script", "<\\/script")
        html = html.replace('<script src="%s"></script>' % name, "<script>\n" + js + "\n</script>")
    sess = json.dumps(session, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace("<!--SESSION-->", "<script>window.BOARD_SESSION = " + sess + ";</script>")
    return html


# ------------------------------------------------------------------ figures for view/snap

def load_figures(ref, with_answers=False):
    """FIGURE.json | [FIGURE,...] | question JSON | ID -> (figures list, question or None, title)."""
    data = None
    p = Path(ref)
    if p.exists() or (ROOT / ref).exists():
        path = p if p.exists() else ROOT / ref
        if "#" not in ref:
            data = read_json(path)
    if data is None:
        data = find_question(ref)
    if isinstance(data, list):
        return data, None, ref
    if isinstance(data, dict) and data.get("kind") and data.get("kind") != "question":
        return [data], None, data.get("caption") or Path(ref).stem
    if isinstance(data, dict) and "questions" in data:
        data = data["questions"][0]
    q = normalize_question(data)
    figs = list(q.get("figures") or [])
    if with_answers:
        for part in q.get("parts", []):
            f = answer_figure(part)
            if f:
                figs.append(f)
    return figs, q, q.get("id", "")


def answer_figure(part):
    """The model answer of a graphical part as a FIGURE spec (or None)."""
    kind, ans, cfg = part.get("answer_kind"), part.get("answer"), part.get("config") or {}
    if not isinstance(ans, dict):
        return None
    cap = "(%s) model answer" % part.get("id")
    if kind == "circuit" and ans.get("components"):
        f = dict(ans, kind="circuit")
    elif kind == "kmap":
        f = {"kind": "kmap", "vars": ans.get("vars") or cfg.get("vars"), "cells": ans.get("cells") or cfg.get("cells") or {},
             "groups": ans.get("groups") or []}
        if ans.get("expr"):
            cap += ":  " + str(ans["expr"]).replace("'", "′")
    elif kind == "truthtable":
        f = {"kind": "truthtable", "inputs": ans.get("inputs") or cfg.get("inputs"), "outputs": ans.get("outputs") or cfg.get("outputs"),
             "rows": ans.get("rows")}
    elif kind == "timing":
        f = {"kind": "timing", "signals": ans.get("signals"), "labels": cfg.get("labels")}
    elif kind == "statediagram":
        f = dict(ans, kind="statediagram")
    else:
        return None
    f["caption"] = cap
    return f


# ------------------------------------------------------------------ commands

def session_base(mode, title, exam=False, minutes=None):
    return {"mode": mode, "title": title, "exam": bool(exam), "minutes": minutes, "started": now_iso(), "version": 1}


def load_resume(path):
    d = read_json(path)
    if "answers" in d:
        return {"answers": d.get("answers") or {}, "seconds": d.get("seconds", 0), "current": d.get("current", 0),
                "started": d.get("started")}
    if "questions" in d and isinstance(d["questions"], dict):  # a submitted sheet file
        return {"answers": {k: v.get("parts", {}) for k, v in d["questions"].items()}, "seconds": d.get("seconds", 0),
                "current": 0, "started": d.get("started")}
    if "parts" in d:  # a submitted single-question file
        return {"answers": {d.get("id"): d.get("parts", {})}, "seconds": d.get("seconds", 0), "current": 0,
                "started": d.get("started")}
    raise BoardError("cannot resume from %s" % path)


def run_blocking(session, out, autosave_path, title):
    board = Board(session, out, autosave_path)
    url = start_server(board)
    print("BOARD URL: %s" % url)
    sys.stdout.flush()
    proc = open_window(url, title)
    status = wait_for_board(board, proc)
    if status == "submitted":
        time.sleep(0.2)
        close_window(proc)
        print_summary(session, board)
        board.httpd.shutdown()
        return EXIT_OK
    close_window(proc)
    board.httpd.shutdown()
    where = rel(autosave_path) if autosave_path and Path(autosave_path).exists() else None
    if where:
        print("PAUSED — resume with --resume %s" % where)
    else:
        print("PAUSED — resume with --resume (nothing was autosaved yet)")
    sys.stdout.flush()
    return EXIT_PAUSED


def cmd_answer(a):
    if a.gen:
        q = gen_question(a.gen)
    elif a.json:
        d = read_json(a.json)
        q = d["questions"][0] if isinstance(d, dict) and d.get("questions") else d
    elif a.question or a.ref:
        q = find_question(a.question or a.ref)
    else:
        raise BoardError("give --question FILE#ID, an ID, --gen GEN_ID or --json FILE")
    q = normalize_question(q)
    qid = q.get("id") or "question"
    q["id"] = qid
    sess = session_base("answer", a.title or qid, a.exam, a.minutes)
    sess["id"] = qid
    sess["questions"] = [strip_secrets(q) if a.exam else q]
    autosave = AUTOSAVE_DIR / ("%s.json" % safe_id(qid))
    if a.resume:
        sess["resume"] = load_resume(a.resume)
    elif autosave.exists() and not a.fresh:
        try:
            sess["resume"] = load_resume(autosave)
        except (OSError, ValueError, BoardError):
            pass
    if sess.get("resume") and sess["resume"].get("started"):
        sess["started"] = sess["resume"]["started"]
    return run_blocking(sess, a.out, autosave, sess["title"])


def cmd_sheet(a):
    mock, path = find_mock(a.mock)
    qs = [normalize_question(q) for q in mock.get("questions", [])]
    if not qs:
        raise BoardError("mock %s has no questions" % a.mock)
    mid = mock.get("id") or path.stem
    minutes = a.minutes if a.minutes is not None else mock.get("minutes")
    sess = session_base("sheet", a.title or mock.get("title") or mid, a.exam, minutes)
    sess["id"] = mid
    sess["points"] = mock.get("points")
    sess["instructions"] = mock.get("instructions")
    sess["questions"] = [strip_secrets(q) for q in qs] if a.exam else qs
    autosave = AUTOSAVE_DIR / ("%s.json" % safe_id(mid))
    if a.resume:
        sess["resume"] = load_resume(a.resume)
        autosave = Path(a.resume) if "autosave" in str(a.resume) else autosave
    elif autosave.exists() and not a.fresh:
        try:
            sess["resume"] = load_resume(autosave)
        except (OSError, ValueError, BoardError):
            pass
    if sess.get("resume") and sess["resume"].get("started"):
        sess["started"] = sess["resume"]["started"]
    return run_blocking(sess, a.out, autosave, sess["title"])


def cmd_draw(a):
    kind = a.kind or "circuit"
    cfg = {}
    if a.vars:
        vs = [v.strip() for v in a.vars.split(",") if v.strip()]
        cfg = {"vars": vs, "inputs": vs, "fill": "student", "expr": True}
    if kind == "truthtable":
        cfg = {"inputs": cfg.get("inputs") or ["x", "y", "z"], "outputs": ["F"], "editable_headers": True, "dontcare": True}
    elif kind == "kmap":
        cfg = {"vars": cfg.get("vars") or ["x", "y", "z"], "fill": "student", "expr": True}
    elif kind == "timing":
        n = len(cfg.get("inputs") or ["x", "y", "z"])
        ins = cfg.get("inputs") or ["x", "y", "z"]
        slots = 1 << n
        sigs = []
        for i, v in enumerate(ins):
            sigs.append({"name": v, "given": True, "wave": "".join(str((m >> (n - 1 - i)) & 1) for m in range(slots))})
        sigs.append({"name": "F", "given": False})
        cfg = {"signals": sigs, "slots": slots, "labels": [format(m, "0%db" % n) for m in range(slots)]}
    elif kind == "circuit":
        cfg = {"inputs": cfg.get("inputs") or [], "outputs": ["F"] if cfg.get("inputs") else []}
    elif kind == "statediagram":
        cfg = {"states": ["00", "01", "10", "11"]}
    elif kind == "statetable":
        cfg = {"header": ["Present state", "Input", "Next state", "Output"], "rows": 8}
    elif kind == "bits":
        cfg = {"registers": [{"label": "R", "width": 8}]}
    did = "draw-%s-%s" % (kind, _dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    q = {"id": did, "prompt": a.prompt or "Scratch board (%s). Press Submit when done." % kind,
         "parts": [{"id": "a", "prompt": "", "answer_kind": kind, "config": cfg}]}
    sess = session_base("draw", a.title or "Scratch board", False, None)
    sess["id"] = did
    sess["questions"] = [q]
    return run_blocking(sess, a.out, AUTOSAVE_DIR / ("%s.json" % did), sess["title"])


def cmd_view(a):
    figs, q, title = load_figures(a.ref, a.answer)
    sess = session_base("view", a.title or title or "Figures")
    sess["id"] = title
    sess["figures"] = figs if q is None else []
    sess["questions"] = [q] if q else []
    sess["show_answers"] = bool(a.answer)
    sess["static"] = True
    sess["repo_base"] = ROOT.as_uri() + "/"
    vdir = Path(tempfile.gettempdir()) / "logicboard"
    vdir.mkdir(parents=True, exist_ok=True)
    out = vdir / ("view-%s.html" % safe_id(title or "figures"))
    out.write_text(static_page(sess), encoding="utf-8")
    url = out.as_uri()
    print("BOARD URL: %s" % url)
    sys.stdout.flush()
    open_window(url, sess["title"], detach=True)
    return EXIT_OK


def snap_figures(figs, out_png, scale=2.0, timeout=40.0, title="snap"):
    """Render figures offscreen to OUT.png. Returns the method used ('qt' | 'firefox'); raises BoardError."""
    sess = session_base("snap", title)
    sess["id"] = title
    sess["figures"] = figs
    sess["scale"] = scale
    out_png = Path(out_png).resolve()
    if out_png.exists():
        out_png.unlink()
    board = Board(sess, snap_out=out_png)
    url = start_server(board)
    errors = []
    try:
        py = qt_python()
        if py:
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu --no-sandbox")
            env.pop("BOARD_NO_WINDOW", None)
            proc = subprocess.Popen([py, str(TOOLS / "board_window.py"), url, "--snap"], env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            ok = board.snapped.wait(timeout)
            close_window(proc)
            if ok and out_png.exists():
                return "qt"
            err = ""
            try:
                err = proc.stderr.read().decode("utf-8", "replace")[-400:] if proc.stderr else ""
            except (OSError, ValueError):
                pass
            errors.append("qt: no image (%s)" % (err.strip() or "timeout"))
        ff = shutil.which("firefox")
        if ff:
            prof = tempfile.mkdtemp(prefix="board-ff-")
            try:
                proc = subprocess.Popen([ff, "--headless", "-no-remote", "-profile", prof, "--window-size", "1400,1000", url],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                ok = board.snapped.wait(timeout)
                close_window(proc)
                if ok and out_png.exists():
                    return "firefox"
                errors.append("firefox: timeout")
            finally:
                shutil.rmtree(prof, ignore_errors=True)
        else:
            errors.append("firefox not found")
    finally:
        board.httpd.shutdown()
    if board.client_errors:
        errors.append("page: " + " | ".join(board.client_errors[-3:]))
    raise BoardError("snap failed: " + "; ".join(errors))


def cmd_snap(a):
    figs, q, title = load_figures(a.ref, a.answer)
    if not figs:
        raise BoardError("nothing to draw: %s has no figures%s" % (a.ref, "" if a.answer else " (try --answer)"))
    method = snap_figures(figs, a.out, a.scale, title=title or "snap")
    print("BOARD URL: (offscreen)")
    print("wrote %s (%d figure%s, %s)" % (a.out, len(figs), "" if len(figs) == 1 else "s", method))
    return EXIT_OK


def build_parser():
    ap = argparse.ArgumentParser(prog="board.py", description="Logic Board: draw and answer on a local board window.")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("answer", help="answer one question (blocks until Submit)")
    p.add_argument("ref", nargs="?", help="question id (or FILE#ID)")
    p.add_argument("--question", help="bank/<file>.json#<ID> or a bare ID")
    p.add_argument("--gen", help="generated problem id gen:<kind>:<seed>")
    p.add_argument("--json", help="a JSON file holding one question dict")
    p.add_argument("--out", help="answer file (default answers/<ID>.json)")
    p.add_argument("--minutes", type=float, help="countdown minutes")
    p.add_argument("--exam", action="store_true", help="exam mode: no simulation, no checks, like paper")
    p.add_argument("--fresh", action="store_true", help="ignore an autosave")
    p.add_argument("--resume", help="resume from an autosave / answer file")
    p.add_argument("--title")

    p = sub.add_parser("sheet", help="a whole mock (blocks until Submit)")
    p.add_argument("mock", help="mocks/mock-1.json or mock-1")
    p.add_argument("--out")
    p.add_argument("--resume")
    p.add_argument("--minutes", type=float)
    p.add_argument("--exam", action="store_true")
    p.add_argument("--fresh", action="store_true")
    p.add_argument("--title")

    p = sub.add_parser("view", help="read-only picture page (does not block)")
    p.add_argument("ref", help="FIGURE.json, a list of figures, a question JSON or an ID")
    p.add_argument("--answer", action="store_true", help="also show the model answers")
    p.add_argument("--title")

    p = sub.add_parser("snap", help="headless render of figures to a PNG")
    p.add_argument("ref")
    p.add_argument("out")
    p.add_argument("--answer", action="store_true")
    p.add_argument("--scale", type=float, default=2.0)

    p = sub.add_parser("draw", help="blank scratch board (blocks until Submit)")
    p.add_argument("--kind", default="circuit",
                   choices=["circuit", "kmap", "truthtable", "timing", "statediagram", "statetable", "bits", "text", "expr"])
    p.add_argument("--vars", help="comma separated variables / inputs, e.g. x,y,z")
    p.add_argument("--out")
    p.add_argument("--prompt")
    p.add_argument("--title")
    return ap


def main(argv=None):
    ap = build_parser()
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return EXIT_ERROR
    try:
        return {"answer": cmd_answer, "sheet": cmd_sheet, "view": cmd_view, "snap": cmd_snap, "draw": cmd_draw}[a.cmd](a)
    except BoardError as e:
        print("error: %s" % e, file=sys.stderr)
        return EXIT_ERROR
    except (OSError, ValueError) as e:
        print("error: %s: %s" % (e.__class__.__name__, e), file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
