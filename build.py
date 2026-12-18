#!/usr/bin/env python3
"""Genera il sito (in _site/) e il sorgente LaTeX del CV (in _site/cv/cv.tex)
a partire dai file YAML in data/.

Uso:  python build.py            # genera tutto
      python build.py --serve    # genera e apre un server locale su :8000
"""
import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OUT = ROOT / "_site"


# ---------------------------------------------------------------- dati
def load(name, default=None):
    p = DATA / name
    if not p.exists():
        return default
    if p.suffix == ".json":
        return json.loads(p.read_text(encoding="utf-8"))
    return yaml.safe_load(p.read_text(encoding="utf-8")) or default


def as_date(v):
    if isinstance(v, (dt.date, dt.datetime)):
        return v if isinstance(v, dt.date) else v.date()
    return dt.date.fromisoformat(str(v))


def load_all():
    profile = load("profile.yml", {})
    pubs = load("publications.yml", []) or []
    talks = load("talks.yml", []) or []
    teaching = load("teaching.yml", []) or []
    supervision = load("supervision.yml", []) or []
    topics = load("topics.yml", []) or []
    cv = load("cv.yml", {}) or {}
    metrics = load("metrics.json", {}) or {}

    cites = metrics.get("citations_by_paper", {})
    for p in pubs:
        p.setdefault("type", "article")
        p.setdefault("topics", [])
        p["citations"] = cites.get(paper_id(p), p.get("citations"))
    pubs.sort(key=lambda p: (int(p.get("year") or 0), p.get("arxiv") or ""), reverse=True)
    for t in topics:
        t["papers"] = [p for p in pubs if t["id"] in p["topics"]]
    supervision.sort(key=lambda s: int(s.get("year") or 0), reverse=True)

    def start(e):  # "11/2021 – 10/2024" -> (2021, 11)
        m = re.search(r"(?:(\d{1,2})/)?(\d{4})", str(e.get("period", "")))
        return (int(m.group(2)), int(m.group(1) or 0)) if m else (0, 0)
    # home page timeline: positions and degrees together, most recent first
    career = sorted((cv.get("positions") or []) + (cv.get("education") or []), key=start, reverse=True)

    for t in talks:
        t["date"] = as_date(t["date"])
    talks.sort(key=lambda t: t["date"], reverse=True)

    return dict(profile=profile, pubs=pubs, talks=talks, teaching=teaching, supervision=supervision,
                topics=topics, career=career, cv=cv, metrics=metrics, today=dt.date.today())


def paper_id(p):
    """Same key used by scripts/fetch_papers.py for citation counts."""
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", str(p.get("doi") or "").lower().strip())
    return doi or p.get("scopus") or p.get("openalex") or re.sub(r"[^a-z0-9]", "", str(p.get("title", "")).lower())[:80]


# ---------------------------------------------------------------- filtri
def md_span(text):
    """Markdown minimale -> HTML inline (grassetto, corsivo, link, $^{23}$)."""
    s = html.escape(str(text or "").strip())
    s = re.sub(r"\$\^\{?([^}$]+)\}?\$", r"<sup>\1</sup>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)


def md_inline(text):
    """Markdown minimale -> HTML (grassetto, corsivo, link, paragrafi)."""
    if not text:
        return ""
    s = html.escape(str(text).strip())
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    return "".join(f"<p>{p.strip()}</p>" for p in re.split(r"\n\s*\n", s))


LATEX_SPECIAL = {"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
                 "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
                 "^": r"\textasciicircum{}", "\\": r"\textbackslash{}"}


SAFE_UNICODE = set("–—‘’“”…€łŁ") | {chr(c) for c in range(0xA0, 0x180)}
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def tex_unicode(ch):
    """pdflatex chokes on Greek letters & co.: turn them into LaTeX."""
    if ch in SAFE_UNICODE or ord(ch) < 128:
        return ch
    import unicodedata
    name = unicodedata.name(ch, "")
    if name.startswith("GREEK"):
        letter = name.split()[-1].lower()
        letter = {"lamda": "lambda", "final": "varsigma"}.get(letter, letter)
        return f"$\\{letter.capitalize() if 'CAPITAL' in name else letter}$"
    if name.startswith("SUPERSCRIPT"):
        return "\\textsuperscript{" + ch.translate(SUPERSCRIPTS) + "}"
    if "HYPHEN" in name or "DASH" in name or "MINUS" in name:
        return "-"
    base = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()
    return base or ""


def tex(text):
    """Escape LaTeX. Il testo tra $...$ (formule nei titoli) resta intatto."""
    if text is None:
        return ""
    parts = re.split(r"(\$[^$]+\$)", str(text))
    out = []
    for part in parts:
        if part.startswith("$") and part.endswith("$") and len(part) > 1:
            out.append(part)
        else:
            out.append("".join(LATEX_SPECIAL.get(c) or tex_unicode(c) for c in part))
    return "".join(out)


def tex_md(text):
    """Markdown minimale -> LaTeX."""
    s = tex(str(text or "").strip())
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: r"\href{%s}{%s}" % (m.group(2).replace(r"\_", "_").replace(r"\#", r"\#"), m.group(1)), s)
    s = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", s)
    s = re.sub(r"\*(.+?)\*", r"\\emph{\1}", s)
    return s


