#!/usr/bin/env python3
"""Apply the topics proposed by the AI model (actions/ai-inference) to the new papers
in data/publications.yml, and rewrite the list shown in the Pull Request.

Usage: python scripts/apply_ai.py <response-file>
"""
import json
import os
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_papers import DATA, keys, pr_list  # noqa: E402

tmp = Path(os.environ.get("RUNNER_TEMP", "/tmp"))
new = json.loads((tmp / "new_papers.json").read_text(encoding="utf-8"))
valid = {t["id"] for t in yaml.safe_load((DATA / "topics.yml").read_text(encoding="utf-8"))}
try:
    text = Path(sys.argv[1]).read_text(encoding="utf-8")
    ans = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    for x in ans.get("papers", []):
        i, tps = int(x["i"]), [t for t in x.get("topics", []) if t in valid][:2]
        if 0 <= i < len(new) and tps:
            new[i]["topics"], new[i]["why"] = tps, "AI: " + x.get("reason", "")
except Exception as exc:
    print("AI answer not usable, keeping keyword topics:", exc)

path = DATA / "publications.yml"
raw = path.read_text(encoding="utf-8")
head = "".join(l for l in raw.splitlines(True) if l.startswith("#"))
pubs = yaml.safe_load(raw) or []
for e in new:
    for p in pubs:
        if keys(p) & keys({"title": e["title"], "doi": e["doi"]}):
            p["topics"] = e["topics"]
path.write_text(head + yaml.safe_dump(pubs, allow_unicode=True, sort_keys=False, width=1000), encoding="utf-8")

if os.environ.get("GITHUB_OUTPUT"):
    with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
        fh.write("new_titles<<EOF\n" + pr_list(new) + "\nEOF\n")
print(pr_list(new))
