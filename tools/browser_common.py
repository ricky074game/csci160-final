"""Pieces shared by both study-browser engines (Windows WebView2 and Linux Qt) and by `study notes`:
allowlist policy, the idle page, notes rendering (Markdown + ```figure blocks drawn by the Logic Board's
render.js), and a plain-text rendering of simple figures. No GUI imports here (stdlib only)."""

import html
import json
import re
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, unquote
from urllib.request import url2pathname

from pagestyle import page

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = Path(__file__).resolve().parent / "allowlist.json"
CACHE = ROOT / ".focus" / "browser"
CMD_FILE = ROOT / ".focus" / "browser_cmd.json"
PID_FILE = ROOT / ".focus" / "browser.pid"
BOARD_DIR = Path(__file__).resolve().parent / "board"
LOCAL_HOSTS = ("127.0.0.1", "localhost")   # the Logic Board's own server (board.py binds 127.0.0.1)


def file_url(path):
    return Path(path).resolve().as_uri()


def strip(url):
    p = urlsplit(url)
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, "", ""))


def load_allowlist():
    try:
        with open(ALLOWLIST, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {"sections": [], "extra_prefixes": []}
    prefixes = [ln["url"] for sec in data.get("sections", []) for ln in sec["links"]] + data.get("extra_prefixes", [])
    local = ROOT / ".focus" / "allowlist_local.json"   # per-machine additions (docs only)
    try:
        with open(local, encoding="utf-8") as f:
            prefixes += json.load(f).get("extra_prefixes", [])
    except (OSError, ValueError):
        pass
    return data, [strip(p) for p in prefixes]


def allowed(url, prefixes):
    """True if `url` may be opened as a page."""
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme in ("data", "about", "blob", "chrome-extension", "edge", "qrc"):
        return scheme != "edge" or url.startswith("edge://pdf")
    if scheme == "file":
        try:
            local = Path(url2pathname(unquote(parts.path))).resolve()
            local.relative_to(ROOT)
            return True
        except (ValueError, OSError):
            return False
    if scheme in ("http", "https"):
        if (parts.hostname or "").lower() in LOCAL_HOSTS:
            return True   # the Logic Board (local server started by tools/board.py)
        u = strip(url)
        alt = u.replace("http://", "https://", 1)
        return any(u.startswith(p) or alt.startswith(p) for p in prefixes)
    return False


# ---------------------------------------------------------------- plain-text figures (fallback + `study show`)

GRAY2 = ["00", "01", "11", "10"]


def _kmap_index(vars_):
    """[(row_label, [(col_label, minterm), ...]), ...], row var names, col var names (Mano layout)."""
    n = len(vars_)
    if n == 2:
        rows, cols, rv, cv = ["0", "1"], ["0", "1"], vars_[:1], vars_[1:]
    elif n == 3:
        rows, cols, rv, cv = ["0", "1"], GRAY2, vars_[:1], vars_[1:]
    elif n == 4:
        rows, cols, rv, cv = GRAY2, GRAY2, vars_[:2], vars_[2:]
    else:
        return None, None, None
    out = []
    for r in rows:
        out.append((r, [(c, int(r + c, 2)) for c in cols]))
    return out, rv, cv


def _boolalg():
    try:
        import importlib
        return importlib.import_module("boolalg")
    except Exception:  # noqa: BLE001
        return None


def kmap_text(fig, terms=False):
    """terms=True (grader view only) uses boolalg's map, which also names each group's product term."""
    vars_ = list(fig.get("vars") or [])
    ba = _boolalg() if terms else None
    if ba is not None and hasattr(ba, "kmap_text") and 2 <= len(vars_) <= 4:
        cells = {int(k): str(v).upper() for k, v in (fig.get("cells") or {}).items()} if not fig.get("blank") else {}
        try:
            return ba.kmap_text(vars_, [m for m, v in cells.items() if v == "1"],
                                [m for m, v in cells.items() if v == "X"], fig.get("groups") or None,
                                zeros=any(v == "0" for v in cells.values()))
        except Exception:  # noqa: BLE001  fall back to the plain layout below
            pass
    grid, rv, cv = _kmap_index(vars_)
    if grid is None:
        return f"(K-map with {len(vars_)} variables)"
    cells = {str(k): str(v) for k, v in (fig.get("cells") or {}).items()}
    blank = fig.get("blank")
    lw, cw = max(2, len("".join(rv))), 5
    lines = [" " * (lw + 2) + f"{''.join(cv):>{cw}}",
             f"{''.join(rv):>{lw}}  " + "".join(f"{c:>{cw}}" for c, _ in grid[0][1])]
    for r, row in grid:
        lines.append(f"{r:>{lw}}  " + "".join(f"{('' if blank else cells.get(str(m), '')) or '.':>{cw}}"
                                                 for _, m in row))
    if fig.get("show_minterm_numbers") or blank:
        lines.append("cell minterm numbers:")
        for r, row in grid:
            lines.append(f"{r:>{lw}}  " + "".join(f"{'m' + str(m):>{cw}}" for _, m in row))
    groups = fig.get("groups") or []
    if groups:
        lines.append("groups: " + "  ".join("(" + ",".join(str(x) for x in g) + ")" for g in groups))
    return "\n".join(lines)


def truthtable_text(fig):
    ins = list(fig.get("inputs") or [])
    outs = list(fig.get("outputs") or [])
    rows = fig.get("rows")
    if rows is None and fig.get("function"):
        ba = _boolalg()
        if ba is not None and hasattr(ba, "truth_table_text"):
            try:
                return ba.truth_table_text(fig["function"], ins or None)
            except Exception:  # noqa: BLE001
                pass
        return "(truth table of " + ", ".join(f"{k} = {v}" for k, v in fig["function"].items()) + ")"
    if rows is None:
        return "(truth table)"
    head = " ".join(ins) + " | " + " ".join(outs)
    lines = [head, "-" * len(head)]
    for i, r in enumerate(rows):
        bits = format(i, f"0{len(ins)}b") if ins else ""
        lines.append(" ".join(bits) + " | " + " ".join(str(x) for x in (r if isinstance(r, list) else [r])))
    return "\n".join(lines)


def timing_text(fig):
    sigs = fig.get("signals") or []
    if not sigs:
        return "(timing diagram)"
    name_w = max(len(str(s.get("name", ""))) for s in sigs)
    lines = []
    labels = fig.get("labels")
    if labels:
        lines.append(" " * (name_w + 2) + " ".join(f"{str(lb):<3}" for lb in labels))
    for s in sigs:
        wave, prev, out = str(s.get("wave", "")), "x", []
        for ch in wave:
            ch = prev if ch == "." else ch
            prev = ch
            out.append({"0": "___", "1": "‾‾‾", "x": "xxx", "z": "---"}.get(ch.lower(), "???"))
        lines.append(f"{str(s.get('name', '')):>{name_w}}  " + " ".join(out))
    return "\n".join(lines)


def figure_text(fig, answer=False):
    """A compact text rendering of a FIGURE (docs/ARCHITECTURE.md). Pictures are better: `study view`.
    answer=True may add solution details (K-map group terms) - grader view only."""
    kind = fig.get("kind")
    cap = f"[{fig['caption']}]\n" if fig.get("caption") else ""
    if kind == "kmap":
        body = kmap_text(fig, terms=answer)
    elif kind == "truthtable":
        body = truthtable_text(fig)
    elif kind == "timing":
        body = timing_text(fig)
    elif kind == "register":
        body = "\n".join(f"{r.get('label', '')}: " + (" ".join(r.get("bits") or "") or "[ ]" * int(r.get("width", 8)))
                         for r in fig.get("registers", []))
    elif kind == "table":
        rows = [fig.get("header", [])] + fig.get("rows", [])
        widths = [max(len(str(r[i])) if i < len(r) else 0 for r in rows) for i in range(max(len(r) for r in rows))]
        body = "\n".join(" | ".join(f"{str(c):<{widths[i]}}" for i, c in enumerate(r)) for r in rows)
    elif kind == "statediagram":
        body = "transitions: " + ", ".join(f"{t.get('from')}->{t.get('to')} ({t.get('label', '')})"
                                           for t in fig.get("transitions", []))
    elif kind == "circuit":
        comps = fig.get("components", [])
        ins = [c.get("name", c.get("id")) for c in comps if c.get("type") == "IN"]
        outs = [c.get("name", c.get("id")) for c in comps if c.get("type") == "OUT"]
        gates = [c.get("type") for c in comps if c.get("type") not in ("IN", "OUT")]
        body = (f"circuit: inputs {', '.join(map(str, ins)) or '-'}; outputs {', '.join(map(str, outs)) or '-'}; "
                f"{len(gates)} parts ({', '.join(sorted(set(map(str, gates))))})")
    elif kind == "sevenseg":
        body = f"seven-segment display: {fig.get('digit', fig.get('segments', ''))}"
    elif kind == "image":
        body = f"image: {fig.get('src')}"
    else:
        body = f"({kind} figure)"
    return cap + body


# ---------------------------------------------------------------- notes: Markdown + ```figure blocks

FIGURE_RE = re.compile(r"^```figure[ \t]*\n(.*?)\n```[ \t]*$", re.S | re.M)


def _inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", r"<img alt='\1' src='\2'>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r"<a href='\2'>\1</a>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
    return s


def mini_markdown(text):
    """Small Markdown converter for when the `markdown` package is missing: headings, paragraphs, lists,
    fenced code, tables, blockquotes, inline code/bold/italic/links/images."""
    out, para, lines, i = [], [], text.splitlines(), 0

    def flush():
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()

    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            flush()
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j])) + "</code></pre>")
            i = j + 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            flush()
            lvl = len(m.group(1))
            anchor = re.sub(r"[^a-z0-9]+", "-", m.group(2).lower()).strip("-")
            out.append(f"<h{lvl} id='{anchor}'>{_inline(m.group(2))}</h{lvl}>")
            i += 1
            continue
        if ln.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]) \
                and "-" in lines[i + 1]:
            flush()
            def cells(row):
                return [c.strip() for c in row.strip().strip("|").split("|")]
            rows = [cells(ln)]
            j = i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(cells(lines[j]))
                j += 1
            out.append("<table><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in rows[0]) + "</tr>" +
                       "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:]) +
                       "</table>")
            i = j
            continue
        if re.match(r"^\s*([-*+]|\d+[.)])\s+", ln):
            flush()
            ordered = bool(re.match(r"^\s*\d+[.)]", ln))
            items, j = [], i
            while j < len(lines) and (re.match(r"^\s*([-*+]|\d+[.)])\s+", lines[j]) or
                                      (lines[j].startswith("  ") and lines[j].strip() and items)):
                if re.match(r"^\s*([-*+]|\d+[.)])\s+", lines[j]):
                    items.append(re.sub(r"^\s*([-*+]|\d+[.)])\s+", "", lines[j]))
                else:
                    items[-1] += " " + lines[j].strip()
                j += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + f"</{tag}>")
            i = j
            continue
        if ln.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i][1:].strip())
                i += 1
            out.append("<blockquote>" + _inline(" ".join(quote)) + "</blockquote>")
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", ln):
            flush()
            out.append("<hr>")
        elif not ln.strip():
            flush()
        else:
            para.append(ln.strip())
        i += 1
    flush()
    return "\n".join(out)


