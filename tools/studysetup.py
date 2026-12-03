"""First-time setup helpers for `study setup ...` (driven by the /setup slash command).

  check                 what is installed / missing, with the fix for each item
  name NAME             store the student's name (and --hours per day) in progress/progress.json
  exam "YYYY-MM-DD HH:MM" [--minutes M] [--room R]   set/confirm the final exam date
  material PATH...      import Brightspace downloads (announcement PDFs, folders, zips; Gradescope page images):
                        sort into material/quizzes, finals, notes, gradescope; text -> material/text/ (pdftotext
                        -layout); page PNGs -> material/pages/ (pdftoppm; local only, git-ignored)
  textbook PDF          copy Mano & Ciletti Digital Design 5e to material/textbook/DigitalDesign5e.pdf, extract ch1-ch5
  import-gradescope [F] seed weak spots from material/gradescope/mistakes.json (graded quiz mistakes)
  browser               install the locked-down study browser into .venv (Windows: WebView2, Linux/macOS: Qt)
  allowlist             regenerate tools/allowlist.json from every doc link in notes/, bank/, mocks/, material/
  repo-info             git remotes + how to make your own private progress repo
"""

import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
MAT = ROOT / "material"
TEXT = MAT / "text"
PAGES = MAT / "pages"
TB = MAT / "textbook"
IS_WIN = os.name == "nt"
ENGINE_FILES = ("numsys.py", "boolalg.py", "circuits.py", "seqlogic.py", "grade.py", "board.py")


def ok(flag):
    return "[ok]" if flag else "[--]"


def _run(cmd, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, **kw)
    except (OSError, subprocess.SubprocessError):
        return None


# ---------------------------------------------------------------- check

def check(progress):
    lines = []
    py_ok = sys.version_info >= (3, 8)
    lines.append(f"{ok(py_ok)} Python {sys.version.split()[0]} ({sys.executable})")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    br = browser_installed()
    lines.append(f"{ok(br)} study browser + Logic Board window (.venv: PyQt6 WebEngine + markdown)" +
                 ("" if br else "  -> study setup browser (optional: without it the board opens in your web browser)"))
    tools_dir = Path(__file__).resolve().parent
    have = [f for f in ENGINE_FILES if (tools_dir / f).exists()]
    miss = [f for f in ENGINE_FILES if f not in have]
    lines.append(f"{ok(not miss)} engines + board: {', '.join(have) or 'none'}" +
                 (f"  (missing: {', '.join(miss)})" if miss else ""))
    for exe, why in (("pdftotext", "PDF -> text for course files + textbook"),
                     ("pdftoppm", "PDF pages -> PNG so Claude can look at quiz/final pages")):
        w = shutil.which(exe)
        lines.append(f"{ok(bool(w))} {exe}: {w or 'missing'} ({why})" +
                     ("" if w else "  -> Ubuntu: sudo apt install poppler-utils | macOS: brew install poppler | "
                                   "Windows: winget install oschwartz10612.Poppler"))
    rsvg = shutil.which("rsvg-convert")
    lines.append(f"[..] rsvg-convert: {rsvg or 'not installed (optional)'}")
    chs = sorted(p.name for p in TB.glob("ch[0-9]*.txt")) if TB.exists() else []
    pdf = (TB / "DigitalDesign5e.pdf").exists()
    lines.append(f"{ok(len(chs) >= 5)} textbook: {'PDF present' if pdf else 'no PDF'}; chapters: {', '.join(chs) or 'none'}" +
                 ("" if len(chs) >= 5 else "  -> study setup textbook <Mano & Ciletti Digital Design 5e PDF> (optional)"))
    counts = {d: len(list((MAT / d).glob("*"))) for d in ("quizzes", "finals", "notes", "gradescope")
              if (MAT / d).exists()}
    mats = len(list(TEXT.glob("*.txt"))) if TEXT.exists() else 0
    lines.append(f"{ok(mats > 0)} course material: {mats} text files; " +
                 (", ".join(f"{k} {v}" for k, v in counts.items()) or "nothing imported") +
                 ("" if mats else "  -> study setup material <Brightspace PDFs / folder / zip>"))
    name = progress.get("student", {}).get("name")
    lines.append(f"{ok(bool(name))} student name: {name or 'not set  -> study setup name \"Your Name\"'}")
    ex = progress.get("exam", {})
    lines.append(f"{ok(bool(ex.get('confirmed')))} final exam: {ex.get('time', '?')} ({ex.get('minutes', '?')} min"
                 + (f", {ex['room']}" if ex.get("room") else "") + ")" +
                 ("" if ex.get("confirmed") else "  UNCONFIRMED -> study setup exam \"YYYY-MM-DD HH:MM\""))
    gs = MAT / "gradescope" / "mistakes.json"
    if gs.exists():
        lines.append(f"[..] Gradescope mistakes: {gs.relative_to(ROOT).as_posix()} (study setup import-gradescope)")
    try:
        import focus
        loc = focus.load_local()
        lines.append(f"{ok(True)} focus mode: {'enabled' if loc['enabled'] else 'disabled'} (study focus config show)")
    except Exception as e:  # noqa: BLE001
        lines.append(f"{ok(False)} focus mode: {e}")
    git = shutil.which("git")
    remote = _run(["git", "-C", str(ROOT), "remote", "-v"]) if git else None
    rtxt = (remote.stdout.strip().splitlines()[0] if remote and remote.stdout.strip() else "no remote")
    lines.append(f"{ok(bool(git))} git: {rtxt}")
    gh = shutil.which("gh")
    lines.append(f"{ok(bool(gh))} GitHub CLI (gh): {'installed' if gh else 'missing (optional: for your own private progress repo)'}")
    tts = "Windows voice" if IS_WIN else (shutil.which("spd-say") or shutil.which("espeak-ng") or
                                         shutil.which("say") or "none (optional)")
    lines.append(f"[..] voice: {tts}")
    return "\n".join(lines)


