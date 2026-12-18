#!/usr/bin/env python3
"""Look for new papers and refresh citation counts.

Sources, merged and de-duplicated by DOI / title:
  * Scopus  (author id `scopus_id` in profile.yml) - needs the SCOPUS_API_KEY secret
            (free key from https://dev.elsevier.com). Gives Scopus citation counts.
  * OpenAlex (by `orcid`) - free, no key. Gives full author lists, preprints, and
            citation counts when Scopus is not configured.

New papers (not in publications.yml nor in ignored.yml) are appended to
publications.yml; the workflow then opens a Pull Request so you decide.
Metrics go to data/metrics.json.
Writes to $GITHUB_OUTPUT: new_papers, new_ids, new_titles.
"""
import datetime as dt
import json
import os
import re
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UA = {"User-Agent": "academic-cv-site/1.0 (GitHub Actions)"}


# ------------------------------------------------------------------ helpers
def norm_title(t):
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())[:80]


def norm_doi(d):
    d = (d or "").lower().strip()
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", d)


def keys(p):
    k = {f"t:{norm_title(p.get('title'))}"}
    if p.get("doi"):
        k.add(f"d:{norm_doi(p['doi'])}")
    for f in ("scopus", "openalex", "arxiv"):
        if p.get(f):
            k.add(f"{f}:{str(p[f]).lower()}")
    return k


def initials(name):
    """'Lorenzo Arsini' -> 'L. Arsini'"""
    parts = name.replace(".", ". ").split()
    if len(parts) < 2:
        return name
    return " ".join(p[0] + "." for p in parts[:-1] if p) + " " + parts[-1]


def suggest_topics(title, topics):
    t = (title or "").lower()
    def hit(k):
        return re.search(r"(?<![a-z0-9])" + re.escape(k.lower()) + r"(?![a-z0-9])", t)
    return [tp["id"] for tp in topics if any(hit(k) for k in tp.get("keywords", []))][:2]


NOTES = []   # diagnostics, saved in metrics.json so they are visible in the repo


def fix_case(title):
    """Conference abstracts are often indexed in CAPITALS: make them readable."""
    if title and title.upper() == title and sum(c.isalpha() for c in title) > 10:
        small = {"a", "an", "and", "of", "for", "with", "in", "on", "the", "to", "by", "via", "from"}
        words = title.lower().split()
        return " ".join(w if (i and w in small) else w[:1].upper() + w[1:] for i, w in enumerate(words))
    return title


