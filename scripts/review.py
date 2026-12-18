#!/usr/bin/env python3
"""Review window for new papers, as a GitHub issue with checkboxes.

  python scripts/review.py render [current-issue-body]   -> prints the issue body
  python scripts/review.py apply  <issue-body> [reject-all]

render: one block per paper in data/pending.yml, with checkboxes
        "Add", one per research area (pre-ticked with the suggestion) and "Highlight".
        If an issue is already open, the ticks you already set are kept.
apply:  ticked papers go to data/publications.yml with the ticked areas,
        unticked ones go to data/ignored.yml (never proposed again),
        data/pending.yml is emptied.
"""
import re
import sys
from pathlib import Path

import yaml

DATA = Path(__file__).resolve().parent.parent / "data"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_papers import save_pubs  # noqa: E402

BOX = re.compile(r"- \[( |x|X)\] .*?<!--\s*(\w+):(\d+)(?::([\w-]+))?\s*-->")


def load(name):
    p = DATA / name
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or []) if p.exists() else []


def ticks(body):
    """{(kind, n, topic): bool} for every checkbox found in the body."""
    return {(m[2], int(m[3]), m[4] or ""): m[1] != " " for m in BOX.finditer(body or "")}


def link(p):
    if p.get("doi"):
        return f"https://doi.org/{p['doi']}"
    if p.get("arxiv"):
        return f"https://arxiv.org/abs/{p['arxiv']}"
    return ""


def render(owner, old_body=""):
    pending, topics = load("pending.yml"), load("topics.yml")
    old = ticks(old_body)
    out = [f"@{owner} I found **{len(pending)} new paper{'s' if len(pending) != 1 else ''}** "
           "linked to your ORCID. Just tick the boxes, no files to edit:\n",
           "1. untick **Add** for papers that are not yours (they won't be proposed again)",
           "2. check the research areas (the suggestion is already ticked)",
           "3. **Close this issue** → the papers are added and the site updates in ~2 minutes\n",
           "_Close as “not planned” to reject all of them._\n"]
    for n, p in enumerate(pending):
        def box(kind, default, topic=""):
            on = old.get((kind, n, topic), default)
            return "x" if on else " "
        authors = ", ".join(p.get("authors", [])[:6]) + (" et al." if len(p.get("authors", [])) > 6 or p.get("et_al") else "")
        url = link(p)
        out += ["---", f"### {n + 1}. {p['title']}",
                f"{authors}  \n*{p.get('journal') or p.get('type')}*"
                + ("" if str(p.get('year')) in str(p.get('journal')) else f" ({p.get('year')})") + f" · {p.get('type')}"
                + (f" · [link]({url})" if url else ""), "",
                f"- [{box('add', True)}] **Add to my publications** <!-- add:{n} -->",
                f"- [{box('sel', False)}] Highlight on the home page <!-- sel:{n} -->",
                f"- Research area" + (f" — _{p.get('why')}_" if p.get("why") else "") + ":"]
        for t in topics:
            out.append(f"  - [{box('topic', t['id'] in p.get('topics', []), t['id'])}] {t['title']} <!-- topic:{n}:{t['id']} -->")
        out.append("")
    return "\n".join(out)


def apply(body, reject_all=False):
    pending, pubs = load("pending.yml"), load("publications.yml")
    ignored = [str(x) for x in load("ignored.yml")]
    t = ticks(body)
    topics = [x["id"] for x in load("topics.yml")]
    added = 0
    for n, p in enumerate(pending):
        key = str(p.pop("key", "") or p.get("doi") or p.get("title"))
        p.pop("why", None)
        if not reject_all and t.get(("add", n, ""), False):
            p["topics"] = [tp for tp in topics if t.get(("topic", n, tp), False)]
            p["selected"] = t.get(("sel", n, ""), False)
            pubs.append(p)
            added += 1
        elif key.lower() not in ignored:
            ignored.append(key.lower())
    pubs.sort(key=lambda p: int(p.get("year") or 0), reverse=True)
    save_pubs(pubs)
    (DATA / "ignored.yml").write_text("# Papers never to propose again (rejected or namesakes). Managed automatically.\n"
                                      + yaml.safe_dump(ignored, allow_unicode=True), encoding="utf-8")
    (DATA / "pending.yml").write_text("# Papers waiting for your review. Managed automatically.\n[]\n", encoding="utf-8")
    print(f"Added {added}, rejected {len(pending) - added}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "render":
        print(render(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""))
    else:
        apply(sys.argv[2], len(sys.argv) > 3 and sys.argv[3] == "reject-all")