# ---------------------------------------------------------------- name / exam

def set_name(progress, name, hours=None):
    st = progress.setdefault("student", {})
    st["name"] = name
    if hours:
        st["hours_per_day"] = hours
    return f"student name set to {name}" + (f", ~{hours:g} h/day" if hours else "")


def set_exam(progress, when, minutes=None, room=None):
    """when: 'YYYY-MM-DD HH:MM' (or ISO). Raises ValueError on a bad date."""
    w = when.strip().replace("T", " ")
    t = None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %I:%M %p", "%Y-%m-%d %I:%M%p", "%Y-%m-%d"):
        try:
            t = datetime.strptime(w, fmt)
            break
        except ValueError:
            continue
    if t is None:
        raise ValueError(f"could not read exam date {when!r}; use \"YYYY-MM-DD HH:MM\" (24-hour), e.g. \"2026-12-15 11:30\"")
    ex = progress.setdefault("exam", {})
    ex["time"] = t.isoformat(timespec="minutes")
    if minutes:
        ex["minutes"] = minutes
    if room:
        ex["room"] = room
    ex["confirmed"] = True
    ex["source"] = "set by the student"
    return (f"final exam set: {t:%a %b %d %Y, %I:%M %p}" + (f", {ex.get('minutes'):g} min" if ex.get("minutes") else "")
            + (f", room {ex['room']}" if ex.get("room") else ""))


# ---------------------------------------------------------------- Gradescope mistakes -> weak spots

PATTERN_TOPIC = {"instructions": "boolean", "timing": "boolean", "signed ranges": "signed"}


