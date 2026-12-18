#!/usr/bin/env python3
"""After the "new papers" PR is closed: proposed papers that did NOT end up in
data/publications.yml (PR closed without merge, or entries deleted before merging)
are added to data/ignored.yml so they are not proposed again.

Usage: python scripts/apply_closed_pr.py "<PR body>"
"""
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_papers import keys  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
body = sys.argv[1] if len(sys.argv) > 1 else ""
m = re.search(r"<!--\s*paper-ids:\s*(.*?)-->", body, re.S)
ids = [i.strip().lower() for i in (m.group(1) if m else "").split(",") if i.strip()]
pubs = yaml.safe_load((DATA / "publications.yml").read_text(encoding="utf-8")) or []
present = {k.split(":", 1)[1] for p in pubs for k in keys(p)}
ign_path = DATA / "ignored.yml"
ignored = [str(x) for x in (yaml.safe_load(ign_path.read_text(encoding="utf-8")) or [])] if ign_path.exists() else []
rejected = [i for i in ids if i not in present and i not in ignored]
if rejected:
    ign_path.write_text("# DOIs / Scopus EIDs / OpenAlex IDs never to propose again (rejected papers, namesakes)\n"
                        + yaml.safe_dump(ignored + rejected), encoding="utf-8")
print("Rejected:", rejected or "none")