def figure_div(spec_text):
    """A ```figure block -> <div data-figure='JSON'> (render.js draws it; the <pre> is a fallback)."""
    try:
        fig = json.loads(spec_text)
    except ValueError as e:
        return f"<pre class='figerr'>bad figure JSON: {html.escape(str(e))}\n{html.escape(spec_text)}</pre>"
    try:
        fallback = figure_text(fig)
    except Exception:  # noqa: BLE001
        fallback = f"({fig.get('kind')} figure)"
    cap = f"<div class='figcap'>{html.escape(fig['caption'])}</div>" if fig.get("caption") else ""
    return (f"<figure class='logic-fig'><div class='logic-figure' data-figure=\"{html.escape(json.dumps(fig), quote=True)}\">"
            f"<pre class='figfallback'>{html.escape(fallback)}</pre></div>{cap}</figure>")


FIG_CSS = """<style>
figure.logic-fig{margin:14px 0;padding:8px;border:1px solid var(--line);border-radius:8px;background:var(--card);
 overflow-x:auto} .figcap{color:var(--muted);font-size:.9em;margin-top:4px} .figfallback{margin:0}
.logic-figure svg{max-width:100%;height:auto;color:var(--fg)} img{max-width:100%}
</style>"""


def render_js_tags(base_dir=None):
    """<link>/<script> tags for the Logic Board's figure renderer (tools/board/render.js), if it exists."""
    tags = []
    css = BOARD_DIR / "render.css"
    if css.exists():
        tags.append(f"<link rel='stylesheet' href='{file_url(css)}'>")
    js = BOARD_DIR / "render.js"
    if js.exists():
        # render.js draws every [data-figure] on load; the text fallback is only for when it is missing
        tags.append("<style>.figfallback{display:none}</style>")
        tags.append(f"<script src='{file_url(js)}'></script>")
    tags.append("<script>document.addEventListener('DOMContentLoaded',function(){"
                "try{if(window.LogicRender&&LogicRender.renderAll){LogicRender.renderAll(document);}}"
                "catch(e){console.error(e);}});</script>")
    return "".join(tags)