def classify_ai(papers, topics):
    """Ask a free model on GitHub Models (uses the workflow's GITHUB_TOKEN) to pick topics.
    Returns {index: (topics, reason)}; empty dict if unavailable."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token or not papers:
        return {}
    areas = "\n".join(f"- {t['id']}: {t['title']}. {t.get('summary', '')}" for t in topics)
    items = "\n\n".join(f"[{i}] {p['title']}\nVenue: {p.get('journal') or p.get('type')}\n"
                         f"Abstract: {(p.get('_abstract') or 'n/a')[:1500]}" for i, p in enumerate(papers))
    prompt = (f"You classify physics papers into the research areas of a researcher's website.\n"
              f"Areas:\n{areas}\n\nPapers:\n{items}\n\n"
              "For each paper choose 1 or 2 area ids (use 'other' if nothing fits) and give a one-sentence reason. "
              'Answer only with JSON: {"papers": [{"i": 0, "topics": ["id"], "reason": "..."}]}')
    try:
        r = requests.post("https://models.github.ai/inference/chat/completions", timeout=120,
                          headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                                   "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"},
                          json={"model": os.environ.get("AI_MODEL", "openai/gpt-4.1-mini"), "temperature": 0,
                                "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        try:
            content = r.json()["choices"][0]["message"]["content"]
        except Exception:
            raise RuntimeError(f"unexpected response {r.status_code} {r.headers.get('content-type')} {r.url}: {r.text[:300]!r}")
        m = re.search(r"\{.*\}", content, re.S)
        if not m:
            raise RuntimeError(f"no JSON in answer: {content[:300]!r}")
        out = json.loads(m.group(0))
        valid = {t["id"] for t in topics}
        return {int(x["i"]): ([t for t in x.get("topics", []) if t in valid][:2], x.get("reason", ""))
                for x in out.get("papers", [])}
    except Exception as exc:
        print("AI classification unavailable, using keywords:", exc)
        NOTES.append(f"AI classification failed: {str(exc)[:300]} {getattr(getattr(exc, 'response', None), 'text', '')[:300]}")
        return {}


def h_index(counts):
    return sum(1 for i, c in enumerate(sorted(counts, reverse=True), 1) if c >= i)


# ------------------------------------------------------------------ sources
def from_scopus(author_id, key):
    out, start = [], 0
    while True:
        r = requests.get("https://api.elsevier.com/content/search/scopus", timeout=60,
                         headers={**UA, "X-ELS-APIKey": key, "Accept": "application/json"},
                         params={"query": f"AU-ID({author_id})", "count": 25, "start": start,
                                 "sort": "-coverDate"})
        r.raise_for_status()
        res = r.json()["search-results"]
        entries = [e for e in res.get("entry", []) if "error" not in e]
        for e in entries:
            sub = (e.get("subtypeDescription") or "").lower()
            kind = {"article": "article", "review": "review", "conference paper": "proceedings",
                    "letter": "article"}.get(sub, "article")
            journal = e.get("prism:publicationName", "")
            vol, pages = e.get("prism:volume"), e.get("prism:pageRange") or e.get("article-number")
            year = int((e.get("prism:coverDate") or "0")[:4])
            if journal:
                journal += f" {vol}" if vol else ""
                journal += f", {pages}" if pages else ""
                journal += f" ({year})"
            out.append({"title": e.get("dc:title", ""), "authors": [e.get("dc:creator", "")],
                        "et_al": True, "year": year, "journal": journal,
                        "doi": e.get("prism:doi", ""), "scopus": e.get("eid", ""), "type": kind,
                        "citations": int(e.get("citedby-count") or 0)})
        start += len(entries)
        if not entries or start >= int(res.get("opensearch:totalResults", 0)):
            return out


def from_openalex(orcid):
    out, cursor = [], "*"
    while cursor:
        r = requests.get("https://api.openalex.org/works", headers=UA, timeout=60,
                         params={"filter": f"author.orcid:{orcid}", "per-page": 200, "cursor": cursor})
        r.raise_for_status()
        js = r.json()
        for w in js["results"]:
            loc = (w.get("primary_location") or {}).get("source") or {}
            b = w.get("biblio") or {}
            year = w.get("publication_year") or 0
            journal = loc.get("display_name") or ""
            if journal:
                journal += f" {b['volume']}" if b.get("volume") else ""
                pages = "–".join(x for x in (b.get("first_page"), b.get("last_page")) if x)
                journal += f", {pages}" if pages else ""
                journal += f" ({year})"
            arxiv = ""
            for l in w.get("locations") or []:
                m = re.search(r"arxiv\.org/abs/([\w.]+?)(v\d+)?$", l.get("landing_page_url") or "")
                if m:
                    arxiv = m.group(1)
            t = w.get("type", "article")
            kind = {"preprint": "preprint", "review": "review", "dissertation": "thesis"}.get(t, "article")
            if kind == "article" and loc.get("type") == "conference":
                kind = "proceedings"
            if kind == "preprint" and "arxiv" in journal.lower():
                journal = ""
            authors = [initials(a["author"]["display_name"]) for a in w.get("authorships", [])]
            inv = w.get("abstract_inverted_index") or {}
            words = sorted((i, k) for k, idx in inv.items() for i in idx)
            abstract = " ".join(k for _, k in words)
            out.append({"title": w.get("title") or w.get("display_name") or "", "authors": authors,
                        "year": year, "journal": journal, "doi": norm_doi(w.get("doi")),
                        "arxiv": arxiv, "openalex": w["id"].rsplit("/", 1)[-1], "type": kind,
                        "citations": w.get("cited_by_count", 0), "_abstract": abstract})
        cursor = js["meta"].get("next_cursor")
        if not js["results"]:
            break
    return out


# ------------------------------------------------------------------ main
def main():
    profile = yaml.safe_load((DATA / "profile.yml").read_text(encoding="utf-8"))
    topics = yaml.safe_load((DATA / "topics.yml").read_text(encoding="utf-8")) or []
    pubs_path = DATA / "publications.yml"
    pubs = yaml.safe_load(pubs_path.read_text(encoding="utf-8")) or []
    ign = DATA / "ignored.yml"
    ignored = {str(x).lower() for x in (yaml.safe_load(ign.read_text(encoding="utf-8")) or [])} if ign.exists() else set()

    scopus, oa = [], []
    key = os.environ.get("SCOPUS_API_KEY")
    if not key:
        NOTES.append("SCOPUS_API_KEY not set")
    if key and profile.get("scopus_id"):
        try:
            scopus = from_scopus(profile["scopus_id"], key)
            print(f"Scopus: {len(scopus)} records")
        except Exception as exc:
            print("Scopus failed:", exc)
            NOTES.append(f"Scopus failed: {str(exc)[:300]} {getattr(getattr(exc, 'response', None), 'text', '')[:300]}")
    if profile.get("orcid"):
        try:
            oa = from_openalex(profile["orcid"])
            print(f"OpenAlex: {len(oa)} records")
        except Exception as exc:
            print("OpenAlex failed:", exc)

    # merge: Scopus first (citations of record), OpenAlex fills authors / adds preprints
    found = []
    for rec in scopus + oa:
        twin = next((f for f in found if keys(f) & keys(rec)), None)
        if twin is None:
            found.append(rec)
            continue
        if twin.get("et_al") and len(rec.get("authors", [])) > 1:
            twin["authors"], twin["et_al"] = rec["authors"], False
        for f in ("arxiv", "openalex", "doi", "_abstract"):
            if rec.get(f) and not twin.get(f):
                twin[f] = rec[f]
        if twin.get("type") == "preprint" and rec.get("type") != "preprint":
            twin.update(type=rec["type"], journal=rec["journal"])

    # match with what is already in publications.yml
    new = []
    for rec in found:
        mine = next((p for p in pubs if keys(p) & keys(rec)), None)
        if mine is not None:
            rec["_id"] = mine
            if mine.get("et_al") and len(rec.get("authors", [])) > 1 and not rec.get("et_al"):
                mine["authors"], mine["et_al"] = rec["authors"], False   # complete author list
            for f in ("doi", "scopus", "openalex", "arxiv"):
                if rec.get(f) and not mine.get(f):
                    mine[f] = rec[f]
            if mine.get("type") == "preprint" and rec.get("type") != "preprint":
                mine.update(type=rec["type"], journal=rec["journal"])   # preprint got published
        elif not ({k.split(":", 1)[1] for k in keys(rec)} & ignored):
            e = {k: v for k, v in rec.items() if k != "citations" and v not in ("", None, [])}
            if e["title"].upper() == e["title"]:
                e["type"] = "abstract"          # conference abstract published in a journal supplement
            e["title"] = fix_case(e["title"])
            e["topics"] = suggest_topics(e["title"], topics)
            e["selected"] = False
            new.append(e)

    ai = classify_ai(new, topics)
    for i, e in enumerate(new):
        if ai.get(i) and ai[i][0]:
            e["topics"], e["_why"] = ai[i][0], "AI: " + ai[i][1]
        elif e["topics"]:
            e["_why"] = "keywords in the title"
        else:
            e["_why"] = "no match, please choose"

    def pid(p):
        return norm_doi(p.get("doi")) or p.get("scopus") or p.get("openalex") or norm_title(p.get("title"))

    cites = {pid(r.get("_id", r)): r.get("citations", 0) for r in found if r.get("_id")}
    metrics = {
        "updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": "Scopus" if scopus else ("OpenAlex" if oa else None),
        "total_citations": sum(cites.values()),
        "h_index": h_index(cites.values()),
        "citations_by_paper": cites,
        "notes": NOTES,
    }
    if found:
        (DATA / "metrics.json").write_text(json.dumps(metrics, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    pubs += [{k: v for k, v in e.items() if not k.startswith("_")} for e in new]
    with pubs_path.open("w", encoding="utf-8") as f:
        f.write("# Publications. New ones arrive automatically (Scopus / ORCID) as a Pull Request.\n"
                "# type: article | review | proceedings | abstract | preprint | thesis   (set automatically, you can override)\n"
                "# topics: ids from data/topics.yml (suggested automatically from the title)\n"
                "# selected: true -> highlighted\n")
        yaml.safe_dump(pubs, f, allow_unicode=True, sort_keys=False, width=1000)

    print(f"New papers: {len(new)}")
    for e in new:
        print("  +", e["title"])
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"new_papers={len(new)}\n")
            fh.write(f"new_ids={','.join(pid(e) for e in new)}\n")
            fh.write("new_titles<<EOF\n" + "\n".join(
                f"- **{e['title']}** ({e['year']})" + (f" · https://doi.org/{e['doi']}" if e.get("doi") else "")
                + f"\n  - topics: `{', '.join(e['topics']) or '—'}` ({e['_why']})"
                for e in new) + "\nEOF\n")


if __name__ == "__main__":
    main()