def import_gradescope(progress, path=None):
    """Seed weak spots from material/gradescope/mistakes.json: its "patterns" (one weak spot each), or else one per
    question with a mistake. Skips weak spots that already exist (same text)."""
    import importlib
    topics = importlib.import_module("study").TOPICS
    f = Path(path) if path else MAT / "gradescope" / "mistakes.json"
    if not f.is_absolute():
        f = ROOT / f
    if not f.exists():
        return f"no Gradescope file at {f} (nothing to import)"
    data = json.loads(f.read_text(encoding="utf-8"))
    items = []
    for pat in data.get("patterns", []):
        text = pat if isinstance(pat, str) else pat.get("text", "")
        head = re.split(r"[\s(/:]", text.strip(), maxsplit=1)[0].lower()
        topic = (pat.get("topic") if isinstance(pat, dict) else None) or \
            next((t for k, t in PATTERN_TOPIC.items() if text.lower().startswith(k)), None) or \
            (head if head in topics else None)
        items.append((topic, text))
    if not items:
        for qz in data.get("quizzes", []):
            for q in qz.get("questions", []):
                if q.get("mistake") and q.get("earned", 0) < q.get("max", 1):
                    items.append((q.get("topic"), f"Quiz {qz.get('quiz')} Q{q.get('q')}: {q['mistake']}"))
    weak = progress.setdefault("weak_spots", [])
    have = {w["text"] for w in weak}
    added = 0
    for topic, text in items:
        if not text or text in have:
            continue
        n = max([w["n"] for w in weak] or [0]) + 1
        weak.append({"n": n, "topic": topic if topic in topics else None, "text": text,
                     "added": datetime.now().date().isoformat(), "resolved": None, "source": "gradescope"})
        have.add(text)
        added += 1
    scores = [f"Q{qz.get('quiz')} {qz.get('score')}/{qz.get('max')}" for qz in data.get("quizzes", [])]
    try:
        shown = f.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        shown = str(f)
    out = f"imported {added} new weak spot(s) from {shown} ({len(items) - added} already there)"
    if scores:
        out += "\nquiz scores: " + ", ".join(scores)
    if data.get("strengths"):
        out += "\nstrengths: " + (data["strengths"] if isinstance(data["strengths"], str) else
                                  "; ".join(map(str, data["strengths"])))
    return out


# ---------------------------------------------------------------- text extraction

def pdf_to_text(pdf, out, layout=True, first=None, last=None):
    """pdftotext if present, else PyMuPDF, else pypdf. Returns the tool used or raises."""
    exe = shutil.which("pdftotext")
    if exe:
        rng = (["-f", str(first)] if first else []) + (["-l", str(last)] if last else [])
        r = _run([exe] + (["-layout"] if layout else []) + rng + [str(pdf), str(out)])
        if r and r.returncode == 0:
            return "pdftotext"
    try:
        import pymupdf as fitz  # noqa: F401
    except ImportError:
        try:
            import fitz  # noqa: F401
        except ImportError:
            fitz = None
    if fitz is not None:
        doc = fitz.open(str(pdf))
        pages = list(doc)[(first or 1) - 1:last]
        Path(out).write_text("\f".join(p.get_text() for p in pages), encoding="utf-8")
        return "pymupdf"
    try:
        from pypdf import PdfReader
        r = PdfReader(str(pdf))
        pages = r.pages[(first or 1) - 1:last]
        Path(out).write_text("\f".join((p.extract_text() or "") for p in pages), encoding="utf-8")
        return "pypdf"
    except ImportError:
        raise RuntimeError("no PDF text tool: install poppler (pdftotext) or `python -m pip install --user pymupdf`")


def pdf_to_pages(pdf, prefix, dpi=100):
    """Render every page to <prefix>-N.png with pdftoppm. Returns the number of pages written (0 if no pdftoppm)."""
    exe = shutil.which("pdftoppm")
    if not exe:
        return 0
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    before = set(Path(prefix).parent.glob(Path(prefix).name + "-*.png"))
    r = _run([exe, "-r", str(dpi), "-png", str(pdf), str(prefix)])
    if not r or r.returncode != 0:
        return 0
    return len(set(Path(prefix).parent.glob(Path(prefix).name + "-*.png")) - before) or \
        len(list(Path(prefix).parent.glob(Path(prefix).name + "-*.png")))