LIST_ITEM = re.compile(r"^\s*([-*+]|\d+[.)])\s+\S")


def gfm_lists(text):
    """GitHub renders a list that directly follows a paragraph line; python-markdown needs a blank line first.
    Insert one (also inside blockquotes), outside fenced code."""
    out, fence, prev = [], False, ""
    for ln in text.splitlines():
        if ln.lstrip().startswith("```"):
            fence = not fence
        if not fence:
            q = re.match(r"^(>\s?)", ln)
            body, pbody = (ln[q.end():] if q else ln), re.sub(r"^>\s?", "", prev) if prev.startswith(">") else prev
            same_quote = bool(q) == prev.startswith(">")
            if LIST_ITEM.match(body) and not body.startswith((" ", "\t")) and pbody.strip() and same_quote \
                    and not LIST_ITEM.match(pbody) and not pbody.startswith((" ", "\t", "|", "#")):
                out.append(">" if q else "")
        out.append(ln)
        prev = ln
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def markdown_to_html(text):
    """Markdown with ```figure blocks -> HTML body (figures as data-figure divs)."""
    figs = []
    text = gfm_lists(text)

    def keep(m):
        figs.append(figure_div(m.group(1)))
        return f"\n\nFIGUREPLACEHOLDER{len(figs) - 1}X\n\n"

    text = FIGURE_RE.sub(keep, text)
    try:
        import markdown
        body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists", "toc"])
    except ImportError:
        body = mini_markdown(text)
    for i, div in enumerate(figs):
        body = body.replace(f"<p>FIGUREPLACEHOLDER{i}X</p>", div).replace(f"FIGUREPLACEHOLDER{i}X", div)
    return body


