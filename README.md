# Personal website and CV

One place for all the data (`data/*.yml`) → the website on GitHub Pages **and** the PDF CV, always in sync.

## How to update it

| What | How |
|---|---|
| **New papers** | Nothing to do. Every Monday the repo looks for new papers linked to your ORCID (and Scopus, when available). If it finds any, it opens an issue **“📄 new papers to review”** and you get a notification. Tick/untick the boxes (add, research area, highlight) and **close the issue**: the papers are added and the site updates. Close it as *not planned* to reject all. Rejected papers are never proposed again. |
| **Citations / h-index** | Automatic, every Monday. |
| **New talk** | *Issues → New issue → 🎤 New talk*. Fill in the form (works on the phone; you can drag the slides PDF in). It is added straight away and the issue closes itself. |
| **Teaching / material** | *Issues → New issue → 📚 Teaching*. If the course already exists, only the year and the material are added. |
| **Supervised thesis** | *Issues → New issue → 🎓 Supervised thesis*. |
| **Anything else** | Edit the YAML file directly on GitHub (pencil icon) and commit: the site rebuilds in ~2 minutes. |

The PDF CV is at `https://<user>.github.io/cv/cv.pdf` (while the repo is private: *Actions → Build e pubblica → Artifacts*).

## What is where

```
data/
  profile.yml        name, bio, links (ORCID, Scopus…)
  cv.yml             positions, education, grants & awards, schools, skills, languages
  publications.yml   papers (type and research areas)
  topics.yml         research areas = cards on the home page (+ keywords used to suggest them)
  talks.yml          talks (cv: true -> included in the PDF selection)
  teaching.yml       courses, one entry per course with its years; materials optional
  supervision.yml    co-supervised theses
  pending.yml        papers waiting for review (automatic)
  ignored.yml        rejected papers (automatic)
  metrics.json       citations and h-index (automatic)
templates/site/      HTML pages (Jinja2)
templates/cv/        LaTeX CV template (moderncv)
static/              CSS, JS, and static/teaching/ for lecture PDFs
build.py             builds _site/ (website + cv/cv.tex)
```

**Paper types** (article, review, proceedings, conference abstract, preprint) come from the databases.
**Research areas** are suggested by matching the keywords in `data/topics.yml` with the title, or by an AI model
if the optional `GEMINI_API_KEY` secret is set (free key from Google AI Studio). You confirm them in the review issue.

## Going public

1. *Settings → General → Change visibility → Public*.
2. *Settings → Pages → Source*: **GitHub Actions**.
3. *Settings → Secrets and variables → Actions → Variables*: add `PUBLISH_SITE` = `true`.

## Locally (optional)

```bash
pip install -r requirements.txt
python build.py --serve      # http://localhost:8000
cd _site/cv && latexmk -pdf cv.tex
```