def html_to_text(src, out):
    t = Path(src).read_text(encoding="utf-8", errors="replace")
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", t, flags=re.S)
    t = re.sub(r"<br\s*/?>|</p>|</li>|</h\d>|</div>|</tr>", "\n", t)
    t = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>', r"[LINK: \1] ", t)
    t = re.sub(r"<[^>]+>", "", t)
    Path(out).write_text(re.sub(r"\n\s*\n+", "\n", html.unescape(t)).strip() + "\n", encoding="utf-8")


# ---------------------------------------------------------------- textbook (Mano & Ciletti, Digital Design 5e)

CHAPTERS = {1: "Digital Systems and Binary Numbers", 2: "Boolean Algebra and Logic Gates",
            3: "Gate-Level Minimization", 4: "Combinational Logic", 5: "Synchronous Sequential Logic"}


def chapter_ranges(full_text):
    """{chapter: (first_page, last_page)} found from the 'Chapter N' heading lines in pdftotext output
    (pages = form-feed separated). The table of contents has no such lines, so the first match is the real start."""
    pages = full_text.split("\f")
    starts = {}
    for i, pg in enumerate(pages, 1):
        for ln in pg.splitlines()[:12]:
            m = re.match(r"^\s*Chapter\s+(\d+)\s*$", ln)
            if m:
                n = int(m.group(1))
                starts.setdefault(n, i)
    ranges = {}
    for n in sorted(starts):
        nxt = [starts[k] for k in starts if k > n and starts[k] > starts[n]]
        ranges[n] = (starts[n], (min(nxt) - 1) if nxt else len(pages))
    return ranges


def textbook(pdf, dest_dir=None):
    pdf = Path(pdf).expanduser()
    if not pdf.exists():
        return f"no such file: {pdf}"
    tb = Path(dest_dir) if dest_dir else TB
    tb.mkdir(parents=True, exist_ok=True)
    dest = tb / "DigitalDesign5e.pdf"
    if pdf.resolve() != dest.resolve():
        shutil.copyfile(pdf, dest)
    full = tb / "textbook.txt"
    tool = pdf_to_text(dest, full)
    text = full.read_text(encoding="utf-8", errors="replace")
    ranges = chapter_ranges(text)
    report = [f"extracted {text.count(chr(12)) + 1} pages with {tool}"]
    index = {}
    pages = text.split("\f")
    for n in range(1, 6):
        if n not in ranges:
            report.append(f"  ch{n}: heading 'Chapter {n}' not found - use textbook.txt directly")
            continue
        a, b = ranges[n]
        out = tb / f"ch{n}.txt"
        if tool == "pdftotext":
            pdf_to_text(dest, out, first=a, last=b)
        else:
            out.write_text("\f".join(pages[a - 1:b]), encoding="utf-8")
        index[f"ch{n}"] = {"title": CHAPTERS[n], "pdf_pages": [a, b], "file": out.name}
        report.append(f"  ch{n}.txt  {CHAPTERS[n]}: PDF pages {a}-{b}")
    (tb / "chapters.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    report.append("Open a page: study view \"material/textbook/DigitalDesign5e.pdf#page=N\"")
    report.append("the textbook stays on this machine only (material/textbook/ is git-ignored - it is copyrighted)")
    return "\n".join(report)


# ---------------------------------------------------------------- course material (Brightspace downloads)

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".heic", ".webp")