def render_markdown(md_path):
    """Render a notes file to .focus/browser/notes/<name>.html (relative links/images resolved against the
    notes file's folder) and return the HTML path."""
    md_path = Path(md_path).resolve()
    body = markdown_to_html(md_path.read_text(encoding="utf-8"))
    out = CACHE / "notes" / (md_path.stem + ".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    head = f"<base href='{md_path.parent.as_uri()}/'>" + FIG_CSS + render_js_tags()
    out.write_text(page(md_path.stem, head + body), encoding="utf-8")
    return out


def build_home(data):
    """The idle page. Deliberately NOT a hub of links (that invites wandering off): the browser only
    shows what the tutor opens."""
    CACHE.mkdir(parents=True, exist_ok=True)
    home = CACHE / "home.html"
    home.write_text(page("Study browser", "<div class='blocked'><h1>Study browser</h1>"
                         "<p class='muted'>Claude will open pages here when it shows you something.</p></div>"),
                    encoding="utf-8")
    return home


def blocked_html(url, home):
    return page("Blocked", f"<div class='blocked'><h1>Blocked — focus mode</h1><p class='muted'>{html.escape(url)}</p>"
                "<p>This page isn't on the study list. If you really need it for studying, ask Claude to add it.</p>"
                "<p class='muted'>Alt + &larr; goes back to the page you were on.</p></div>")


def resolve_target(target, home):
    """Turn a URL / repo path / '' into a URL string (rendering .md notes)."""
    if not target:
        return file_url(home)
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", target):
        return target
    frag = ""
    if "#" in target:
        target, frag = target.split("#", 1)
        frag = "#" + frag
    p = Path(target)
    if not p.is_absolute():
        p = ROOT / target
    if p.exists():
        if p.suffix.lower() == ".md":
            p = render_markdown(p)
        return file_url(p) + frag
    return "https://" + target + frag
