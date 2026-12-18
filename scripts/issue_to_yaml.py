#!/usr/bin/env python3
"""Turn an issue filled with the "New talk" / "Teaching" / "Supervised thesis" forms
into an entry of data/talks.yml, data/teaching.yml or data/supervision.yml.

Usage: python scripts/issue_to_yaml.py talk|teaching|thesis   (reads ISSUE_BODY)
"""
import os
import re
import sys
import time
from pathlib import Path

import requests
import yaml

DATA = Path(__file__).resolve().parent.parent / "data"


def parse_form(body):
    """Issue forms render as '### Label\\n\\nvalue'. Returns {label: value}."""
    out = {}
    for block in re.split(r"^### ", body or "", flags=re.M)[1:]:
        label, _, value = block.partition("\n")
        value = value.strip()
        out[label.strip().lower()] = "" if value == "_No response_" else value
    return out


def field(f, name):
    return next((v for k, v in f.items() if k.startswith(name)), "")


def first_url(text):
    m = re.search(r"https?://[^\s)\]]+", text or "")
    return m.group(0) if m else ""


def geocode(city, country):
    try:
        time.sleep(1)
        r = requests.get("https://nominatim.openstreetmap.org/search",
                         params={"q": f"{city}, {country}", "format": "json", "limit": 1},
                         headers={"User-Agent": "academic-cv-site/1.0"}, timeout=30)
        res = r.json()
        if res:
            return round(float(res[0]["lat"]), 4), round(float(res[0]["lon"]), 4)
    except Exception as exc:
        print("Geocoding failed:", exc)
    return None, None


def load(path):
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or []) if path.exists() else []


def save(path, items):
    head = "".join(l for l in path.read_text(encoding="utf-8").splitlines(True) if l.startswith("#")) if path.exists() else ""
    path.write_text(head + yaml.safe_dump(items, allow_unicode=True, sort_keys=False, width=1000), encoding="utf-8")


def clean(d):
    return {k: v for k, v in d.items() if v not in ("", None, [])}


def materials(text):
    out = []
    for line in (text or "").splitlines():
        url = first_url(line)
        if url:
            name = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line).replace(url, "").strip(" -|*:–") or "Material"
            out.append({"name": name, "url": url})
    return out


def main(kind):
    f = parse_form(os.environ.get("ISSUE_BODY", ""))
    if kind == "talk":
        city, country = field(f, "city"), field(f, "country")
        lat, lon = geocode(city, country) if city else (None, None)
        e = clean({"date": field(f, "date"), "type": field(f, "type") or "talk", "title": field(f, "title"),
                   "event": field(f, "event"), "city": city, "country": country,
                   "slides": first_url(field(f, "slides")), "url": first_url(field(f, "event link")),
                   "lat": lat, "lon": lon})
        path = DATA / "talks.yml"
        items = load(path)
        items.insert(0, e)
        title = e["title"]
    elif kind == "thesis":
        e = clean({"year": int(field(f, "year")[:4]), "level": field(f, "level"), "student": field(f, "student"),
                   "institution": field(f, "institution"), "title": field(f, "thesis title"),
                   "url": first_url(field(f, "link"))})
        path = DATA / "supervision.yml"
        items = load(path)
        items.insert(0, e)
        title = f"{e['level'].capitalize()} thesis – {e['student']}"
    else:
        path = DATA / "teaching.yml"
        items = load(path)
        name, year = field(f, "course"), field(f, "year")
        mats = materials(field(f, "materials"))
        repo = first_url(field(f, "github repository"))
        if year and mats:
            for m in mats:
                m["year"] = year
        e = next((c for c in items if c.get("course", "").lower() == name.lower()), None)
        if e:  # existing course: add the year and the materials
            if year and year not in e.setdefault("years", []):
                e["years"].insert(0, year)
            e.setdefault("materials", []).extend(mats)
            if repo and repo not in e.setdefault("repos", []):
                e["repos"].append(repo)
        else:
            e = clean({"course": name, "within": field(f, "within"), "role": field(f, "role"),
                       "institution": field(f, "institution"), "years": [year] if year else [],
                       "repos": [repo] if repo else [], "materials": mats})
            items.insert(0, e)
        title = f"{name} ({year})"
    save(path, items)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"title={title}\n")
    print(yaml.safe_dump(e, allow_unicode=True, sort_keys=False))


if __name__ == "__main__":
    main(sys.argv[1])