def category(name):
    """quizzes | finals | notes | gradescope | None, from a file name (or its path inside a zip/folder)."""
    low = name.lower().replace("\\", "/")
    base = low.rsplit("/", 1)[-1]
    if base.startswith("._") or "__macosx" in low or base in ("table of contents.html", ".ds_store"):
        return None
    ext = os.path.splitext(base)[1]
    if ext in IMAGE_EXT:
        return "gradescope" if re.search(r"quiz|gradescope|graded|submission", low) else "notes"
    if ext not in (".pdf", ".html", ".htm", ".txt", ".docx", ".pptx"):
        return None
    if re.search(r"notes?\b|lecture|slides?", base):
        return "notes"
    if re.search(r"final", base):
        return "finals"
    if re.search(r"quiz", base):
        return "quizzes"
    if re.search(r"final", low):
        return "finals"
    if re.search(r"quiz", low):
        return "quizzes"
    return "notes"


def safe_stem(stem):
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", stem)
    return s or "file"


def _import_file(src_bytes_or_path, name, out, pages=True):
    cat = category(name)
    base = Path(name.replace("\\", "/")).name
    if cat is None:
        return None
    target = MAT / cat / base
    target.parent.mkdir(parents=True, exist_ok=True)
    data = src_bytes_or_path.read_bytes() if isinstance(src_bytes_or_path, Path) else src_bytes_or_path
    if target.exists() and target.read_bytes() == data:
        status = "same"
    else:
        target.write_bytes(data)
        status = "new"
    stem = f"{cat}_{safe_stem(target.stem)}"
    suffix = target.suffix.lower()
    try:
        if suffix == ".pdf":
            TEXT.mkdir(parents=True, exist_ok=True)
            if status == "new" or not (TEXT / f"{stem}.txt").exists():
                pdf_to_text(target, TEXT / f"{stem}.txt")
            if pages and (status == "new" or not list(PAGES.glob(f"{stem}-*.png"))):
                pdf_to_pages(target, PAGES / stem)
        elif suffix in (".html", ".htm"):
            TEXT.mkdir(parents=True, exist_ok=True)
            html_to_text(target, TEXT / f"{stem}.txt")
    except Exception as e:  # noqa: BLE001
        out.append(f"  could not convert {target.name}: {e}")
    return f"{cat}/{target.name}" + ("" if status == "new" else " (unchanged)")


def _walk_zip(path, out, pages, kept, skipped):
    with zipfile.ZipFile(path) as zf:
        for n in zf.namelist():
            if n.endswith("/"):
                continue
            if n.lower().endswith(".zip"):
                with tempfile.TemporaryDirectory() as td:
                    inner = Path(td) / Path(n).name
                    inner.write_bytes(zf.read(n))
                    _walk_zip(inner, out, pages, kept, skipped)
                continue
            r = _import_file(zf.read(n), n, out, pages)
            (kept if r else skipped).append(r or Path(n).name)


def material(paths, pages=True):
    """Import PDFs, folders and zips (Brightspace announcement attachments, quiz/final PDFs, lecture notes,
    Gradescope page images). Sorted by file name into material/quizzes, finals, notes, gradescope."""
    out = []
    for raw in paths:
        p = Path(raw).expanduser()
        if not p.exists():
            out.append(f"no such file or folder: {p}")
            continue
        kept, skipped = [], []
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_dir():
                    continue
                if f.suffix.lower() == ".zip":
                    _walk_zip(f, out, pages, kept, skipped)
                    continue
                r = _import_file(f, f.relative_to(p).as_posix(), out, pages)
                (kept if r else skipped).append(r or f.name)
        elif p.suffix.lower() == ".zip":
            _walk_zip(p, out, pages, kept, skipped)
        else:
            r = _import_file(p, p.name, out, pages)
            (kept if r else skipped).append(r or p.name)
        out.append(f"{p.name}: kept {len(kept)}" + (f" -> {', '.join(kept)}" if kept else "") +
                   (f"; skipped {len(skipped)} ({', '.join(skipped[:6])}{'...' if len(skipped) > 6 else ''})"
                    if skipped else ""))
    if not shutil.which("pdftoppm") and pages:
        out.append("note: pdftoppm missing - no page PNGs (install poppler-utils to let Claude look at the pages)")
    out.append("text: material/text/  · page images: material/pages/ (local only)")
    return "\n".join(out)


