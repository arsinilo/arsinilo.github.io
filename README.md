# CV e sito personale

Un solo posto per i tuoi dati (`data/*.yml`) → sito su GitHub Pages **e** CV in PDF, sempre allineati.

```
data/
  profile.yml        chi sei, bio, interessi, link (ORCID, INSPIRE…)
  publications.yml   paper (i nuovi arrivano da Scopus/ORCID via Pull Request)
  topics.yml         aree di ricerca (card in homepage) + parole chiave per l'auto-tag
  supervision.yml    tesi co-supervisionate
  talks.yml          talk, seminari, poster (con coordinate per la mappa)
  teaching.yml       corsi (un'entrata per corso, con gli anni) e materiali facoltativi
  cv.yml             posizioni, formazione, premi, scuole, competenze
  metrics.json       citazioni e h-index (aggiornato in automatico, non toccarlo)
  ignored.yml        paper da non proporre più (omonimi, scartati)
templates/site/      pagine HTML del sito (Jinja2)
templates/cv/        template LaTeX del CV
static/              CSS, grafici, e static/teaching/ per i PDF delle lezioni
build.py             genera _site/ (sito + cv/cv.tex)
```

## Come si aggiorna

| Cosa | Come |
|---|---|
| **Nuovo paper** | Niente: ogni lunedì una Action cerca su Scopus (tuo Author ID) e OpenAlex (tuo ORCID). Se trova qualcosa apre una PR con tipo e argomento già suggeriti (l'argomento lo propone un modello AI gratuito di GitHub Models leggendo titolo e abstract, con una riga di motivazione; se non è disponibile usa le parole chiave di `topics.yml`), e GitHub ti manda una mail. *Merge* = aggiungi, *Close* = scarta (non te lo ripropone). |
| **Citazioni / h-index** | Automatico, ogni lunedì (da Scopus se c'è la chiave, altrimenti OpenAlex). |
| **Nuovo talk** | *Issues → New issue → 🎤 Nuovo talk*. Compili il modulo (anche da telefono, puoi trascinare il PDF delle slide). Si apre una PR già pronta: *Merge*. La città viene geolocalizzata per la mappa. |
| **Corsi / materiale didattico** | *Issues → New issue → 📚 Teaching*. Se il corso esiste già aggiunge solo l'anno e i materiali. |
| **Tesi co-supervisionate** | *Issues → New issue → 🎓 Supervised thesis*. |
| **Talk nella selezione del CV** | in `data/talks.yml` metti `cv: true` ai talk da mostrare nel PDF (se nessuno lo ha, li mostra tutti). |
| **Tutto il resto** | Modifica il file YAML direttamente dal sito di GitHub (icona matita) e salva: il sito si ricostruisce da solo in ~2 minuti. |

Il CV in PDF è sempre su `https://<utente>.github.io/cv/cv.pdf`.

## Prima configurazione (una volta sola)

1. Crea il repo **`<utente>.github.io`** (pubblico) e carica questi file.
2. Quando vuoi andare online: rendi pubblico il repo, *Settings → Pages → Source*: **GitHub Actions**, e in *Settings → Secrets and variables → Actions → Variables* crea `PUBLISH_SITE` = `true`. Finché il repo è privato il CV PDF si scarica da *Actions → Build e pubblica → Artifacts*.
3. *Settings → Actions → General → Workflow permissions*: **Read and write** e spunta **Allow GitHub Actions to create and approve pull requests**.
4. *Issues → Labels*: crea le etichette `talk`, `didattica`, `tesi`, `nuovi-paper`.
5. Scopus: crea una API key gratuita su https://dev.elsevier.com (account istituzionale) e salvala in *Settings → Secrets and variables → Actions* come `SCOPUS_API_KEY`. Senza chiave funziona lo stesso con ORCID/OpenAlex.
6. *Actions → Controlla nuovi paper → Run workflow* per il primo import: completa autori e citazioni dei paper esistenti e ti propone quelli mancanti in una PR.
7. Assicurati di ricevere le notifiche: *Watch → All activity* sul repo (o almeno le PR).

## In locale (facoltativo)

```bash
pip install -r requirements.txt
python build.py --serve      # http://localhost:8000
cd _site/cv && latexmk -pdf cv.tex
```

## Overleaf

Non serve più per il CV, ma se vuoi continuare a usarlo: Overleaf (piano a pagamento o istituzionale) può sincronizzarsi con un repo GitHub. In alternativa apri `_site/cv/cv.tex` generato e incollalo su Overleaf quando vuoi ritoccarlo a mano.