def highlight_me(authors, me, fmt="html", et_al=False):
    """Lista autori con il proprio nome evidenziato; abbreviata se troppo lunga."""
    authors = list(authors or [])
    surname = (me or "").split()[-1].lower() if me else ""
    def mark(a):
        is_me = surname and surname in a.lower()
        if fmt == "tex":
            return r"\textbf{%s}" % tex(a) if is_me else tex(a)
        return f"<strong>{html.escape(a)}</strong>" if is_me else html.escape(a)
    if len(authors) > 12:
        mine = [a for a in authors if surname and surname in a.lower()]
        shown = [mark(authors[0])] + ([mark(mine[0])] if mine and mine[0] != authors[0] else [])
        return ", ".join(shown) + (" et al." if fmt == "tex" else f" et al. ({len(authors)} authors)")
    return ", ".join(mark(a) for a in authors) + (" et al." if et_al else "")


# ---------------------------------------------------------------- map data
def chart_data(ctx):
    return {"talks": [{"title": t["title"], "event": t.get("event", ""), "city": t.get("city", ""),
                       "date": t["date"].isoformat(), "lat": t.get("lat"), "lon": t.get("lon")}
                      for t in ctx["talks"] if t.get("lat") is not None and t.get("lon") is not None]}


# ---------------------------------------------------------------- build
def build():
    ctx = load_all()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT / "static")

    env = Environment(loader=FileSystemLoader(ROOT / "templates" / "site"), autoescape=True)
    env.filters.update(md=md_inline, mds=md_span, authors=lambda p: highlight_me(p.get("authors"), ctx["profile"].get("name"), et_al=p.get("et_al")))
    pages = [("index.html", "Home"), ("publications.html", "Publications"),
             ("talks.html", "Talks"), ("teaching.html", "Teaching"), ("cv.html", "CV")]
    ctx["nav"] = pages
    ctx["charts_json"] = json.dumps(chart_data(ctx))
    for fname, label in pages:
        (OUT / fname).write_text(env.get_template(fname).render(page=fname, **ctx), encoding="utf-8")

    # CV LaTeX: delimitatori alternativi per non litigare con le graffe di LaTeX
    tenv = Environment(loader=FileSystemLoader(ROOT / "templates" / "cv"),
                       block_start_string="((*", block_end_string="*))",
                       variable_start_string="(((", variable_end_string=")))",
                       comment_start_string="((=", comment_end_string="=))",
                       trim_blocks=True, lstrip_blocks=True, autoescape=False)
    tenv.filters.update(tex=tex, texmd=tex_md,
                        authors=lambda p: highlight_me(p.get("authors"), ctx["profile"].get("name"), fmt="tex", et_al=p.get("et_al")))
    (OUT / "cv").mkdir()
    (OUT / "cv" / "cv.tex").write_text(tenv.get_template("cv.tex.j2").render(**ctx), encoding="utf-8")
    (OUT / ".nojekyll").touch()
    print(f"OK: {len(ctx['pubs'])} publications, {len(ctx['talks'])} talks -> {OUT}")


if __name__ == "__main__":
    build()
    if "--serve" in sys.argv:
        import functools, http.server
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
        print("http://localhost:8000")
        http.server.ThreadingHTTPServer(("", 8000), handler).serve_forever()
