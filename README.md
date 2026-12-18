# Personal website and CV

Source of my personal website and of my PDF CV. All the content lives in `data/*.yml`;
both the website (GitHub Pages) and the CV (LaTeX, moderncv) are generated from it, so they are always in sync.

## How it gets updated

| What | How |
|---|---|
| **New papers** | Automatic. Every Monday a workflow looks for new papers linked to my ORCID. New ones show up in an issue **“📄 new papers to review”** with checkboxes (add, research area, highlight). Ticking the boxes and closing the issue adds them; closing it as *not planned* rejects all. Rejected papers are not proposed again. |
| **Citations / h-index** | Automatic, every Monday. |
| **Talks** | *Issues → New issue → 🎤 New talk*. The form is added straight to `data/talks.yml` and the issue closes itself. |
| **Teaching** | *Issues → New issue → 📚 Teaching*: course, year, optional material (PDFs, links) and GitHub repository. An existing course only gets the new year, material and repo. |
| **Supervised theses** | *Issues → New issue → 🎓 Supervised thesis*. |
| **Anything else** | Edit the YAML files directly on GitHub. Every commit rebuilds the website and the CV in ~2 minutes. |

The PDF CV is always at `/cv/cv.pdf`.

## Structure

```
data/
  profile.yml        name, bio, links
  cv.yml             positions, education, grants & awards, schools, skills, languages
  publications.yml   papers, with type and research areas
  topics.yml         research areas (cards on the home page) and the keywords used to suggest them
  talks.yml          talks (cv: true -> included in the selection of the PDF CV)
  teaching.yml       courses, one entry per course with its years; materials and repos optional
  supervision.yml    co-supervised theses
  pending.yml        papers waiting for review (automatic)
  ignored.yml        rejected papers (automatic)
  metrics.json       citations and h-index (automatic)
templates/site/      HTML pages (Jinja2)
templates/cv/        LaTeX CV template
static/              CSS, JS, and static/teaching/ for lecture files
build.py             builds _site/ (website + cv/cv.tex)
scripts/             paper search, review, issue forms
```

**Paper types** (article, review, proceedings, conference abstract, preprint) come from the bibliographic databases.
**Research areas** are suggested automatically and confirmed in the review issue.