# ---------------------------------------------------------------- study browser install

def browser_installed():
    py = ROOT / ".venv" / ("Scripts/python.exe" if IS_WIN else "bin/python")
    if not py.exists():
        return False
    mod = "webview" if IS_WIN else "PyQt6.QtWebEngineWidgets"
    r = _run([str(py), "-c", f"import {mod}, markdown"])
    return bool(r and r.returncode == 0)


def browser():
    if browser_installed():
        return "study browser already installed (.venv)"
    venv = ROOT / ".venv"
    log = []
    if IS_WIN:
        req = ROOT / "requirements-windows.txt"
        uv = shutil.which("uv")
        if not uv:
            r = _run([sys.executable, "-m", "pip", "install", "--user", "uv"])
            log.append("installed uv" if r and r.returncode == 0 else "could not pip-install uv")
            uv_cmd = [sys.executable, "-m", "uv"]
        else:
            uv_cmd = [uv]
        # pywebview's pythonnet needs a Python it supports - uv fetches 3.12 if needed
        r = _run(uv_cmd + ["venv", "--python", "3.12", str(venv)], cwd=str(ROOT))
        if not r or r.returncode != 0:
            log.append("uv venv failed: " + ((r.stderr or "")[-300:] if r else "uv not runnable"))
            r = _run([sys.executable, "-m", "venv", str(venv)])
            log.append("made .venv with this Python instead" if r and r.returncode == 0 else "venv failed")
            pip = [str(venv / "Scripts/python.exe"), "-m", "pip", "install", "-r", str(req)]
        else:
            pip = uv_cmd + ["pip", "install", "--python", str(venv / "Scripts/python.exe"), "-r", str(req)]
        r = _run(pip, cwd=str(ROOT))
        log.append("installed pywebview + markdown" if r and r.returncode == 0 else
                   "package install failed: " + ((r.stderr or r.stdout or "")[-400:] if r else "?"))
    else:
        req = ROOT / "requirements.txt"
        r = _run([sys.executable, "-m", "venv", str(venv)])
        if not r or r.returncode != 0:
            return ("could not create .venv" + ((": " + r.stderr[-300:]) if r else "") +
                    "\nUbuntu/Debian: sudo apt install python3-venv  (then run study setup browser again)")
        r = _run([str(venv / "bin/python"), "-m", "pip", "install", "-r", str(req)], cwd=str(ROOT))
        log.append("installed " + ", ".join(ln.strip() for ln in req.read_text().splitlines()
                                            if ln.strip() and not ln.startswith("#"))
                   if r and r.returncode == 0 else
                   "package install failed: " + ((r.stderr or "")[-400:] if r else "?"))
    log.append("study browser ready" if browser_installed() else
               "study browser NOT ready - the tutor still works; the Logic Board opens in your normal web browser")
    return "\n".join(log)


# ---------------------------------------------------------------- allowlist

DOC_HOSTS = {
    "en.wikipedia.org": "Reference articles",
    "www.allaboutcircuits.com": "Reference articles",
    "www.electronics-tutorials.ws": "Reference articles",
    "www.geeksforgeeks.org": "Reference articles",
    "www.tutorialspoint.com": "Reference articles",
    "www.javatpoint.com": "Reference articles",
    "www.asciitable.com": "Reference articles",
    "www.ascii-code.com": "Reference articles",
    "www.rapidtables.com": "Calculators and converters",
    "www.exploringbinary.com": "Calculators and converters",
    "www.falstad.com": "Simulators",
    "circuitverse.org": "Simulators",
    "logic.ly": "Simulators",
    "academo.org": "Simulators",
    "wavedrom.com": "Simulators",
    "www.32x8.com": "K-map solvers",
    "ictlab.kz": "K-map solvers",
    "www.charlie-coleman.com": "K-map solvers",
    "nandgame.com": "Practice",
}
# never allowed, even if a notes file links them (video/social/forums are focus-mode distractions)
NEVER_HOSTS = re.compile(r"(^|\.)(youtube\.com|youtu\.be|reddit\.com|tiktok\.com|instagram\.com|facebook\.com|"
                         r"twitter\.com|x\.com|discord\.(com|gg)|twitch\.tv|netflix\.com|gradescope\.com|"
                         r"brightspace\.com|chatgpt\.com|openai\.com)$")
ALWAYS = [
    "https://en.wikipedia.org/wiki/Karnaugh_map", "https://en.wikipedia.org/wiki/Two%27s_complement",
    "https://en.wikipedia.org/wiki/Canonical_normal_form", "https://en.wikipedia.org/wiki/Adder_(electronics)",
    "https://www.falstad.com/circuit/", "https://circuitverse.org/simulator",
]
URL_RE = re.compile(r"https?://[^\s\"'<>)\]]+")


def _unwrap(url):
    if "safelinks.protection.outlook.com" in url:
        q = parse_qs(urlsplit(url).query).get("url")
        if q:
            return unquote(q[0])
    return url.rstrip(".,;`*")


def allowlist():
    found = {}
    files = []
    curated = ROOT / "notes" / "10-external-resources.md"
    for d, pats in ((ROOT / "notes", ["*.md"]), (ROOT / "bank", ["*.json"]), (ROOT / "mocks", ["*.json"]),
                    (TEXT, ["*.txt"]), (ROOT, ["CLAUDE.md"])):
        for pat in pats:
            files += sorted(d.glob(pat)) if d.exists() else []
    for f in files:
        for u in URL_RE.findall(f.read_text(encoding="utf-8", errors="replace")):
            u = _unwrap(u)
            host = urlsplit(u).netloc.lower()
            if not host or NEVER_HOSTS.search(host):
                continue
            if host in DOC_HOSTS:
                found.setdefault(DOC_HOSTS[host], set()).add(u)
            elif f == curated:          # the curated links page: every docs link in it is trusted
                found.setdefault("External resources (notes/10)", set()).add(u)
    sections = []
    for title in sorted(found):
        links = [{"name": urlsplit(u).path.strip("/").split("/")[-1].replace("-", " ").replace("_", " ") or u,
                  "url": u} for u in sorted(found[title])]
        sections.append({"title": title, "links": links})
    data = {"_comment": "GENERATED by `study setup allowlist` from the links in notes/ (all of "
                        "notes/10-external-resources.md), bank/, mocks/ and material/. Each entry is a URL prefix the "
                        "study browser may open; the Logic Board (127.0.0.1) and repo files are always allowed. "
                        "Personal additions go in .focus/allowlist_local.json ({\"extra_prefixes\": [...]}) - "
                        "documentation only.",
            "sections": sections, "extra_prefixes": ALWAYS}
    path = ROOT / "tools" / "allowlist.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    n = sum(len(s["links"]) for s in sections)
    return f"wrote tools/allowlist.json: {n} links in {len(sections)} sections + {len(ALWAYS)} always-allowed prefixes"


# ---------------------------------------------------------------- repo

def repo_info():
    lines = []
    r = _run(["git", "-C", str(ROOT), "remote", "-v"])
    lines.append("git remotes:\n" + ((r.stdout.strip() if r and r.stdout.strip() else "  (none)")))
    r = _run(["gh", "auth", "status"])
    lines.append("gh: " + ("logged in" if r and r.returncode == 0 else "not logged in / not installed"))
    lines.append("To keep your progress in your OWN private repo (so it syncs between computers):\n"
                 "  git remote rename origin upstream     (if origin points at the shared template ricky074game/csci160-final)\n"
                 "  gh repo create <your-user>/csci160-final-study --private --source . --remote origin --push\n"
                 "  later: `git pull upstream main` brings in new questions/fixes from the template")
    return "\n".join(lines)
